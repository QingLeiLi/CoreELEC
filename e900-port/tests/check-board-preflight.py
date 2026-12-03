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
print('PENDING: final ARM-built DTB validation and physical boot/PM remain mandatory')
