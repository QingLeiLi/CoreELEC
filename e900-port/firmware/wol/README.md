# E900 wired deep-sleep WOL: offline research payload

**NOT FOR FLASH.** This is a fixed-input binary patch, not a generic community
BL301 build or an installer. There is no device-writing command in this directory.
It preserves the currently borrowed vendor power/DVFS code; it does not switch
to the different factory BL301 or replace BL2/BL31/U-Boot.

## Scope

`prepare-wol-firmware.py` only accepts the two full plaintext SHA256 identities
already recorded in `boards/evidence/build297/bootloader-offline/manifest.json`.
It assembles the adjacent readable `.S` files at their fixed Thumb addresses,
checks all original hook bytes and zero padding, and produces an explicit
`OFFLINE_RESEARCH_ONLY_NOT_FOR_FLASH` manifest and changed-region disassembly.
The original binaries are private local inputs and are not added to this repo.

| Stage | Patch | Retained behavior |
| --- | --- | --- |
| source response | Add source bit9 only for nonzero suspend_from | Original status/GPIO records, poweroff response unchanged |
| BL30 arm | Original setup, slot reset, NVIC pending clear, enable IRQ23 | Original timer/IR/CEC/GPIO setup |
| IRQ23 | Vendor wrapper bookkeeping, mask IRQ23, publish23 to slot10, vendor scheduler exit | Other vector entries and scheduling implementation |
| BL301 loop | Consume slot10 and use original return epilogue with reason10 | Displaced CEC loads replayed, original loop if no ETH event |
| BL30 disarm | Original cleanup, ETH mask/pending/slot cleanup when advertised | Original resume/power functions |

IRQ masking on first entry prevents a level signal that Linux has not yet
acknowledged from repeatedly interrupting the M3 polling task. No guessed PHY/MAC
register write is introduced. Source bit9, return reason10, shared slot10 and
M3 IRQ23 are separate numbering spaces. The external GPIO WOL option is unused.

## Local verification

Create a Python venv with `requirements.txt`, then from the repository root:

```sh
python e900-port/tests/check-wol-firmware.py /path/to/decrypted/borrowed/components
python e900-port/scripts/prepare-wol-firmware.py \
  --input /path/to/decrypted/borrowed/components --output /new/offline/directory
```

The emulator executes emitted Thumb bytes including the original source callback
and real NVIC-write helpers. It verifies source response preservation, suspend
versus poweroff, arm/disarm gating and ordering, IRQ masking before publication,
vendor scheduler entry/exit arguments, callee-saved registers/stack, exact event
consumption, fallback instructions and rejection of wrong input before output.
Original scheduling callbacks and original BL30 setup/cleanup are mocked in the
wrapper tests. This does not emulate real peripheral interrupts or power rails.
Only patch-declared bytes may change; both plaintext lengths remain unchanged.

The local candidate has also passed gxlimg `-t bl3x -c` then `-d` with exact
plaintext comparison. That verifies this tool's envelope roundtrip, **not** the
SoC's authentication, a complete FIP package, or boot compatibility.

## Remaining gates before any deployment

1. Verify actual GXLX2 M3 IRQ23 PHY/MAC routing, rather than copying GXL naming.
2. Verify the loader really copies the original file tail and that it remains
   executable/unmodified. BL30 padding begins immediately after the END marker
   at1000730c; the startup clear range ends72d8, while72d8..730c is initialized
   data. A zero-filled file tail alone is not an approved code cave. BL301's
   startup BSS bounds are c548..c548, but its tail loading also needs proof.
3. Audit request/response state and runtime ownership, then verify the full
   container preserves unmodified stages and can be recovered using USB ROM.
4. Obtain deployment authorization for that concrete, reviewed payload. Existing
   instruction to start implementation does not override the no-eMMC constraint.
5. Hardware validation: BT off, genuine deep sleep, a no-packet quiet interval,
   timed Magic, actual wake reason and completed Linux PM/SSH restoration. WCN
   deep-resume failure remains a separate issue; never call timeout isolation
   successful Bluetooth recovery.

Next investigation is the BL30/BL301 SRAM copy path, not another default `mem`
attempt or blind injection of a community blob.
