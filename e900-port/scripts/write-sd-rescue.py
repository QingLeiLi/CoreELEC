#!/usr/bin/env python3
"""Explicitly authorized write of the prepared image to the known 2GB SD only."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

ROOT = Path('/storage/e900-sd-rescue-20261129')
TARGET = Path('/dev/mmcblk0')


def main():
    if sys.argv[1:] != ['--authorized-erase-sd'] or os.geteuid() != 0:
        raise SystemExit('Requires explicit user authorization and root')
    assert Path('/sys/block/mmcblk0/device/type').read_text().strip() == 'SD'
    assert int(Path('/sys/block/mmcblk0/size').read_text()) == 3956736
    assert Path('/sys/firmware/devicetree/base/emmc@d0074000/status').read_bytes() == b'disabled\0'
    assert stat.S_ISBLK(TARGET.stat().st_mode)
    assert (ROOT/'READY').is_file() and not (ROOT/'WRITTEN.json').exists()
    backup = Path('/storage/e900-sd-backup-20261129/sd-files.tar')
    assert backup.stat().st_size == 193159168
    original = subprocess.check_output(['blkid', '/dev/mmcblk0p1'], text=True)
    assert 'UUID="FAAC-E128"' in original
    mounts = [line.split() for line in Path('/proc/mounts').read_text().splitlines()]
    for name in ['/flash', '/storage']:
        assert any(m[0].startswith('/dev/sda') and m[1] == name for m in mounts)
    image = ROOT/'e900-sd-rescue-build295.img'
    assert image.stat().st_size == 1610612736
    metadata = json.loads((ROOT/'manifest.json').read_text())
    # Unmount the old card before touching its partition table.
    for m in reversed(mounts):
        if m[0] == str(TARGET) or m[0].startswith(str(TARGET)+'p'):
            subprocess.run(['umount', m[1]], check=True)
    assert not any(line.split()[0].startswith(str(TARGET))
                   for line in Path('/proc/mounts').read_text().splitlines())
    before = time.monotonic()
    expected = hashlib.sha256()
    size = image.stat().st_size
    with image.open('rb') as source, TARGET.open('r+b', buffering=0) as target:
        fcntl.flock(target.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = 0
        while True:
            data = source.read(4*1024*1024)
            if not data:
                break
            expected.update(data)
            view = memoryview(data)
            while view:
                n = target.write(view)
                if not n:
                    raise OSError('Short SD write')
                view = view[n:]
            done += len(data)
            if done % (64*1024*1024) == 0:
                print('WRITE', done//1048576, '/', size//1048576, 'MiB', flush=True)
        assert done == size
        os.fsync(target.fileno())
        # Flush block buffers before readback, rather than compare cached writes.
        fcntl.ioctl(target.fileno(), 0x1261)  # BLKFLSBUF
        target.seek(0)
        actual = hashlib.sha256()
        left = size
        while left:
            data = target.read(min(left, 4*1024*1024))
            if not data:
                raise OSError('Short SD readback')
            actual.update(data)
            left -= len(data)
            if left % (64*1024*1024) == 0:
                print('READBACK', (size-left)//1048576, '/', size//1048576, 'MiB', flush=True)
        assert actual.digest() == expected.digest(), 'SD image readback mismatch'
        fcntl.ioctl(target.fileno(), 0x125f)  # BLKRRPART, only after verification
    result = {'status': 'written and full image readback matched', 'device': str(TARGET),
              'bytes': size, 'sha256': actual.hexdigest(),
              'elapsed_seconds': round(time.monotonic()-before, 1),
              'boot_uuid': metadata['boot_uuid'], 'storage_uuid': metadata['storage_uuid'],
              'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'boot_test': 'pending', 'sd_priority': 'pending', 'emmc_written': False,
              'rebooted': False}
    (ROOT/'WRITTEN.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
