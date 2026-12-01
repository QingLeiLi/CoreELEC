#!/usr/bin/env python3
"""Create ONLY offline research payloads for one exact borrowed BL30/BL301 pair.

No device, eMMC, bootloader environment, or injection tools are accessed. Native
M3 IRQ23 routing and execution from these padding areas still require hardware
validation. No output is marked flashable. Dependencies: keystone-engine,
capstone; emulator tests additionally require unicorn.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'firmware/wol'
# Full digest in the existing provenance is authoritative for this exact pair.
PROVENANCE = ROOT / 'boards/evidence/build297/bootloader-offline/manifest.json'
BASE = {'bl30': 0x10000000, 'bl301': 0x1000a400}
# Each range lies after the startup zero-clear range and within the ORIGINAL
# decrypted FILE. This does NOT prove that the loader copies the tail to SRAM.
# BL30 has an END marker at 0x1000730c; payloads beyond it must NOT be deployed
# until the actual copy bounds/padding lifetime are independently established.
BLOCKS = [
    ('bl30', 0x10007310, 0x10007334, 'bl30-irq23.S'),
    ('bl30', 0x10007334, 0x10007370, 'bl30-arm.S'),
    ('bl30', 0x10007370, 0x100073b0, 'bl30-disarm.S'),
    ('bl301', 0x1000c550, 0x1000c580, 'bl301-sources.S'),
    ('bl301', 0x1000c580, 0x1000c5c0, 'bl301-poll.S'),
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assemble(source, address):
    # Keystone doesn't accept C comments. Retain human comments in the .S files.
    import re
    source = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
    result, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(source, addr=address)
    if result is None:
        raise ValueError('Assembler produced no code')
    return bytes(result)


def expected_hashes():
    provenance = json.loads(PROVENANCE.read_text())
    # Avoid guessing the schema: demand exactly one matching full hash per file.
    found = {}
    def visit(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in ('bl30.bin', 'bl301.bin') and isinstance(value, dict):
                    found[key[:-4]] = value['sha256']
                visit(value)
        elif isinstance(obj, list):
            for value in obj:
                visit(value)
    visit(provenance)
    if set(found) != set(BASE) or any(len(x) != 64 for x in found.values()):
        raise ValueError('Missing exact pinned plaintext provenance')
    return found


def prepare(inputs, output):
    hashes = expected_hashes()
    original = {n: (inputs / (n+'.bin')).read_bytes() for n in BASE}
    for n, data in original.items():
        if digest(data) != hashes[n]:
            raise ValueError('Unsupported firmware: '+n)
    # BL30 reset clears [5cf0,72d8); 72d8..730c is initialized data, not BSS.
    # The following word is an END marker. Never overwrite or relabel it.
    if struct.unpack_from('<IIII', original['bl30'], 0x174) != (
            0x10005cf0, 0x100072d8, 0x100072d8, 0x1000730c):
        raise ValueError('BL30 layout mismatch')
    if original['bl30'][0x730c:0x7310] != bytes.fromhex('454e44ea'):
        raise ValueError('BL30 END marker mismatch')
    if struct.unpack_from('<II', original['bl301'], 0x154) != (0x1000c548, 0x1000c548):
        raise ValueError('BL301 BSS bounds mismatch')
    patched = {n: bytearray(d) for n, d in original.items()}
    patches = []

    def change(n, address, before, after, purpose):
        offset = address-BASE[n]
        if offset < 0 or offset+len(after) > len(patched[n]) or len(before) != len(after):
            raise ValueError('Patch outside original image')
        if bytes(patched[n][offset:offset+len(before)]) != before:
            raise ValueError('Original bytes mismatch: '+purpose)
        patched[n][offset:offset+len(after)] = after
        patches.append(dict(component=n, address=hex(address), before=before.hex(),
                            after=after.hex(), purpose=purpose))

    for n, start, end, name in BLOCKS:
        code = assemble((SOURCES/name).read_text(), start)
        if len(code) > end-start:
            raise ValueError('Code exceeds reserved padding: '+name)
        # Check the WHOLE reserved range, not just emitted bytes.
        if any(original[n][start-BASE[n]:end-BASE[n]]):
            raise ValueError('Nonempty padding: '+name)
        change(n, start, bytes(len(code)), code, name)
    change('bl30', 0x1000009c, struct.pack('<I', 0x1000016f),
           struct.pack('<I', 0x10007311), 'IRQ23 vector (community routing hypothesis)')
    for address, old, new in [(0x10003d92, 0x10003ca4, 0x10007334),
                              (0x10003df4, 0x10003800, 0x10007370)]:
        change('bl30', address, assemble('bl #'+hex(old), address),
               assemble('bl #'+hex(new), address), 'wrap original wake configuration/cleanup')
    change('bl301', 0x1000aa5c, struct.pack('<I', 0x1000a771),
           struct.pack('<I', 0x1000c551), 'registered wake-source callback')
    change('bl301', 0x1000b726, bytes.fromhex('4a4b1a68'),
           assemble('b.w #0x1000c580', 0x1000b726), 'prepend Ethernet poll, preserve vendor loop')
    manifest = dict(status='OFFLINE_RESEARCH_ONLY_NOT_FOR_FLASH',
                    hardware_irq23_validated=False, padding_execution_validated=False,
                    loader_copies_after_end_marker_validated=False,
                    inputs={n: digest(d) for n, d in original.items()},
                    outputs={n: digest(d) for n, d in patched.items()}, patches=patches,
                    source_hashes={name:digest((SOURCES/name).read_bytes()) for *_, name in BLOCKS})
    output.mkdir(parents=True, exist_ok=False)
    for n, d in patched.items():
        (output/(n+'.offline.bin')).write_bytes(d)
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    for n, start, end, name in BLOCKS:
        code = assemble((SOURCES/name).read_text(), start)
        (output/(name+'.disasm')).write_text('\n'.join(
            f'{i.address:08x}: {i.bytes.hex():8} {i.mnemonic:8} {i.op_str}'
            for i in md.disasm(code, start))+'\n')
    return original, patched, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.input.resolve(), args.output.resolve())
    print('Prepared offline payloads only; hardware routing and deployment remain unvalidated.')
