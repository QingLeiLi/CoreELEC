#!/usr/bin/env python3
"""Bounded Android sparse conversion for LOCAL image files, never devices.

Only version1/4KiB blocks and RAW/FILL/DONT_CARE are supported. Checksummed
variants are rejected instead of silently dropping integrity checks.
"""
from pathlib import Path
import struct

MAGIC = 0xed26ff3a
RAW, FILL, SKIP = 0xcac1, 0xcac2, 0xcac3
BLOCK = 4096


def regular(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError('A regular non-symlink image file is required')
    return path


def expand(source, target, expected_bytes):
    source, target = regular(source), Path(target)
    if target.exists() or expected_bytes <= 0 or expected_bytes % BLOCK:
        raise ValueError('Refusing to overwrite expanded image')
    with source.open('rb') as stream:
        header = stream.read(28)
        if len(header) != 28:
            raise ValueError('Truncated sparse header')
        magic, major, minor, file_header, chunk_header, block, blocks, chunks, crc = struct.unpack('<I4H4I', header)
        if (magic != MAGIC or (major, minor, file_header, chunk_header, block, crc) != (1, 0, 28, 12, BLOCK, 0)
                or blocks*block != expected_bytes or chunks > source.stat().st_size//12):
            raise ValueError('Unsupported sparse format or partition length')
        created = False
        try:
            with target.open('xb') as output:
                created = True
                total = 0
                for unused in range(chunks):
                    raw_header = stream.read(12)
                    if len(raw_header) != 12:
                        raise ValueError('Truncated chunk header')
                    kind, reserved, count, size = struct.unpack('<2H2I', raw_header)
                    length = count*block
                    if reserved or not count or total+length > expected_bytes:
                        raise ValueError('Invalid sparse chunk extent')
                    if kind == RAW and size == 12+length:
                        remaining = length
                        while remaining:
                            data = stream.read(min(1024*1024, remaining))
                            if not data:
                                raise ValueError('Truncated RAW chunk')
                            output.write(data)
                            remaining -= len(data)
                    elif kind == FILL and size == 16:
                        value = stream.read(4)
                        if len(value) != 4:
                            raise ValueError('Truncated FILL chunk')
                        if value == bytes(4):
                            output.seek(length, 1)
                        else:
                            data = value*(1024*1024//4)
                            remaining = length
                            while remaining:
                                n = min(remaining, len(data))
                                output.write(data[:n])
                                remaining -= n
                    elif kind == SKIP and size == 12:
                        output.seek(length, 1)
                    else:
                        raise ValueError('Unsupported type/length/checksum sparse chunk')
                    total += length
                if total != expected_bytes or stream.read(1):
                    raise ValueError('Sparse output size or trailing data mismatch')
                output.truncate(total)
        except BaseException:
            if created:
                target.unlink(missing_ok=True)
            raise
    return target


def encode(source, target):
    source, target = regular(source), Path(target)
    length = source.stat().st_size
    if not length or length % BLOCK or length//BLOCK > 0xffffffff or target.exists():
        raise ValueError('Invalid raw image size or existing output')
    chunks, created = 0, False
    zero = bytes(1024*1024)
    try:
        with source.open('rb') as stream, target.open('xb') as output:
            created = True
            output.write(bytes(28))
            while True:
                data = stream.read(1024*1024)
                if not data:
                    break
                if len(data) % BLOCK:
                    raise ValueError('Raw input changed alignment during encoding')
                count = len(data)//BLOCK
                if data == zero[:len(data)]:
                    # A fresh filesystem requires actual zero bytes, including
                    # initialized inode tables. DONT_CARE permits old contents
                    # to survive when a burner does not erase first. FILL(0)
                    # states the intended bytes without a large RAW payload.
                    output.write(struct.pack('<2H2I', FILL, 0, count, 16))
                    output.write(bytes(4))
                else:
                    output.write(struct.pack('<2H2I', RAW, 0, count, 12+len(data)))
                    output.write(data)
                chunks += 1
            output.seek(0)
            output.write(struct.pack('<I4H4I', MAGIC, 1, 0, 28, 12, BLOCK, length//BLOCK, chunks, 0))
    except BaseException:
        if created:
            target.unlink(missing_ok=True)
        raise
    return target
