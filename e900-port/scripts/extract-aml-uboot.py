#!/usr/bin/env python3
"""Extract the fixed generic BL33 used for AML environment construction.

Local files only; no device access or device-unique environment copying.
Requires the same open-source gxlimg and liblz4 used to inspect the base.
"""
import argparse
import ctypes
import ctypes.util
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

BASE_SHA = 'e983a555e01f93a3bd7ad571d74302531e6ed509c3a959641a3ae935593757f6'
UBOOT_SHA = '70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66'


def extract(bootloader, gxlimg, output, library=None):
    bootloader, gxlimg, output = map(Path, (bootloader, gxlimg, output))
    metadata = output.with_suffix(output.suffix+'.json')
    if output.exists() or metadata.exists():
        raise ValueError('Output and metadata must both be new')
    if not bootloader.is_file() or hashlib.sha256(bootloader.read_bytes()).hexdigest() != BASE_SHA:
        raise ValueError('Not the fixed generic E900 Android base bootloader')
    libname = str(library) if library else ctypes.util.find_library('lz4')
    if not libname:
        raise ValueError('Install liblz4 or pass --lz4-library')
    lib = ctypes.CDLL(libname)
    decode = lib.LZ4_decompress_safe
    decode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    decode.restype = ctypes.c_int
    with tempfile.TemporaryDirectory(prefix='e900-bl33-', dir=output.parent) as temporary:
        root = Path(temporary)
        parts = root/'parts'
        parts.mkdir()
        for command in [[gxlimg.resolve(), '--extract', bootloader.resolve(), parts],
                        [gxlimg.resolve(), '-t', 'bl3x', '-d', parts/'bl33.enc', root/'bl33.lz4']]:
            subprocess.run(list(map(str, command)), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        data = (root/'bl33.lz4').read_bytes()
        if len(data) < 128:
            raise ValueError('Truncated BL33 header')
        magic, reserved, header, original_size, compressed_size = struct.unpack_from('<IHHII', data)
        if (magic, header, original_size) != (0x43345a4c, 128, 930168) or header+compressed_size > len(data):
            raise ValueError('Unsupported BL33 LZ4C envelope')
        destination = ctypes.create_string_buffer(original_size)
        source = ctypes.create_string_buffer(data[header:header+compressed_size])
        if decode(source, destination, compressed_size, original_size) != original_size:
            raise ValueError('BL33 decompression failed')
        plain = destination.raw
        if hashlib.sha256(plain).hexdigest() != UBOOT_SHA:
            raise ValueError('Unexpected decompressed BL33')
    with output.open('xb') as stream:
        stream.write(plain)
    with metadata.open('x') as stream:
        json.dump(dict(base_sha256=BASE_SHA, bl33_sha256=UBOOT_SHA,
                       bytes=len(plain), source='generic Android base, not device backup',
                       gxlimg_sha256=hashlib.sha256(gxlimg.read_bytes()).hexdigest(),
                       device_accessed=False), stream, indent=2)
        stream.write('\n')
    print('Extracted generic BL33 for reproducible environment construction:', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bootloader', type=Path, required=True)
    parser.add_argument('--gxlimg', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--lz4-library', type=Path)
    args = parser.parse_args()
    extract(args.bootloader, args.gxlimg, args.output, args.lz4_library)
