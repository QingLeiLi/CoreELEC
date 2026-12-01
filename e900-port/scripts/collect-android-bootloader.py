#!/usr/bin/env python3
"""Read-only rooted Android bootloader snapshots over old ADB's text shell.

No reboot, mount, partition switch, flash, force_ro change, or remote file write.
Binary data is base64 encoded remotely to avoid Android4.4 PTY CRLF corruption.
Private raw snapshots stay in the explicitly selected local output directory.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

DEVICES = {
    'user-first4m': '/dev/block/mmcblk0',
    'boot0-first4m': '/dev/block/mmcblk0boot0',
    'boot1-first4m': '/dev/block/mmcblk0boot1',
    'bootloader-alias': '/dev/block/bootloader',
}
EXPECTED_BYTES = 4*1024*1024
BUSYBOX = '/system/xbin/busybox'


def collect(serial, output):
    def shell(command):
        return subprocess.run(['adb', '-s', serial, 'shell', command], check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90).stdout
    if not re.search(rb'\buid=0\(', shell('id')):
        raise ValueError('Root ADB is required')
    output.mkdir(parents=True, exist_ok=False)
    report = dict(complete=False, captured_at=time.time(), boot=shell(
        'cat /proc/sys/kernel/random/boot_id').decode().strip(), images={})
    (output/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    (output/'partitions.txt').write_bytes(shell('cat /proc/partitions'))
    for name, device in DEVICES.items():
        read = f'{BUSYBOX} dd if={device} bs=1048576 count=4 2>/dev/null'
        encoded = shell(read+' | '+BUSYBOX+' base64')
        data = base64.b64decode(b''.join(encoded.split()), validate=True)
        if len(data) != EXPECTED_BYTES:
            raise ValueError(f'{name}: expected4MiB, got{len(data)}')
        digest = hashlib.sha256(data).hexdigest()
        remote = shell(read+' | '+BUSYBOX+' sha256sum').decode().strip()
        if not remote.startswith(digest+' '):
            raise ValueError('Second remote read/hash mismatch: '+name)
        (output/(name+'.bin')).write_bytes(data)
        report['images'][name] = dict(device=device, bytes=len(data), sha256=digest,
                                     remote_sha256_matches=True)
        (output/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
        print(name, len(data), digest, flush=True)
    user = (output/'user-first4m.bin').read_bytes()
    for name in ['boot0-first4m', 'boot1-first4m', 'bootloader-alias']:
        report['images'][name]['equals_user_first4m'] = (output/(name+'.bin')).read_bytes() == user
    report['scope'] = ('Only the first4MiB of each listed node was read. Equal views do not prove independent hardware boot areas or which area BootROM selects.')
    report['complete'] = True
    (output/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    collect(args.serial, args.output.resolve())
