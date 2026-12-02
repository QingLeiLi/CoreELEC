#!/usr/bin/env python3
"""Calculate an INTERNAL BOOT CANDIDATE from backups; never open/write a device.

The raw boot-slot proposal needs a new environment, normal eMMC-enabled DT,
filesystem images and hardware validation. This emits JSON only, not firmware.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import struct
import zlib

MPT_OFFSET = 36 * 1024 * 1024
HEADER_SIZE, ENTRY_SIZE, MAX_PARTS = 24, 40, 32


def read_table(backup, capacity):
    backup = Path(backup)
    if not backup.is_file():
        raise ValueError('Use a regular backup file, never a block device')
    with backup.open('rb') as stream:
        stream.seek(MPT_OFFSET)
        data = stream.read(HEADER_SIZE + ENTRY_SIZE * MAX_PARTS)
    if len(data) < HEADER_SIZE or data[:16] != b'MPT\0' + b'01.00.00\0\0\0\0':
        raise ValueError('Unsupported or truncated MPT header')
    count, checksum = struct.unpack_from('<II', data, 16)
    if not 0 < count <= MAX_PARTS or len(data) < HEADER_SIZE + count * ENTRY_SIZE:
        raise ValueError('Invalid MPT count or truncated entries')
    # Match this pinned vendor driver, whose outer loop reuses the first entry.
    # Do not silently substitute a checksum of all entries.
    calculated = sum(struct.unpack_from('<10I', data, HEADER_SIZE)) * count & 0xffffffff
    if checksum != calculated:
        raise ValueError('MPT vendor checksum mismatch')
    rows = {}
    for index in range(count):
        start = HEADER_SIZE + index * ENTRY_SIZE
        name = data[start:start+16].split(b'\0', 1)[0].decode('ascii')
        size, offset, flags = struct.unpack_from('<QQI', data, start+16)
        if not name or name in rows or not size or offset % 512 or size % 512 or offset+size > capacity:
            raise ValueError('Invalid partition name, alignment or capacity: '+name)
        rows[name] = dict(offset=offset, bytes=size, flags=flags)
    ordered = sorted(rows.values(), key=lambda row: row['offset'])
    if any(a['offset']+a['bytes'] > b['offset'] for a, b in zip(ordered, ordered[1:])):
        raise ValueError('Overlapping MPT partitions')
    return rows


def read_environment(backup):
    backup = Path(backup)
    if not backup.is_file():
        raise ValueError('Use a regular environment backup')
    # This is the verified 64KiB record for this borrowed bootloader, not a
    # generic detector for all Amlogic environments.
    with backup.open('rb') as stream:
        data = stream.read(65536)
    if len(data) != 65536 or struct.unpack_from('<I', data)[0] != zlib.crc32(data[4:]):
        raise ValueError('Environment CRC/layout mismatch')
    pairs = {}
    keep = ('bootcmd', 'start_autoscript', 'start_emmc_autoscript', 'storeboot')
    for field in data[4:].split(b'\0\0', 1)[0].split(b'\0'):
        if b'=' in field:
            key, value = field.split(b'=', 1)
            name = key.decode('ascii')
            if name in keep:
                pairs[name] = value.decode('ascii')
    # Never export device identities or credentials into a generic plan.
    return pairs


def plan(rows, files):
    for name in ('boot', 'bootfiles', 'data'):
        if name not in rows:
            raise ValueError('Required MPT partition missing: '+name)
    offset, entries = 0, []
    addresses = {'Image': 0x11000000, 'uInitrd': 0x15000000, 'board.dtb': 0x18000000}
    for name, address in addresses.items():
        offset = (offset+4095) & ~4095
        size = Path(files[name]).stat().st_size
        read_bytes = (size+511) & ~511
        if not size or offset+read_bytes > rows['boot']['bytes']:
            raise ValueError('Matching payload set exceeds raw boot partition: '+name)
        entries.append(dict(role=name, partition='boot', offset=offset,
                            bytes=size, read_bytes=read_bytes, load_address=address))
        offset += read_bytes
    memory = sorted((e['load_address'], e['load_address']+e['read_bytes']) for e in entries)
    if any(a[1] > b[0] for a, b in zip(memory, memory[1:])):
        raise ValueError('Boot load buffers overlap')
    if Path(files['SYSTEM']).stat().st_size + 32*1024*1024 > rows['bootfiles']['bytes']:
        raise ValueError('SYSTEM leaves insufficient bootfiles filesystem reserve')
    return dict(entries=entries, boot_partition_bytes=rows['boot']['bytes'],
                remaining_bytes=rows['boot']['bytes']-offset,
                filesystems=dict(bootfiles='proposed FAT containing SYSTEM; currently ext',
                                 data='proposed clean ext4 storage; NOT initialized'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True, help='User-area backup covering the MPT')
    parser.add_argument('--env-backup', type=Path, required=True)
    parser.add_argument('--capacity', type=int, required=True, help='Verified physical user-area bytes')
    parser.add_argument('--payload-manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Use a new output file')
    spec = importlib.util.spec_from_file_location('aml_inputs', Path(__file__).with_name('aml-inputs.py'))
    inputs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inputs)
    source, files = inputs.load(args.payload_manifest)
    rows = read_table(args.backup, args.capacity)
    result = dict(schema=1, status='offline-plan-only-NOT-FLASHABLE',
                  source=source['source'],
                  backup_sha256=inputs.digest(args.backup),
                  env_backup_sha256=inputs.digest(args.env_backup),
                  mpt=rows, current_boot_environment=read_environment(args.env_backup),
                  candidate=plan(rows, files), device_accessed=False,
                  pending=['Normal eMMC-enabled DT and controlled partition enumeration',
                           'Actual named-partition read at U-Boot stage',
                           'New environment design, SD/USB rescue and bootargs',
                           'FAT bootfiles / clean storage / unique identity generation',
                           'Internal cold/soft boot and compatible update path',
                           'Final AML and physical flash validation'])
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print('Wrote offline boot candidate plan; no firmware generated and no device accessed')
