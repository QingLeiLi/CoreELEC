#!/usr/bin/env python3
"""Bounded read-only radio/PM baseline, no scan trigger or suspend.

Deliberately excludes SSIDs, peers, credentials and raw ConnMan profiles.
Cached scan entries prove reception/cache population, not scan completion.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time


def command(args):
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=5)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return -1, '', 'timeout'
    except OSError as error:
        return -2, '', type(error).__name__


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def capture():
    board = Path('/proc/device-tree/coreelec-dt-id').read_bytes().rstrip(b'\0')
    if board != b'gxlx2_p291_1g_e900v21c':
        raise ValueError('Wrong board')
    result = dict(time=time.time(), boot=read('/proc/sys/kernel/random/boot_id'),
                  kernel=command(['uname','-r'])[1].strip(), no_suspend=True,
                  no_scan_trigger=True, services={}, supplicant={}, modules={})
    for name in ('kodi','bluetooth','connman','wpa_supplicant'):
        result['services'][name] = command(['systemctl','is-active',name])[1].strip()
    for prop in ('State','Scanning','BSSs'):
        code, out, error = command(['busctl','--system','get-property',
            'fi.w1.wpa_supplicant1','/fi/w1/wpa_supplicant1/Interfaces/0',
            'fi.w1.wpa_supplicant1.Interface',prop])
        value = out.strip() if prop != 'BSSs' else dict(count=out.count('/BSSs/'))
        result['supplicant'][prop] = dict(returncode=code,value=value,error=error[:200])
    code,out,error = command(['iw','dev','wlan0','scan','dump'])
    result['cached_scan'] = dict(returncode=code,
        BSS_count=sum(line.startswith('BSS ') for line in out.splitlines()),error=error[:200])
    code,out,error = command(['connmanctl','services'])
    result['connman_services'] = dict(returncode=code,
        wifi_count=sum('wifi_' in line for line in out.splitlines()),error=error[:200])
    code,out,error = command(['hciconfig','hci0'])
    result['bluetooth'] = dict(returncode=code,
        status=[line.strip() for line in out.splitlines()
                if 'UP RUNNING' in line or 'errors:' in line],
        sync_fault=read('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault'))
    result['wifi_profiles'] = {name:sum(1 for p in Path(root).glob('wifi_*/settings'))
        for name,root in [('internal','/storage/.cache/connman'),
                          ('USB_reference','/var/media/STORAGE/.cache/connman')]}
    code,out,error = command(['ethtool','eth0'])
    result['ethernet'] = dict(returncode=code,state=[line.strip() for line in out.splitlines()
        if any(token in line for token in ('Supports Wake-on:','Wake-on:','Link detected:'))])
    result['pm'] = dict(timeout=read('/sys/module/gx_pm/parameters/e900_pm_timeout'),
                        tracer=read('/sys/kernel/debug/tracing/current_tracer'))
    for name in ('sprdbt_tty','uwe5621_bsp_sdio','sprdwl_ng'):
        paths=list(Path('/usr/lib/modules').rglob(name+'.ko'))
        if len(paths)==1:
            data=paths[0].read_bytes()
            result['modules'][name]=dict(sha256=hashlib.sha256(data).hexdigest(),
                hci_bounded_wait=b'e900-bt: sync opcode=' in data,
                pm_channel_diagnostics=b'e900-wcn: resume channel=' in data)
    code,out,error=command(['dmesg'])
    result['errors']={token:sum(token in line for line in out.splitlines()) for token in
        ('POWER_SAVE','wakeup fail','WCN ASSERT','e900-bt: sync opcode=','e900-wcn: skip resume commands:')}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=capture()
    if args.output:
        with args.output.open('x') as stream:
            json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(result),flush=True)
