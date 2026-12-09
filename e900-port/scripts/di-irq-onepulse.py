#!/usr/bin/env python3
"""One-device, one-write DI bit31 experiment; default is a read-only plan.

S922X documents bit31 as unmasked-source IRQ aggregation. This is NOT a
GXLX2 hardware contract or a permanent fix. Do not change bit30 (reserved
in that manual), interrupt trigger type, or driver intr_mode in this trial.
The driver's existing acknowledgement may immediately clear bit31 again;
one extra completion is useful evidence, continuous playback is not promised.
"""
import argparse
import json
from pathlib import Path
import re
import socket
import subprocess
import time

BOOT = 'c7decc5a-38b3-48aa-b224-ab14815022fe'
REGISTER = 0xd0105cc0  # VCBUS 0x1730, fixed DI_INTR_CTRL only.
BIT31 = 1 << 31
ACCESS = Path('/sys/kernel/debug/aml_reg/paddr')


def write_word(value, enabled):
    """Never echo W1C status: low16 MUST be zero, including on rollback."""
    assert 0 <= value <= 0xffffffff
    return (value & 0x7fff0000) | (BIT31 if enabled else 0)


def eligible(value, state):
    return (value & 0xc0000000 == 0 and value & 0xffff == 3
            and value & 0x30000 == 0
            and state['init_flag'] == 1
            and state['in_seq'] == 1 and state['pre_ready_seq'] == 0
            and state['pre_de_busy'] == 1 and state['pre_de_process_done'] == 0)


def reg_read():
    # Driver source: one hex token changes only the cached read address;
    # two tokens invoke ioremap + writel. Require returned address to match.
    assert state_read()['init_flag'] == 1, 'DI is not live; do not access hardware'
    ACCESS.write_text('%x\n' % REGISTER)
    text = ACCESS.read_text().strip()
    match = re.fullmatch(r'\[0x([0-9a-fA-F]+)\] = 0x([0-9a-fA-F]+)', text)
    assert match and int(match[1], 16) == REGISTER, text
    return int(match[2], 16)


def reg_write(value):
    assert value & 0xffff == 0, 'W1C completion bits must not be acknowledged'
    assert state_read()['init_flag'] == 1, 'DI is not live; do not access hardware'
    ACCESS.write_text('%x %x\n' % (REGISTER, value))


def rpc(method, params=None):
    with socket.create_connection(('127.0.0.1', 9090), 3) as conn:
        conn.settimeout(8)
        conn.sendall(json.dumps(dict(jsonrpc='2.0', id=1, method=method,
                                    params=params or {})).encode())
        data = b''
        while True:
            block = conn.recv(65536)
            if not block:
                raise RuntimeError('RPC connection closed')
            data += block
            try:
                result = json.loads(data)
                break
            except ValueError:
                continue
    if 'error' in result:
        raise RuntimeError(str(result['error']))
    return result['result']


def state_read():
    text = Path('/sys/kernel/debug/di/state').read_text()
    match = re.search(r'\binit_flag\s+(\d+)', text)
    assert match, 'Missing DI live state'
    result = {'init_flag': int(match[1])}
    for name in ('in_seq', 'pre_ready_seq', 'pre_de_busy',
                 'pre_de_process_done', 'pre_de_irq_timeout_count'):
        match = re.search(r'^\s*' + name + r'\s*=\s*(\d+)', text, re.M)
        assert match, name
        result[name] = int(match[1])
    return result


def snapshot():
    return dict(uptime=Path('/proc/uptime').read_text(), state=state_read(),
                register=reg_read(),
                irq=[l for l in Path('/proc/interrupts').read_text().splitlines()
                     if 'pre_di' in l],
                vdec=Path('/sys/class/vdec/vdec_status').read_text())


def wait_stall():
    # IPTV needs a keyframe/PMT before DI sees any vframe. A fixed 1s sleep
    # was insufficient on hardware. Never use MMIO while init_flag is zero.
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        state = state_read()
        if state['init_flag'] == 1 and state['in_seq']:
            assert state['in_seq'] == 1 and state['pre_ready_seq'] == 0, 'Expected stall not reproduced'
            if state['pre_de_busy'] == 1 and state['pre_de_process_done'] == 0:
                candidate = snapshot()
                sampled = candidate['state']
                assert sampled['in_seq'] == 1 and sampled['pre_ready_seq'] == 0, 'Expected stall not reproduced'
                if eligible(candidate['register'], sampled):
                    return candidate
        time.sleep(.1)
    raise TimeoutError('No qualified live DI stall within 8s; no experimental write')


def stop():
    for player in rpc('Player.GetActivePlayers'):
        rpc('Player.Stop', dict(playerid=player['playerid']))
    limit = time.monotonic() + 5
    while rpc('Player.GetActivePlayers'):
        if time.monotonic() > limit:
            raise RuntimeError('Player did not stop')
        time.sleep(.2)


def run(output):
    assert Path('/proc/sys/kernel/random/boot_id').read_text().strip() == BOOT
    assert Path('/proc/device-tree/amlogic-dt-id').read_bytes() == b'gxlx2_p291_1g\0'
    bypass = Path('/sys/module/di/parameters/bypass_all')
    trace = Path('/sys/module/di/parameters/e900_di_trace')
    assert bypass.read_text().strip() == '1', 'Start from confirmed bypass picture'
    assert Path('/sys/module/di/parameters/e900_di_legacy').read_text().strip() == 'Y'
    assert trace.read_text().strip() == 'N'
    item = rpc('Player.GetItem', dict(playerid=1, properties=['title']))['item']
    assert item['type'] == 'channel' and item['id'] == 44
    assert item['label'] == 'CCTV-1高清'
    output = Path(output)
    output.mkdir(mode=0o700)  # Exclusive: never repeat an uncertain write.
    report = dict(boot=BOOT, channel=item, status='started', register=REGISTER)
    disturbed = touched = False
    try:
        disturbed = True
        stop()
        bypass.write_text('0')
        trace.write_text('1')
        # Refresh each 5s rate bucket before the FIRST active frame.
        time.sleep(5.2)
        report['open'] = rpc('Player.Open', dict(item=dict(channelid=44)))
        time.sleep(1)  # Allow Kodi's asynchronous open to publish the channel.
        current = rpc('Player.GetItem', dict(playerid=1))['item']
        assert current.get('type') == 'channel' and current.get('id') == 44
        before = wait_stall()
        report['before'] = before
        assert eligible(before['register'], before['state']), 'Expected stall not reproduced'
        word = write_word(before['register'], True)
        report['write'] = dict(word=word, note='one bit31 set; low16 W1C zero')
        touched = True
        reg_write(word)  # The ONLY experimental write; no repeated nudges.
        report['immediate'] = snapshot()
        time.sleep(.2)
        report['after_200ms'] = snapshot()
        time.sleep(1)
        report['after_1200ms'] = snapshot()
        report['status'] = 'observed-not-a-permanent-fix'
    except BaseException as error:
        report.update(status='failed-or-invalid', error=repr(error))
        raise
    finally:
        # Clear only the owned control bit, preserve CURRENT masks and avoid
        # W1C acknowledgement. Do it while DI is still live, before stopping.
        cleanup = {}
        try:
            if touched:
                if state_read()['init_flag'] == 1:
                    value = reg_read()
                    cleanup['before_control_restore'] = value
                    if value & BIT31:
                        reg_write(write_word(value, False))
                    cleanup['after_control_restore'] = reg_read()
                else:
                    cleanup['control_restore_skipped'] = 'DI no longer live; no gated MMIO access'
            cleanup['dmesg_saved'] = True
            (output / 'dmesg.txt').write_bytes(subprocess.check_output(['dmesg']))
        finally:
            try:
                if disturbed:
                    stop()
                    bypass.write_text('1')
                    cleanup['reopen'] = rpc('Player.Open', dict(item=dict(channelid=44)))
            finally:
                trace.write_text('0')
                cleanup['bypass'] = bypass.read_text().strip()
                cleanup['trace'] = trace.read_text().strip()
                report['cleanup'] = cleanup
                (output / 'result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--output', default='/storage/e900-validation-47465732933/di-bit31-onepulse')
    args = parser.parse_args()
    if args.apply:
        run(args.output)
    else:
        print('PLAN ONLY: stop CCTV1, bypass0, observe qualified stall; set only DI_INTR_CTRL bit31 once with low16=0; capture IRQ/ready; clear owned bit if needed; restore bypass1/CCTV1. No BL/ENV/system or bit30 writes.')
