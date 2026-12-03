#!/usr/bin/env python3
"""Generate an OFFLINE eMMC raw or controlled-MPT DTB with explicit boot mode.

The DTB alone does NOT select ro/rw. Never use a controlled-MPT variant without
Linux0059 and its explicit boot argument. This does not deploy or install.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('probe_board', PORT/'scripts/validate-board.py')
board = importlib.util.module_from_spec(spec)
spec.loader.exec_module(board)


def source_frequency(nodes):
    """Read the maintained board's cap, never silently override it in AML.

    Historical images inherited the upstream 200/100 MHz pair. Retain their
    explicit old converter policy, but mark it in provenance. Newly authored
    boards must provide matching parent/vendor caps; no best-effort min().
    """
    controller = nodes['/emmc@d0074000']
    slot = nodes['/emmc@d0074000/emmc']
    def cell(data):
        if len(data) != 4:
            raise ValueError('Invalid eMMC frequency cell')
        return int.from_bytes(data, 'big')
    parent, child = cell(controller['max-frequency']), cell(slot['f_max'])
    if (parent, child) == (200000000, 100000000):
        return 50000000, 'legacy-inherited-board-50MHz-converter'
    if parent != child or parent not in (25000000, 50000000):
        raise ValueError('eMMC parent/vendor caps disagree or are unsupported')
    return parent, 'compiled-board-parent-and-vendor'


def properties(bus_width, frequency, factory_caps=None):
    if bus_width not in (4, 8):
        raise ValueError('eMMC width must be 4 or 8')
    controller = '/emmc@d0074000'
    slot = controller+'/emmc'
    caps = [f'MMC_CAP_{bus_width}_BIT_DATA', 'MMC_CAP_MMC_HIGHSPEED',
            'MMC_CAP_NONREMOVABLE', 'MMC_CAP_HW_RESET']
    if factory_caps is not None:
        caps = factory_caps
    # Keep both the generic parent and vendor child consistent. The vendor
    # parser uses child caps. Historical conversions remove DDR; the explicit
    # factory V3 contract below preserves the board-provided capability list.
    changes = {controller: {'status': b'okay\0',
                           'max-frequency': frequency.to_bytes(4, 'big'),
                           'bus-width': bus_width.to_bytes(4, 'big'),
                           'mmc-ddr-1_8v': None, 'mmc-hs200-1_8v': None},
               slot: {'f_max': frequency.to_bytes(4, 'big'),
                      'save_para': bytes(4), 'caps2': None,
                      'caps': b'\0'.join(c.encode() for c in caps)+b'\0'}}
    override = '''/ { emmc@d0074000 {
 status = "okay"; max-frequency = <''' + str(frequency) + '''>;
 bus-width = <''' + str(bus_width) + '''>;
 /delete-property/ mmc-ddr-1_8v;
 /delete-property/ mmc-hs200-1_8v;
 emmc { f_max = <''' + str(frequency) + '''>; save_para = <0>;
 /delete-property/ caps2;
 caps = ''' + ', '.join(json.dumps(c) for c in caps) + '; }; }; };\n'
    if factory_caps is not None:
        changes[controller]['mmc-ddr-1_8v'] = b''
        override = override.replace('/delete-property/ mmc-ddr-1_8v;', 'mmc-ddr-1_8v;')
    return changes, override


def expected_nodes(before, changes):
    expected = {path: dict(props) for path, props in before.items()}
    for path, props in changes.items():
        for name, value in props.items():
            if value is None:
                expected[path].pop(name, None)
            else:
                expected[path][name] = value
    return expected


def prepare(source, output, dtc, bus_width=None, mode='raw-ro'):
    if mode not in ('raw-ro', 'mpt-ro', 'mpt-rw'):
        raise ValueError('Unknown eMMC access mode')
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists() or source == output:
        raise ValueError('Output must be new; preserve the tested DTB')
    before = board.read_fdt(source.read_bytes())
    controller = '/emmc@d0074000'
    if before['/'].get('amlogic-dt-id') != b'gxlx2_p291_1g\0':
        raise ValueError('Not the target GXLX2 P291 1GB board')
    if before[controller]['status'] != b'disabled\0':
        raise ValueError('Expected the unchanged eMMC-disabled baseline')
    frequency, frequency_source = source_frequency(before)
    factory = before[controller].get('compatible') == b'amlogic, meson-mmc-gxlx2\0'
    factory_caps = None
    if factory:
        parent, slot = before[controller], before[controller+'/emmc']
        factory_caps = slot['caps'].rstrip(b'\0').decode().split('\0')
        if (frequency != 50000000 or frequency_source != 'compiled-board-parent-and-vendor' or
                parent.get('bus-width') != (8).to_bytes(4, 'big') or
                'mmc-ddr-1_8v' not in parent or
                'MMC_CAP_8_BIT_DATA' not in factory_caps or
                'MMC_CAP_1_8V_DDR' not in factory_caps or
                'caps2' in slot or 'mmc-hs200-1_8v' in parent):
            raise ValueError('Incomplete factory V3/50MHz/8-bit DDR contract')
        if bus_width not in (None, 8):
            raise ValueError('Factory V3 contract cannot be silently narrowed to 4-bit SDR')
        bus_width = 8
    else:
        bus_width = bus_width if bus_width is not None else (8 if mode == 'raw-ro' else 4)
    changes, override = properties(bus_width, frequency, factory_caps)
    with tempfile.TemporaryDirectory(prefix='e900-emmc-dtb-') as tmp:
        text, dtb = Path(tmp)/'probe.dts', Path(tmp)/'probe.dtb'
        subprocess.run([dtc, '-q', '-I', 'dtb', '-O', 'dts', '-o', str(text), str(source)], check=True)
        with text.open('a') as stream:
            stream.write(override)
        subprocess.run([dtc, '-q', '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(text)], check=True)
        data = dtb.read_bytes()
        expected = expected_nodes(before, changes)
        if board.read_fdt(data) != expected:
            raise ValueError('Unexpected DT changes outside eMMC probe properties')
        output.write_bytes(data)
    record = {'status': 'OFFLINE-UNTESTED-REQUIRES-MATCHING-KERNEL-AND-BOOTARG',
              'mode': mode, 'bus_width': bus_width,
              'controller_contract': ('factory-v3-8bit-ddr' if factory else 'legacy-sdr-converter'),
              'required_controller_patch': ('0063-gxlx2-emmc-v3-contract.patch' if factory else None),
              'required_kernel_patch': ('0053-gxlx2-emmc-readonly-probe.patch' if mode == 'raw-ro'
                                        else '0059-gxlx2-controlled-emmc-mpt.patch'),
              'required_bootarg': ('e900_emmc_probe_ro=1' if mode == 'raw-ro'
                                   else 'e900_emmc_mpt='+mode[4:]),
              'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'output_sha256': hashlib.sha256(data).hexdigest(),
              'frequency': frequency, 'frequency_source': frequency_source,
              'deployed': False}
    output.with_suffix(output.suffix+'.json').write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(record))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source')
    p.add_argument('output')
    p.add_argument('--dtc', required=True)
    p.add_argument('--mode', choices=['raw-ro', 'mpt-ro', 'mpt-rw'], default='raw-ro')
    p.add_argument('--bus-width', type=int, choices=[4, 8],
                   help='Factory V3 preserves 8-bit DDR; historical raw defaults 8, MPT defaults 4')
    args = p.parse_args()
    prepare(args.source, args.output, args.dtc, args.bus_width, args.mode)
