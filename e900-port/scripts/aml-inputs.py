#!/usr/bin/env python3
"""Create/validate version-independent AML inputs from recorded USB build evidence.

This stages no partition layout and confers no hardware/release validation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

ROLES = {'Image': 'e900-Image', 'uInitrd': 'e900-uInitrd',
         'SYSTEM': 'SYSTEM', 'board.dtb': 'dtb.img'}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(data)
    return h.hexdigest()


def validate_source(source):
    if not isinstance(source, dict) or not re.fullmatch('[0-9a-f]{40}', str(source.get('commit', ''))):
        raise ValueError('Missing full source commit')
    if not (str(source.get('run', '')).isdigit() or source.get('run') == 'local'):
        raise ValueError('Missing numeric Actions run or explicit local build identity')


def create(output, provenance, usb_metadata, files):
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('Do not overwrite an input manifest')
    provenance, usb_metadata = Path(provenance).resolve(), Path(usb_metadata).resolve()
    source = json.loads(provenance.read_text())
    metadata = json.loads(usb_metadata.read_text())
    validate_source(source)
    if metadata.get('schema') != 2 or str(source['run']) != str(metadata.get('run_id')):
        raise ValueError('Provenance and USB build run mismatch')
    usb_commit = metadata.get('port_source_commit')
    if usb_commit not in (None, '') and usb_commit != source['commit']:
        raise ValueError('Provenance and USB source commit mismatch')
    if metadata.get('board', {}).get('board') != 'gxlx2_p291_1g_e900v21c':
        raise ValueError('Unexpected USB board')
    if not re.fullmatch('[0-9a-f]{64}', str(metadata.get('sha256', ''))):
        raise ValueError('Missing source USB image digest')
    if not metadata.get('build_filename'):
        raise ValueError('Missing build identity')
    recorded = source.get('files', {})
    rows = {}
    for role, fat_name in ROLES.items():
        path = Path(files[role]).resolve()
        if not path.is_file():
            raise ValueError('Missing regular payload: '+str(path))
        value = digest(path)
        if metadata.get('fat_readback', {}).get(fat_name) != value:
            raise ValueError('Payload differs from USB build: '+role)
        if recorded.get(path.name, {}).get('sha256') != value or recorded[path.name].get('bytes') != path.stat().st_size:
            raise ValueError('Payload is not in source provenance: '+role)
        rows[role] = dict(path=os.path.relpath(path, output.parent),
                          bytes=path.stat().st_size, sha256=value)
    if metadata['board'].get('sha256') != rows['board.dtb']['sha256']:
        raise ValueError('Board digest differs from USB payload')
    if len({str(Path(files[role]).resolve()) for role in ROLES}) != len(ROLES):
        raise ValueError('Different payload roles must not alias the same file')
    report = dict(schema=1, kind='e900-aml-inputs',
                  source=dict(commit=source['commit'], run=str(source['run']),
                              build_filename=metadata['build_filename'],
                              usb_image_sha256=metadata['sha256'],
                              provenance_sha256=digest(provenance),
                              usb_metadata_sha256=digest(usb_metadata)),
                  files=rows, status='inputs-only-not-an-aml-image',
                  hardware_validated=False)
    output.write_text(json.dumps(report, indent=2)+'\n')
    return report


def load(path):
    path = Path(path).resolve()
    report = json.loads(path.read_text())
    if report.get('schema') != 1 or report.get('kind') != 'e900-aml-inputs':
        raise ValueError('Not an E900 AML input manifest')
    validate_source(report.get('source'))
    if report.get('status') != 'inputs-only-not-an-aml-image' or report.get('hardware_validated') is not False:
        raise ValueError('Input manifest cannot confer release or hardware validation')
    if set(report.get('files', {})) != set(ROLES):
        raise ValueError('AML inputs must contain exactly Image/uInitrd/SYSTEM/board.dtb')
    files = {}
    for role, row in report['files'].items():
        payload = (path.parent/row['path']).resolve()
        if not payload.is_file() or payload.stat().st_size != row['bytes'] or digest(payload) != row['sha256']:
            raise ValueError('Changed/missing AML payload: '+role)
        files[role] = payload
    if len(set(files.values())) != len(ROLES):
        raise ValueError('Different payload roles must not alias the same file')
    return report, files


def validate_cached(path, image, metadata):
    report, _ = load(path)
    source = report['source']
    board = metadata.get('board', {})
    if (metadata.get('schema') != 2 or
            source['run'] != str(metadata.get('run_id')) or
            source['commit'] != metadata.get('port_source_commit') or
            source['build_filename'] != metadata.get('build_filename') or
            source['usb_image_sha256'] != metadata.get('sha256') or
            board.get('board') != 'gxlx2_p291_1g_e900v21c' or
            board.get('sha256') != report['files']['board.dtb']['sha256']):
        raise ValueError('Cached inputs differ from selected build')
    fat_readback = metadata.get('fat_readback', {})
    for role, fat_name in ROLES.items():
        if report['files'][role]['sha256'] != fat_readback.get(fat_name):
            raise ValueError('Cached payload differs from USB build: '+role)
    if not image.is_file() or image.is_symlink() or digest(image) != metadata['sha256']:
        raise ValueError('Selected USB image differs from build digest')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provenance', required=True, help='Recorded run/commit/files provenance JSON')
    parser.add_argument('--usb-metadata', required=True, help='Matching USB image .img.gz.json')
    parser.add_argument('--image', required=True)
    parser.add_argument('--initrd', required=True)
    parser.add_argument('--system', required=True)
    parser.add_argument('--dtb', required=True, help='Original matching build DTB, not a runtime override')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    create(args.output, args.provenance, args.usb_metadata,
           dict(zip(ROLES, (args.image, args.initrd, args.system, args.dtb))))
    load(args.output)
    print('Recorded matching AML inputs; internal integration and hardware validation remain pending')
