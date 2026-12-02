#!/usr/bin/env python3
"""Extract paired AML payloads from a generated USB artifact, not a live backup.

Only the first FAT partition is decompressed. No user storage, mounts or devices.
"""
import argparse
import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


inputs = module('aml_inputs', 'aml-inputs.py')
usb = module('usb_image', 'prepare-usb-image.py')


def extract(image, metadata_path, mcopy, output, commit=None):
    image, metadata_path, mcopy, output = map(Path, (image, metadata_path, mcopy, output))
    if output.exists() or not image.is_file() or image.is_symlink():
        raise ValueError('Use a generated image file and new output directory')
    metadata = json.loads(metadata_path.read_text())
    recorded = metadata.get('port_source_commit')
    if recorded and commit and recorded != commit:
        raise ValueError('Explicit commit differs from artifact source')
    commit = recorded or commit
    source = dict(commit=commit, run=metadata.get('run_id'))
    inputs.validate_source(source)
    if metadata.get('schema') != 2 or inputs.digest(image) != metadata.get('sha256'):
        raise ValueError('USB artifact metadata/digest mismatch')
    if metadata.get('board', {}).get('board') != 'gxlx2_p291_1g_e900v21c':
        raise ValueError('USB artifact targets another board')
    if shutil.disk_usage(output.parent).free < 2*1024**3:
        raise ValueError('Need 2GiB local working space')
    output.mkdir()
    selected = {}
    with tempfile.TemporaryDirectory(prefix='fat-', dir=output) as temporary:
        raw = Path(temporary)/'fat-prefix.raw'
        with gzip.open(image, 'rb') as stream, raw.open('xb') as target:
            header = stream.read(512)
            if len(header) != 512 or header[510:] != b'\x55\xaa':
                raise ValueError('Missing MBR')
            start, count = struct.unpack_from('<II', header, 454)
            end = (start+count)*512
            if header[450] not in (6, 11, 12, 14) or start < 1 or count < 1 or end > 2*1024**3:
                raise ValueError('Unsupported generated FAT partition extent')
            target.write(header)
            remaining = end-512
            while remaining:
                data = stream.read(min(remaining, 1024*1024))
                if not data:
                    raise ValueError('Truncated FAT partition')
                target.write(data)
                remaining -= len(data)
        offset = usb.fat_offset(raw)
        for role, name in inputs.ROLES.items():
            path = output/name
            subprocess.run([str(mcopy), '-i', str(raw)+'@@'+str(offset), '::/'+name, str(path)], check=True)
            if inputs.digest(path) != metadata.get('fat_readback', {}).get(name):
                raise ValueError('Extracted payload differs from build: '+role)
            selected[role] = path
    provenance = dict(source, files={path.name:dict(bytes=path.stat().st_size,
                                                  sha256=inputs.digest(path)) for path in selected.values()})
    prov = output/'provenance.json'
    prov.write_text(json.dumps(provenance, indent=2)+'\n')
    local_meta = output/'usb-metadata.json'
    shutil.copyfile(metadata_path, local_meta)
    inputs.create(output/'inputs.json', prov, local_meta, selected)
    inputs.load(output/'inputs.json')
    print('Extracted matching build inputs:', output/'inputs.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['image', 'metadata', 'mcopy', 'output']:
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--source-commit', help='Full Actions source SHA for older metadata only')
    args = parser.parse_args()
    extract(args.image, args.metadata, args.mcopy, args.output, args.source_commit)
