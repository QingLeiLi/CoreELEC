#!/usr/bin/env python3
"""Inventory a real AML base and stage CE payloads, without creating flash firmware.

The roundtrip image is Android tooling evidence ONLY. No final CoreELEC .img
is emitted before internal boot/partition layout is validated on hardware.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

spec = importlib.util.spec_from_file_location('aml_inputs', Path(__file__).with_name('aml-inputs.py'))
inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inputs)

EXPECTED = {
    'DDR.USB': '36dd9fa83a9a54ac5a4e52a1bc00329d4bff6ea08987b44f06de5929d295c592',
    'UBOOT.USB': 'b335e722bfb12adfcc775df2962a44b8cb66d9b1f75f49a701849e92b9027422',
    'bootloader.PARTITION': 'e983a555e01f93a3bd7ad571d74302531e6ed509c3a959641a3ae935593757f6',
    'meson1.dtb': '06b2e2981747cd0bc69978d17e902848a1cec0e6b860282a0ff26d7d948847b2',
}
PAYLOADS = {'SYSTEM295': 'SYSTEM', 'e900-Image295': 'Image',
            'e900-uInitrd295': 'uInitrd', 'e900-dtb295': 'board.dtb'}
BASE_FILES = set(EXPECTED) | {'boot.PARTITION', 'logo.PARTITION',
                             'recovery.PARTITION', 'system.PARTITION',
                             'keys.conf', 'platform.conf'}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def invoke(packer, log, *args):
    with log.open('ab') as stream:
        subprocess.run([str(packer), *map(str, args)], stdout=stream,
                       stderr=subprocess.STDOUT, check=True)


def prepare(base, packer, payloads, output, board_dtb, payload_manifest=None):
    # Keep old recorded commands reproducible, but never silently select build295
    # for a new manifest-driven build. Runtime DT overrides are excluded here.
    provenance = None
    if payload_manifest:
        if payloads or board_dtb:
            raise ValueError('Manifest inputs cannot be mixed with legacy payload/DTB overrides')
        provenance, selected = inputs.load(payload_manifest)
    else:
        if not payloads or not board_dtb:
            raise ValueError('Use --payload-manifest, or both legacy --payloads and --board-dtb')
        board_dtb = Path(board_dtb).resolve()
        selected = {dst: board_dtb if dst == 'board.dtb' else Path(payloads).resolve()/src
                    for src, dst in PAYLOADS.items()}
        for role, path in selected.items():
            if not path.is_file():
                raise ValueError('Missing matching CE payload: '+role)
    base, packer, output = [Path(x).resolve() for x in (base, packer, output)]
    if output.exists():
        raise ValueError('Use a new output directory; never overwrite prior evidence')
    if not base.is_file() or base.stat().st_size != 974598692:
        raise ValueError('Expected the inspected E900V22E-YYFROM base image')
    if shutil.disk_usage(output.parent).free < 4*1024**3:
        raise ValueError('Need 4GiB working space')
    output.mkdir()
    (output/'NOT-FLASHABLE.txt').write_text(
        'Preparation workspace only. Tooling roundtrip is ANDROID, not CE.\n'
        'No eMMC boot validation, no final CoreELEC burn image.\n')
    log = output/'packer.log'
    source = output/'base'
    source.mkdir()
    invoke(packer, log, '-c', base)
    invoke(packer, log, '-d', base, source)
    actual = {p.name for p in source.iterdir() if p.is_file()}
    if actual != BASE_FILES | {'image.cfg'}:
        raise ValueError('Unexpected base components; review before reuse')
    for name, expected in EXPECTED.items():
        if digest(source/name) != expected:
            raise ValueError('Unrecognized base component: '+name)
    roundtrip = output/'ANDROID-TOOLING-ROUNDTRIP-NOT-CORELEC.img'
    invoke(packer, log, '-r', source/'image.cfg', source, roundtrip)
    invoke(packer, log, '-c', roundtrip)
    readback = output/'roundtrip-readback'
    readback.mkdir()
    invoke(packer, log, '-d', roundtrip, readback)
    if {p.name for p in readback.iterdir()} != actual:
        raise ValueError('Roundtrip changed the component set')
    items = []
    for name in sorted(BASE_FILES):
        value = digest(source/name)
        if digest(readback/name) != value:
            raise ValueError('Roundtrip changed component: '+name)
        items.append({'name': name, 'bytes': (source/name).stat().st_size,
                      'sha256': value})
    stage = output/'ce-payloads-NOT-INTEGRATED'
    stage.mkdir()
    staged = []
    for dst, source_payload in selected.items():
        shutil.copyfile(source_payload, stage/dst)
        value = digest(source_payload)
        if digest(stage/dst) != value:
            raise ValueError('CE payload copy mismatch')
        if provenance and value != provenance['files'][dst]['sha256']:
            raise ValueError('CE payload changed since input validation: '+dst)
        staged.append({'source': str(source_payload), 'staged': dst, 'sha256': value,
                       'bytes': (stage/dst).stat().st_size})
    report = {'schema': 1, 'status': 'base-roundtrip-verified-ce-not-integrated',
              'base_path': str(base), 'base_sha256': digest(base),
              'packer_path': str(packer), 'packer_sha256': digest(packer),
              'base_components': items, 'ce_payloads': staged,
              'ce_source': provenance['source'] if provenance else None,
              'input_manifest_sha256': digest(Path(payload_manifest)) if payload_manifest else None,
              'legacy_unbound_inputs': not bool(payload_manifest),
              'roundtrip_sha256': digest(roundtrip),
              'final_burn_image': None, 'device_writes': False,
              'pending': ['Read-only eMMC probe without vendor init writes',
                          'Current eMMC bootloader/environment and MPT backup',
                          'SD/USB priority validation',
                          'Internal CE boot and matching partition design',
                          'Unique device keys/MAC preservation policy',
                          'First-boot storage initialization',
                          'Final AML package and hardware burning validation']}
    (output/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'output': str(output), 'status': report['status'],
                      'final_burn_image': None}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True)
    parser.add_argument('--packer', required=True)
    parser.add_argument('--payloads', help='Legacy build295 payload directory only')
    parser.add_argument('--payload-manifest', help='Version-independent matching build input manifest')
    parser.add_argument('--output', required=True)
    parser.add_argument('--board-dtb', help='Legacy explicit tested DTB; mutually exclusive with manifest')
    args = parser.parse_args()
    prepare(args.base, args.packer, args.payloads, args.output, args.board_dtb, args.payload_manifest)
