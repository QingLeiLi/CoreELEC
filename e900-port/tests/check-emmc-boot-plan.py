#!/usr/bin/env python3
"""Check offline MPT bounds, environment privacy/CRC and raw-slot capacity gates."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import zlib

spec = importlib.util.spec_from_file_location('plan', Path(__file__).resolve().parents[1]/'scripts/plan-emmc-boot.py')
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)
MIB = 1024 * 1024


def rejected(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError('Invalid layout accepted')


with tempfile.TemporaryDirectory(prefix='e900-emmc-plan-') as temporary:
    root = Path(temporary)
    backup = root/'backup'
    partitions = [('boot', 32*MIB, 128*MIB), ('bootfiles', 512*MIB, 256*MIB), ('data', 1024*MIB, 1024*MIB)]

    def write_table(parts):
        data = bytearray(planner.HEADER_SIZE + planner.MAX_PARTS*planner.ENTRY_SIZE)
        data[:16] = b'MPT\x0001.00.00\0\0\0\0'
        for i, (name, size, offset) in enumerate(parts):
            struct.pack_into('<16sQQII', data, 24+i*40, name.encode(), size, offset, 0, 0)
        checksum = sum(struct.unpack_from('<10I', data, 24))*len(parts) & 0xffffffff
        struct.pack_into('<II', data, 16, len(parts), checksum)
        with backup.open('wb') as stream:
            stream.seek(planner.MPT_OFFSET)
            stream.write(data)

    write_table(partitions)
    rows = planner.read_table(backup, 3*1024*MIB)
    assert set(rows) == {'boot', 'bootfiles', 'data'}
    rejected(lambda: planner.read_table(backup, 1024*MIB))
    write_table(partitions[:2]+[('data', 1024*MIB, 300*MIB)])
    rejected(lambda: planner.read_table(backup, 3*1024*MIB))
    write_table(partitions[:2]+[('boot', 1024*MIB, 1024*MIB)])
    rejected(lambda: planner.read_table(backup, 3*1024*MIB))
    write_table(partitions)
    with backup.open('r+b') as stream:
        stream.seek(planner.MPT_OFFSET+20)
        stream.write(bytes(4))
    rejected(lambda: planner.read_table(backup, 3*1024*MIB))

    env = root/'env'
    body = b'bootcmd=run storeboot\0secret=private\0ssid=\xe4\xb8\xad\0\0'
    body += bytes(65532-len(body))
    env.write_bytes(struct.pack('<I', zlib.crc32(body))+body)
    assert planner.read_environment(env) == {'bootcmd': 'run storeboot'}
    env.write_bytes(bytes(65536))
    rejected(lambda: planner.read_environment(env))

    files = {}
    for name, size in [('Image', 29*MIB), ('uInitrd', 2*MIB), ('board.dtb', 57014), ('SYSTEM', 174*MIB)]:
        path = root/name
        with path.open('wb') as stream:
            stream.truncate(size)
        files[name] = path
    result = planner.plan(rows, files)
    assert result['remaining_bytes'] > 0
    assert all(e['offset'] % 4096 == 0 and e['read_bytes'] % 512 == 0 for e in result['entries'])
    with files['Image'].open('wb') as stream:
        stream.truncate(33*MIB)
    rejected(lambda: planner.plan(rows, files))
print('PASS: backup-only MPT bounds/checksum, environment CRC/privacy and payload capacity')
print('PENDING: hardware named reads, internal boot, update path and final AML')
