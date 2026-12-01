#!/usr/bin/env python3
"""Build/read back an OFFLINE FIP research container; never flash a device."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ORIGINAL = 'e983a555e01f93a3bd7ad571d74302531e6ed509c3a959641a3ae935593757f6'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pack(bootloader, candidate, gxlimg, output):
    if output.exists():
        raise ValueError('Output already exists')
    if sha(bootloader) != ORIGINAL:
        raise ValueError('Unsupported original bootloader')
    manifest = json.loads((candidate/'manifest.json').read_text())
    if manifest['status'] != 'OFFLINE_RESEARCH_ONLY_NOT_FOR_FLASH':
        raise ValueError('Wrong candidate status')
    for n in ['bl30', 'bl301']:
        if sha(candidate/(n+'.offline.bin')) != manifest['outputs'][n]:
            raise ValueError('Candidate hash mismatch: '+n)
    def run(*args):
        subprocess.run([str(gxlimg), *map(str, args)], check=True)
    # Do not publish even a partial output directory on a failed retry.
    with tempfile.TemporaryDirectory(prefix='e900-wol-pack-', dir=output.parent) as temporary:
        work = Path(temporary)
        original = work/'original'; original.mkdir()
        run('--extract', bootloader, original)
        verification = dict(status='OFFLINE_RESEARCH_ONLY_NOT_FOR_FLASH',
                            original_sha256=sha(bootloader), hardware_authenticated=False,
                            originals_preserved={}, payloads={})
        for n in ['bl30', 'bl301']:
            plain = work/(n+'.original.bin')
            run('-t', 'bl3x', '-d', original/(n+'.enc'), plain)
            if sha(plain) != manifest['inputs'][n]:
                raise ValueError('Original component differs from patch baseline: '+n)
            run('-t', 'bl3x', '-c', candidate/(n+'.offline.bin'), work/(n+'.enc'))
            run('-t', 'bl3x', '-d', work/(n+'.enc'), work/(n+'.readback.bin'))
            if (work/(n+'.readback.bin')).read_bytes() != (candidate/(n+'.offline.bin')).read_bytes():
                raise ValueError('Encrypted payload roundtrip failed: '+n)
            verification['payloads'][n] = dict(plaintext_exact=True, sha256=manifest['outputs'][n],
                                              bytes=(candidate/(n+'.offline.bin')).stat().st_size)
        container = work/'bootloader.research-not-for-flash.bin'
        run('-t', 'fip', '--bl2', original/'bl2.sign', '--bl30', work/'bl30.enc',
            '--bl301', work/'bl301.enc', '--bl31', original/'bl31.enc',
            '--bl33', original/'bl33.enc', '--rev', 'v2', container)
        readback = work/'readback'; readback.mkdir()
        run('--extract', container, readback)
        for n in ['bl2.sign', 'bl31.enc', 'bl33.enc']:
            if (readback/n).read_bytes() != (original/n).read_bytes():
                raise ValueError('Unmodified stage changed: '+n)
            verification['originals_preserved'][n] = dict(exact=True, sha256=sha(readback/n))
        for n in ['bl30.enc', 'bl301.enc']:
            if (readback/n).read_bytes() != (work/n).read_bytes():
                raise ValueError('FIP changed candidate: '+n)
        verification['container'] = dict(sha256=sha(container), bytes=container.stat().st_size)
        shutil.copyfile(candidate/'manifest.json', work/'candidate-manifest.json')
        (work/'verification.json').write_text(json.dumps(verification, indent=2)+'\n')
        shutil.move(str(work), str(output))
    return verification


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bootloader', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--gxlimg', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    pack(*(getattr(a, n).resolve() for n in ['bootloader', 'candidate', 'gxlimg', 'output']))
    print('PASS: offline FIP extraction and unchanged-stage/payload roundtrips. NOT authenticated or approved for flash.')
