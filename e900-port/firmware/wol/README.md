# E900 wired deep-sleep WOL: offline research payload v2

**NOT FOR FLASH.** Fixed-input binary patch; no device-writing command. Current
v2 supersedes the original v1 padding design. Preserve borrowed vendor power/
DVFS, BL2/BL31/U-Boot. Do not switch to a different factory BL301.

## Layout and contract

All new executable code is in a 512-byte BL301 extension c600..c800. BL301 grows
from2200 to2400 bytes; BL30 stays7400 bytes, including its unchanged END and
file tail. BL30 has only two changed BL instructions. Its reset vector stays
original; IRQ23's vector is installed by the sleep wrapper after BL301 loading,
with DSB/ISB, then restored after wake cleanup.

| Stage | Action | Original behavior retained |
| --- | --- | --- |
| source callback | source bit9 only for nonzero suspend_from | Complete status/GPIO response and poweroff mask |
| BL30 arm wrapper | Original setup, clear slot/pending, install vector, enableIRQ23 | Timer/IR/CEC/GPIO setup |
| IRQ23 | Vendor bookkeeping, maskIRQ23, publish23 in slot10, vendor scheduler exit | Other IRQs/scheduler code |
| BL301 poll | Consume23 once, original epilogue returns reason10 | Original loop when noETH |
| BL30 disarm wrapper | Original cleanup, mask/pending/slot clear, restore vector | Original power/resume functions |

The handler masks the level interrupt before publishing; Linux has not yet
acknowledged the MAC/PHY. No guessed peripheral register is written. M3 IRQ23,
shared slot10, source bit9 and reason10 are distinct. External GPIO WOL unused.

## Evidence for loading and memory

Pinned BL31's image has a512-byte header; actual entry10100000 corresponds to
fileoffset200. Its loader10101244 transfers by explicit size, limit3000 for
BL301, with512-byte chunks. For BL30 it exports pointer/length to a remote
loader. The old BL30-tail proposal depended on that remote receiver and is
retired. No claim is made that BL30 ROM copying has been fully reconstructed.

Pinned BL30 already contains the actual BL301 receiver10002d10, entered with
destinationa400; it copies each512-byte chunk with original memcpy10004a18,
checks the complete digest and returns only after validation. It does not
truncate at an embedded END. Real M3 emulation copied the whole2400 candidate
and a2600-byte envelope-length boundary case, including all new code. Bad
digest did not complete. Transport command ACK alone does not imply acceptance.

Real nine-task initialization100006cc writes high SRAM stack regions fromcd80
throughd37c, leavingc600..c800 unchanged. Vendor BL301 BSS clear isc548..c548.
This establishes the startup layout in software; runtime stack high-water and
actual hardware execution remain unmeasured.

## Reproduce locally

Use a Python venv with requirements.txt, from the repository root:

```sh
python e900-port/tests/check-wol-firmware.py /path/to/pinned/components
python e900-port/scripts/prepare-wol-firmware.py \
  --input /path/to/pinned/components --output /new/candidate
python e900-port/tests/check-scp-loader.py /path/to/bl31.reference.bin
python e900-port/tests/check-scp-receiver.py \
  /path/to/pinned/components/bl30.bin /new/candidate/bl301.offline.bin
python e900-port/scripts/pack-wol-offline.py \
  --bootloader /path/to/original/bootloader.PARTITION \
  --candidate /new/candidate --gxlimg /path/to/gxlimg --output /new/packed
```

The builder demands exact full plaintext digests from existing provenance. It
checks original hook bytes and new extension bounds. Human-readable .S files
are assembled at fixed addresses; output includes hunks/disassembly/manifest.

Tests execute emitted Thumb instructions, original callback registration,
original source callback, real NVIC helpers and real return epilogue. BL31
sender and M3 receiver tests execute their real copy/compare instructions;
command transport/hash calculation/cache/scheduler primitives are modeled.
Wrong firmware is rejected before output; nonETH paths preserve vector/response.

The packer requires the exact original2096640-byte borrowed container
(the2MiB user footprint has a512-byte prefix before this container). It extracts the
original stages, checks candidate baseline identities, encrypts/decrypts both
payloads, builds FIPv2 and re-extracts it. BL2/BL31/BL33 must remain byte-identical
and new BL30/BL301 encrypted payloads must match exactly. Failed packaging does
not publish a partial output directory. This verifies the tool-level container
roundtrip, not hardware authentication or booting. Private firmware binaries
remain outside git. The research FIP is not an AML Burning Tool image or full
eMMC backup and must not be casually written to an eMMC partition.

Latest local candidate: ../trial-build297/wol-offline-v4; full research container:
../trial-build297/wol-offline-v4-packed.
[Raw proof and reports](../../boards/evidence/build297/wol-port-v2/).

## Remaining gates

1. Prove/measure actual GXLX2 internal-PHY→M3 IRQ23 route. Existing Linux PHY
   driver programs PHY WOL interrupt mask and retains power; this does not prove
   the M3 wiring. Do not translate Linux MAC IRQ26/GIC40 to M3 IRQ23 by number.
2. Verify runtime identity, authentication constraints, recovery path and storage
   write scope before authorizing any deployment. Current repository no-eMMC
   rule applies to further writes; this specific candidate was subsequently
   written only after explicit user authorization. See deployment record below.
3. Single hardware test with BT off: actual deep sleep, no-packet quiet interval,
   timed Magic, wake reason and completed PM/SSH restoration. Deep WCN/BT resume
   remains a separate unresolved issue.

[Current read-only device audit and proposed deployment scope](../../boards/WOL-DEPLOYMENT-REVIEW-20261201.md). This specific candidate was subsequently written under explicit user authorization;
full readback and first software reboot passed. Deep-sleep WOL remains untested.
The generators still produce research artifacts, not a production installer.

## P291 Wi-Fi wake experiment (2026-12-03)

A separate `--wowlan-experimental` offline builder mode adds GPIOX7 / IRQ9 /
slot2 / reason5, preserving the default wired output. It requires the matched
opt-in WCN module; default CP wake is disabled. Real Thumb route/handler/poll
cleanup and full 0x2600 receiver/task initialization tests pass, but physical
Wi-Fi wake and authentication are unverified. No new deployment performed.
See [implementation and exact verification gates](../../boards/WOWLAN-ADAPTATION-20261203.md).
