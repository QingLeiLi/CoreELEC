#!/usr/bin/env python3
"""Copy a verified E900 USB artifact and personalize only its STORAGE partition."""
import argparse
import gzip
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

spec = importlib.util.spec_from_file_location('radio_preset', Path(__file__).with_name('radio-preset.py'))
radio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(radio)
spec = importlib.util.spec_from_file_location('usb_image', Path(__file__).with_name('prepare-usb-image.py'))
usb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(usb)


def prepare(source, metadata, preset, output, debugfs=None):
    public = json.loads(metadata.read_text())
    if (public['board']['board'] != radio.BOARD or not source.is_file() or source.is_symlink()
            or usb.sha256(source) != public['sha256']):
        raise ValueError('Use the original E900 USB image and its matching build JSON')
    if output.exists() or output.is_symlink() or not output.name.endswith('.img.gz'):
        raise ValueError('Use a new output .img.gz path')
    with tempfile.TemporaryDirectory(prefix='e900-private-usb-', dir=output.parent) as directory:
        scratch = Path(directory)
        disk = scratch/'device.img'
        with gzip.open(source, 'rb') as compressed, disk.open('xb') as expanded:
            shutil.copyfileobj(compressed, expanded)
        fat_start = usb.fat_offset(disk)
        with disk.open('r+b') as expanded:
            mbr = expanded.read(512)
            fat_count = struct.unpack_from('<I', mbr, 458)[0]
            start, count = struct.unpack_from('<II', mbr, 470)
            offset, length = start * 512, count * 512
            if (mbr[466] != 0x83 or not count or offset < fat_start + fat_count * 512
                    or offset + length > disk.stat().st_size):
                raise ValueError('Invalid E900 STORAGE partition')
            expanded.seek(offset)
            before = expanded.read(length)
            if before[1080:1082] != b'\x53\xef' or before[1144:1160].rstrip(b'\0') != b'STORAGE':
                raise ValueError('Second USB partition must be ext4 labeled STORAGE')
            part = scratch/'storage.ext4'
            part.write_bytes(before)
            count = radio.provision_ext4(part, preset, debugfs)
            if part.stat().st_size != length:
                raise ValueError('STORAGE partition size changed')
            expanded.seek(offset)
            with part.open('rb') as updated:
                shutil.copyfileobj(updated, expanded)
        candidate = scratch/'private.img.gz'
        with disk.open('rb') as expanded, gzip.open(candidate, 'xb', compresslevel=3) as compressed:
            shutil.copyfileobj(expanded, compressed)
        candidate.chmod(0o600)
        # Publish only after all writes and readback checks have completed.
        os.link(candidate, output)
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('image', 'metadata', 'preset', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--debugfs', type=Path)
    args = parser.parse_args()
    count = prepare(args.image, args.metadata, args.preset, args.output, args.debugfs)
    print(f'Personalized USB image created with {count} verified configuration files: {args.output}')
