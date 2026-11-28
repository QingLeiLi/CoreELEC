#!/usr/bin/env python3
"""Generate an OFFLINE eMMC probe DTB. Requires Linux0053 and boot parameter.

The DTB alone does NOT make eMMC read-only. Never select it with the old kernel.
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


def prepare(source, output, dtc):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists() or source == output:
        raise ValueError('Output must be new; preserve the tested DTB')
    before = board.read_fdt(source.read_bytes())
    controller = '/emmc@d0074000'
    slot = controller+'/emmc'
    if before['/'].get('amlogic-dt-id') != b'gxlx2_p291_1g\0':
        raise ValueError('Not the target GXLX2 P291 1GB board')
    if before[controller]['status'] != b'disabled\0':
        raise ValueError('Expected the unchanged eMMC-disabled baseline')
    caps = ['MMC_CAP_8_BIT_DATA', 'MMC_CAP_MMC_HIGHSPEED',
            'MMC_CAP_NONREMOVABLE', 'MMC_CAP_HW_RESET']
    override = '''/ { emmc@d0074000 {
 status = "okay"; max-frequency = <50000000>;
 emmc { f_max = <50000000>; save_para = <0>;
 /delete-property/ caps2;
 caps = ''' + ', '.join(json.dumps(c) for c in caps) + '; }; }; };\n'
    with tempfile.TemporaryDirectory(prefix='e900-emmc-dtb-') as tmp:
        text, dtb = Path(tmp)/'probe.dts', Path(tmp)/'probe.dtb'
        subprocess.run([dtc, '-q', '-I', 'dtb', '-O', 'dts', '-o', str(text), str(source)], check=True)
        with text.open('a') as stream:
            stream.write(override)
        subprocess.run([dtc, '-q', '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(text)], check=True)
        data = dtb.read_bytes()
        expected = {path: dict(props) for path, props in before.items()}
        expected[controller]['status'] = b'okay\0'
        expected[controller]['max-frequency'] = (50000000).to_bytes(4, 'big')
        expected[slot]['f_max'] = (50000000).to_bytes(4, 'big')
        expected[slot]['save_para'] = bytes(4)
        expected[slot].pop('caps2', None)
        expected[slot]['caps'] = b'\0'.join(c.encode() for c in caps)+b'\0'
        if board.read_fdt(data) != expected:
            raise ValueError('Unexpected DT changes outside eMMC probe properties')
        output.write_bytes(data)
    record = {'status': 'OFFLINE-UNTESTED-NOT-A-STANDALONE-READONLY-GUARD',
              'required_kernel_patch': '0053-gxlx2-emmc-readonly-probe.patch',
              'required_bootarg': 'e900_emmc_probe_ro=1',
              'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'output_sha256': hashlib.sha256(data).hexdigest(),
              'frequency': 50000000, 'deployed': False}
    output.with_suffix(output.suffix+'.json').write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(record))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source')
    p.add_argument('output')
    p.add_argument('--dtc', required=True)
    args = p.parse_args()
    prepare(args.source, args.output, args.dtc)
