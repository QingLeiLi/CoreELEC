#!/usr/bin/env python3
"""Fixed-list HDMI register reads through audited driver debug interfaces.

No output changes, arbitrary addresses, clear-on-read IRQ registers or MMIO.
An interval snapshot, not an atomic or pixel-validity measurement.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time

# linux-amlogic 50c8e815: hdmi_tx_20/hw/hdmi_tx_reg.h.
# TOP mask=0; DWC mask=0x10000000. Configuration/status, not IH interrupts.
TX = {
    'TOP_SW_RESET': 0x0, 'TOP_CLK_CNTL': 0x1, 'TOP_BIST_CNTL': 0x6,
    'TX_INVID0': 0x10000200, 'VP_PR_CD': 0x10000801,
    'VP_CONF': 0x10000804,
    'FC_INVIDCONF': 0x10001000,
    'FC_INHACTV0': 0x10001001, 'FC_INHACTV1': 0x10001002,
    'FC_INHBLANK0': 0x10001003, 'FC_INHBLANK1': 0x10001004,
    'FC_INVACTV0': 0x10001005, 'FC_INVACTV1': 0x10001006,
    'FC_INVBLANK': 0x10001007, 'FC_GCP': 0x10001018,
    'FC_AVICONF0': 0x10001019, 'FC_AVICONF1': 0x1000101a,
    'FC_AVICONF2': 0x1000101b, 'FC_DBGFORCE': 0x10001200,
    'PHY_STAT0': 0x10003004, 'MC_CLKDIS': 0x10004001,
    'MC_SWRSTZREQ': 0x10004002, 'MC_LOCKONCLOCK': 0x10004006,
    'CSC_CFG': 0x10004100, 'CSC_SCALE': 0x10004101,
}
VC = {
    'VIU_VENC_MUX': 0x271a, 'HDMI_SETTING': 0x271b,
    'HDMI_DATA_OVR': 0x2727, 'ENCP_EN': 0x1b80,
    'ENCP_MODE': 0x1b8d, 'ENCP_MODE_ADV': 0x1b8e,
    'TEST_EN': 0x1b70, 'TEST_MODE': 0x1b71,
    'VPP_MISC': 0x1d26, 'OSD1_CTRL': 0x1a10,
}


def log():
    return subprocess.check_output(['dmesg'], text=True)


def matches(text, address, tx):
    suffix = (r'HDMI reg\[' + format(address, 'x') + r'\]=([0-9a-fA-F]+)'
              if tx else r'fb: reg\[0x' + format(address, 'x') +
              r'\]: 0x([0-9a-fA-F]+)')
    return re.findall(r'\[\s*([\d.]+)[^\]]*\].*' + suffix, text)


def capture():
    board = Path('/proc/device-tree/coreelec-dt-id').read_bytes().rstrip(b'\0')
    if board != b'gxlx2_p291_1g_e900v21c':
        raise RuntimeError('Wrong board')
    result = {'boot': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'start': time.monotonic(), 'interval_not_atomic': True,
              'registers': {}, 'attributes': {}}
    for tx, table in [(True, TX), (False, VC)]:
        endpoint = Path('/sys/class/amhdmitx/amhdmitx0/debug' if tx else
                        '/sys/class/graphics/fb0/debug')
        for name, address in table.items():
            before = matches(log(), address, tx)
            # Fixed read commands only; HDMI parser terminates at the space.
            endpoint.write_text(('rh%x ' if tx else 'r %x') % address)
            after = matches(log(), address, tx)
            if not after or (before and before[-1] == after[-1]):
                raise RuntimeError('No fresh readback: ' + name)
            result['registers'][name] = {
                'address': hex(address), 'timestamp': float(after[-1][0]),
                'value': int(after[-1][1], 16)}
    for name in ['config', 'ready', 'avmute', 'vid_mute', 'hpd_state',
                 'rxsense_state', 'hdcp_mode']:
        result['attributes'][name] = (
            Path('/sys/class/amhdmitx/amhdmitx0') / name).read_text().strip()
    result['end'] = time.monotonic()
    if Path('/proc/sys/kernel/random/boot_id').read_text().strip() != result['boot']:
        raise RuntimeError('Boot changed during capture')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Refusing to overwrite an existing snapshot')
    result = capture()
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
