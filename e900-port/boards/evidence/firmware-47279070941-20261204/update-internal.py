#!/usr/bin/env python3
"""One-device coordinated update; preserve raw slot offsets, storage and all other ENV keys.

Bound to boot67542f36 and run47279070941; user explicitly authorized root eMMC update. No BL/MPT/data writes, no automatic reboot.
Old files remain on FAT for the running loop mount and under private storage for rollback.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import zlib

ROOT = Path('/storage/e900-validation-47279070941')
FLASH = Path('/flash')
NAMES = ('e900-Image', 'e900-uInitrd', 'dtb.img', 'SYSTEM')
EXPECTED_BOOT = '67542f36-b413-4e52-8dfd-0bce86dd78f5'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(kind, **data):
    with (ROOT/'deployment.jsonl').open('a') as output:
        output.write(json.dumps(dict(kind=kind, **data))+'\n')
        output.flush()
        os.fsync(output.fileno())
    print(kind, flush=True)


def block(path, minor, size):
    st = os.stat(path)
    assert stat.S_ISBLK(st.st_mode) and os.major(st.st_rdev) == 179 and os.minor(st.st_rdev) == minor
    with open(path, 'rb') as stream:
        data = stream.read(size)
    assert len(data) == size
    return data


def write_block(path, data):
    fd = os.open(path, os.O_RDWR | os.O_EXCL)
    try:
        offset = 0
        while offset < len(data):
            count = os.pwrite(fd, data[offset:offset+1048576], offset)
            assert count > 0
            offset += count
        os.fsync(fd)
        assert os.pread(fd, len(data), 0) == data, 'block readback mismatch'
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    assert Path('/proc/sys/kernel/random/boot_id').read_text().strip() == EXPECTED_BOOT
    assert '/dev/bootfiles /flash vfat ro,' in Path('/proc/mounts').read_text()
    assert '/dev/data /storage ext4 rw,' in Path('/proc/mounts').read_text()
    provenance = json.loads((ROOT/'new/provenance.json').read_text())
    assert provenance['commit'] == '6d778b770a6be658b9300ca2c48d1243ded5b096'
    assert provenance['run'] == '47279070941'
    for name, entry in provenance['files'].items():
        assert sha((ROOT/'new'/name).read_bytes()) == entry['sha256']
    converted = ROOT/'new/internal.dtb'
    assert converted.exists()
    dt_record = json.loads(converted.with_suffix('.dtb.json').read_text())
    assert dt_record['mode'] == 'mpt-rw' and dt_record['bus_width'] == 8 and dt_record['controller_contract'] == 'factory-v3-8bit-ddr'
    assert dt_record['source_sha256'] == provenance['files']['dtb.img']['sha256']
    assert sha(converted.read_bytes()) == dt_record['output_sha256']
    files = {n: (converted if n == 'dtb.img' else ROOT/'new'/n).read_bytes() for n in NAMES}
    assert files['e900-Image'][56:60] == b'ARMd' and b'e900_emmc_mpt=' in files['e900-Image']
    assert files['SYSTEM'][:4] == b'hsqs'
    env = block('/dev/env', 4, 8*1024*1024)
    raw = block('/dev/boot', 12, 32*1024*1024)
    assert struct.unpack_from('<I', env)[0] == zlib.crc32(env[4:65536]) & 0xffffffff
    fields = env[4:65536].split(b'\0\0', 1)[0].split(b'\0')
    values = dict(f.split(b'=', 1) for f in fields)
    assert len(values) == len(fields)
    old_command = values[b'start_emmc_autoscript']
    assert b'e900_emmc_mpt=rw' in old_command, 'MPT RW boot argument missing'
    reads = re.findall(rb'store read boot (0x[0-9a-f]+) (0x[0-9a-f]+) (0x[0-9a-f]+)', old_command)
    assert reads == [(b'0x11000000', b'0x0', b'0x1bba200'),
                     (b'0x15000000', b'0x1bbb000', b'0x3b7c00'),
                     (b'0x18000000', b'0x1f73000', b'0xe000')]
    new_raw = bytearray(raw)
    command = old_command
    for i, (address, start, length) in enumerate(reads):
        name = NAMES[i]
        offset, old_length = int(start, 16), int(length, 16)
        new_length = max(old_length, (len(files[name])+511) & ~511)
        limit = int(reads[i+1][1], 16) if i < 2 else len(raw)
        assert offset+new_length <= limit
        new_raw[offset:offset+new_length] = files[name]+bytes(new_length-len(files[name]))
        before = b'store read boot '+address+b' '+start+b' '+length
        after = b'store read boot '+address+b' '+start+b' '+hex(new_length).encode()
        assert command.count(before) == 1
        command = command.replace(before, after)
    # These image/initrd/DTB sizes fit the existing slots and read lengths.
    assert command == old_command, "Unexpected boot read growth; stop before any write"
    new_fields = [b'start_emmc_autoscript='+command if f.startswith(b'start_emmc_autoscript=') else f for f in fields]
    body = b'\0'.join(new_fields)+b'\0\0'
    assert len(body) <= 65532
    body += bytes(65532-len(body))
    env_record = struct.pack('<I', zlib.crc32(body))+body
    parsed = dict(f.split(b'=',1) for f in body.split(b'\0\0',1)[0].split(b'\0'))
    assert parsed == values
    previous = [FLASH/('.e900-prev470767-'+n) for n in NAMES]
    archived = Path('/storage/e900-validation-47076789435/backup')
    assert all(p.is_file() and (archived/n).is_file() for p,n in zip(previous,NAMES))
    backing = Path('/sys/block/loop0/loop/backing_file').read_text().strip()
    assert '.e900-prev470767-' not in backing, backing
    assert shutil.disk_usage(FLASH).free+sum(p.stat().st_size for p in previous) > sum(map(len,files.values()))+16*1024*1024
    record('preflight', source=provenance['commit'], run=provenance['run'],
           raw_before=sha(raw), raw_after=sha(new_raw), env_before=sha(env),
           changed_env_keys=[], files={k:sha(v) for k,v in files.items()})
    if sys.argv[1:] != ['--apply']:
        return
    backup = ROOT/'backup'
    backup.mkdir(mode=0o700)  # Exclusive backup directory prevents accidental reapplication.
    (backup/'boot.bin').write_bytes(raw)
    (backup/'env.bin').write_bytes(env)
    for name in NAMES:
        shutil.copyfile(FLASH/name, backup/name)
        assert sha((backup/name).read_bytes()) == sha((FLASH/name).read_bytes())
    os.sync()
    # Reclaim only the older inactive FAT rollback group whose exact bytes
    # already exist in private storage. Preserve the currently running SYSTEM.
    for name, old in zip(NAMES, previous):
        assert sha(old.read_bytes()) == sha((archived/name).read_bytes()), name
    record('older_rollback_archived', location=str(archived))
    changed = []
    raw_touched = env_touched = False
    subprocess.run(['mount', '-o', 'remount,rw', '/flash'], check=True)
    try:
        for old in previous:
            old.unlink()
        record('older_fat_rollback_reclaimed')
        assert shutil.disk_usage(FLASH).free > sum(map(len,files.values()))+16*1024*1024
        for name, data in files.items():
            stage = FLASH/('.e900-new-'+name)
            with stage.open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            assert sha(stage.read_bytes()) == sha(data)
        record('staged')
        raw_touched = True
        write_block('/dev/boot', new_raw)
        record('raw_boot_written')
        for name in NAMES:
            old = FLASH/('.e900-prev472790-'+name)
            assert not old.exists()
            (FLASH/name).rename(old)
            changed.append(name)
            (FLASH/('.e900-new-'+name)).rename(FLASH/name)
        os.sync()
        # Read lengths and all ENV keys are unchanged: no ENV write needed.
        assert block('/dev/env',4,len(env)) == env
        record('deployed', rebooted=False, storage_preserved=True, env_written=False,
               env_after=sha(block('/dev/env',4,len(env))))
    except BaseException:
        # Restore the matched old set on runtime failure; this is not power-loss atomic.
        if env_touched:
            write_block('/dev/env', env[:65536])
        if raw_touched:
            write_block('/dev/boot', raw)
        for name in reversed(changed):
            target = FLASH/name
            if target.exists():
                target.unlink()
            (FLASH/('.e900-prev472790-'+name)).rename(target)
        record('rolled_back')
        raise
    finally:
        os.sync()
        subprocess.run(['mount', '-o', 'remount,ro', '/flash'], check=True)


if __name__ == '__main__':
    main()
