#!/usr/bin/env python3
"""Produce a local byte-range review plan ONLY. No device or write command."""
import argparse
import hashlib
import json
from pathlib import Path

RAW = '22f4993a47130712613441bf9fd153aea5f589c4b37cc50f1a499210e7de9a28'
CONTAINER = 'e983a555e01f93a3bd7ad571d74302531e6ed509c3a959641a3ae935593757f6'
CONTAINER_BYTES = 2*1024*1024-512


def sha(data):
    return hashlib.sha256(data).hexdigest()


def plan(snapshot, packed, output):
    current = snapshot.read_bytes()
    if len(current) != 4*1024*1024 or sha(current) != RAW:
        raise ValueError('Wrong/stale baseline: collect and audit again, never force')
    captured = json.loads((snapshot.parent/'manifest.json').read_text())
    if not captured.get('complete') or captured['images']['user-first4m']['sha256'] != sha(current):
        raise ValueError('Missing complete read-only acquisition provenance')
    if sha(current[512:512+CONTAINER_BYTES]) != CONTAINER:
        raise ValueError('Bootloader baseline mismatch')
    verification = json.loads((packed/'verification.json').read_text())
    candidate = (packed/'bootloader.research-not-for-flash.bin').read_bytes()
    if sha(candidate) != verification['container']['sha256']:
        raise ValueError('Candidate container mismatch')
    if len(candidate) % 512 or not 0 < len(candidate) <= CONTAINER_BYTES:
        raise ValueError('Candidate outside original bootloader container')
    # BL2 must be the exact existing stage, not just reported as preserved.
    if candidate[:49152] != current[512:512+49152]:
        raise ValueError('BL2 bytes changed')
    after = bytearray(current)
    after[512:512+len(candidate)] = candidate
    report = dict(status='REVIEW_ONLY_NO_WRITE_AUTHORIZATION',
                  target_proposed='/dev/block/mmcblk0 (user area only; verify current selection before any future write)',
                  android_live_boot=captured['boot'],
                  scope='No boot0/boot1, force_ro, EXT_CSD, key, env or partition-table writes authorized.',
                  proposed_offset=512, proposed_bytes=len(candidate),
                  proposed_end_exclusive=512+len(candidate),
                  expected_before_first4m=sha(current), expected_after_first4m=sha(after),
                  unchanged_prefix_bytes=512, unchanged_suffix_from=512+len(candidate),
                  candidate_sha256=sha(candidate), current_container_sha256=CONTAINER,
                  authentication_hardware_tested=False, irq23_routing_hardware_tested=False,
                  recovery='Fresh full first4MiB baseline retained privately. USB ROM recovery requires the known working Android AML package, matching keys/tool and user physically available. Raw FIP is not an AML image.',
                  prerequisite='Explicit eMMC-write authorization overriding AGENTS.md, current identity recheck and proven recovery readiness. IRQ23 is still a test hypothesis.')
    output.mkdir(parents=True, exist_ok=False)
    (output/'plan.json').write_text(json.dumps(report, indent=2)+'\n')
    # Preview is never copied to the box or exposed as an installer.
    (output/'first4m-after-preview.NOT-FOR-FLASH.bin').write_bytes(after)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot', type=Path, required=True)
    p.add_argument('--packed', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    result = plan(a.snapshot, a.packed, a.output)
    print(json.dumps({k: result[k] for k in ['status', 'proposed_offset', 'proposed_bytes', 'proposed_end_exclusive']}, indent=2))
