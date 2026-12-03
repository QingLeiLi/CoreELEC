#!/usr/bin/env python3
"""Compile/validate the actual selected board on the host BEFORE ARM compilation."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


installer = load('preflight_installer', PORT / 'scripts/install-patches.py')
validator = load('preflight_validator', PORT / 'scripts/validate-board.py')
emmc = load('preflight_emmc', PORT / 'scripts/make-emmc-probe-dtb.py')
dtc = os.environ.get('E900_HOST_DTC') or shutil.which('dtc')
cpp = os.environ.get('E900_HOST_CPP') or shutil.which('cc')
if not dtc or not cpp:
    raise RuntimeError('Board preflight requires host cpp and dtc (Ubuntu: device-tree-compiler)')

with tempfile.TemporaryDirectory(prefix='e900-board-preflight-') as temporary:
    root = Path(temporary)
    # Recreate pinned include files, never use an old compiled/cached DTB.
    for row in json.loads((PORT / 'tests/source-fixtures.json').read_text()):
        if row['repo'] != 'CoreELEC/linux-amlogic':
            continue
        if not (row['path'].startswith('arch/arm64/boot/dts/') or row['path'].startswith('include/dt-bindings/')):
            continue
        data = (AUDIT / 'sources' / row['path'].replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256'], row['path']
        path = root / row['path']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    board = 'arch/arm64/boot/dts/amlogic/coreelec-gxl/' + validator.BOARD + '.dts'
    subprocess.run(['git', 'init', '--quiet'], cwd=root, check=True)
    for relative in installer.selected_patches('decoder'):
        if relative.startswith('linux/'):
            subprocess.run(['git', 'apply', '--include=' + board, '-'],
                           input=installer.patch_content(relative), cwd=root, check=True)
    preprocessed = root / 'board.dts'
    dtb = root / 'board.dtb'
    command = [cpp, '-E', '-nostdinc', '-undef', '-D__DTS__', '-x', 'assembler-with-cpp',
               '-I', str(root / 'include'), '-I', str(root / 'arch/arm64/boot/dts/amlogic'),
               str(root / board)]
    preprocessed.write_bytes(subprocess.check_output(command, cwd=root))
    subprocess.run([dtc, '-q', '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(preprocessed)],
                   cwd=root, check=True)
    result = validator.validate(dtb)
    # The very DTB compiled from the sole board source feeds all internal/AML
    # conversions. Preserve the factory V3/8-bit DDR policy without converter overrides.
    for mode in ('raw-ro', 'mpt-ro', 'mpt-rw'):
        output = root / (mode + '.dtb')
        emmc.prepare(dtb, output, dtc, mode=mode)
        nodes = validator.read_fdt(output.read_bytes())
        assert validator.cells(nodes['/emmc@d0074000']['max-frequency']) == [50000000]
        assert validator.cells(nodes['/emmc@d0074000/emmc']['f_max']) == [50000000]
        report = json.loads(output.with_suffix('.dtb.json').read_text())
        assert report['frequency'] == 50000000
        assert report['frequency_source'] == 'compiled-board-parent-and-vendor'
        assert report['bus_width'] == 8 and report['controller_contract'] == 'factory-v3-8bit-ddr'
        assert nodes['/emmc@d0074000']['compatible'] == b'amlogic, meson-mmc-gxlx2\0'
        assert 'mmc-ddr-1_8v' in nodes['/emmc@d0074000']
        assert b'MMC_CAP_1_8V_DDR\0' in nodes['/emmc@d0074000/emmc']['caps']

    # A historical --bus-width flag must not silently strip the new contract.
    try:
        emmc.prepare(dtb, root / 'narrowed.dtb', dtc, bus_width=4, mode='mpt-rw')
    except ValueError as exc:
        assert 'silently narrowed' in str(exc)
    else:
        raise AssertionError('Factory DDR policy was silently narrowed')
    assert not (root / 'narrowed.dtb').exists()

    # A missed vendor child update must fail now, not after a two-hour build.
    bad_cap = root / 'bad-cap.dts'
    bad_cap.write_text(preprocessed.read_text() + '\n/ { emmc@d0074000 { emmc { f_max = <25000000>; }; }; };\n')
    bad_cap_dtb = root / 'bad-cap.dtb'
    subprocess.run([dtc, '-q', '-I', 'dts', '-O', 'dtb', '-o', str(bad_cap_dtb), str(bad_cap)], check=True)
    try:
        validator.validate(bad_cap_dtb)
    except AssertionError as exc:
        assert 'Vendor eMMC child' in str(exc)
    else:
        raise AssertionError('Stale vendor frequency accepted')
    try:
        emmc.prepare(bad_cap_dtb, root / 'must-not-exist.dtb', dtc, mode='mpt-rw')
    except ValueError as exc:
        assert 'caps disagree' in str(exc)
    else:
        raise AssertionError('Converter masked inconsistent source caps')
    assert not (root / 'must-not-exist.dtb').exists()

    # Existing archived images keep their explicitly labelled historical policy.
    legacy = root / 'legacy.dts'
    legacy.write_text(preprocessed.read_text() + '\n/ { emmc@d0074000 { compatible = "amlogic, meson-mmc-gxl"; max-frequency = <200000000>; emmc { f_max = <100000000>; }; }; };\n')
    legacy_dtb = root / 'legacy.dtb'
    subprocess.run([dtc, '-q', '-I', 'dts', '-O', 'dtb', '-o', str(legacy_dtb), str(legacy)], check=True)
    legacy_output = root / 'legacy-internal.dtb'
    emmc.prepare(legacy_dtb, legacy_output, dtc, mode='mpt-rw')
    legacy_report = json.loads(legacy_output.with_suffix('.dtb.json').read_text())
    assert legacy_report['controller_contract'] == 'legacy-sdr-converter'
    assert legacy_report['bus_width'] == 4
    assert legacy_report['frequency'] == 50000000
    assert legacy_report['frequency_source'].startswith('legacy-inherited-board')
    # Negative control: reproduce precisely the late-build failure on a real DTB.
    bad = root / 'bad.dts'
    text = preprocessed.read_text()
    assert text.count('arm,psci-suspend-param = <0x10000>') == 1
    bad.write_text(text.replace('arm,psci-suspend-param = <0x10000>',
                                'arm,psci-suspend-param = <0x20000>'))
    bad_dtb = root / 'bad.dtb'
    subprocess.run([dtc, '-q', '-I', 'dts', '-O', 'dtb', '-o', str(bad_dtb), str(bad)],
                   cwd=root, check=True)
    try:
        validator.validate(bad_dtb)
    except AssertionError as exc:
        assert 'BL31 rejects' in str(exc)
    else:
        raise AssertionError('Preflight failed to reject inherited PSCI 0x20000')
    print(json.dumps(result, indent=2))
print('PASS: fresh host-compiled selected DTB passes all board checks; actual 0x20000 regression rejected before ARM build')
print('PASS: actual board cap reaches all internal/AML modes; stale child rejected; archived legacy conversion remains explicit')
print('PENDING: final ARM-built DTB validation and physical boot/PM remain mandatory')
