#!/usr/bin/env python3
"""Execute the pinned factory and borrowed BL301 IR detectors with modeled MMIO."""
import argparse
import hashlib
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_LR, UC_ARM_REG_SP

BASE = 0x1000A400
RETURN = 0x1000FF00
IR_SLOT = 0x1000D394
IR_STATUS = 0xC8100598
IR_FRAME = 0xC8100594
POWER_FRAME = 0x23DC4CB3
DOWN_FRAME = 0x2DD24CB3
CASES = {
    'power': (42, 8, POWER_FRAME, 0, 2),
    'down': (42, 8, DOWN_FRAME, 0, None),
    'not_ready': (42, 0, POWER_FRAME, 0, None),
    'no_irq': (0xFFFFFFFF, 8, POWER_FRAME, 0, None),
    'zero_frame': (42, 8, 0, 0, None),
    'configured_key': (42, 8, DOWN_FRAME, DOWN_FRAME, 2),
}


def write_word(cpu, address, value):
    cpu.mem_write(address, struct.pack('<I', value))


def check(label, path, expected_hash, entry, wait, key_slot):
    blob = path.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == expected_hash, path
    for mode in (0, 1):
        for name, (irq, status, frame, configured, reason) in CASES.items():
            cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
            cpu.mem_map(0x10000000, 0x10000)
            cpu.mem_map(0xC8100000, 0x1000)
            cpu.mem_map(0xC8834000, 0x1000)
            cpu.mem_write(BASE, blob)
            cpu.mem_write(0x1000D380, b'\xff' * 0x40)
            write_word(cpu, IR_SLOT, irq)
            write_word(cpu, IR_STATUS, status)
            write_word(cpu, IR_FRAME, frame)
            write_word(cpu, key_slot, configured)
            cpu.reg_write(UC_ARM_REG_SP, 0x1000F000)
            cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
            cpu.reg_write(UC_ARM_REG_R0, mode)

            def hook(emu, pc, _size, _data):
                if pc in (0x1000A59C, 0x1000A5B4, 0x1000A6D8):
                    emu.reg_write(UC_ARM_REG_PC, emu.reg_read(UC_ARM_REG_LR))
                if pc in (RETURN, wait):
                    emu.emu_stop()

            cpu.hook_add(UC_HOOK_CODE, hook)
            cpu.emu_start(entry | 1, 0, count=10000)
            assert cpu.reg_read(UC_ARM_REG_PC) == (wait if reason is None else RETURN), (label, mode, name)
            if irq == 42:
                assert bytes(cpu.mem_read(IR_SLOT, 4)) == b'\xff' * 4
            if reason is not None:
                assert cpu.reg_read(UC_ARM_REG_R0) == reason, (label, mode, name)
            print(label, mode, name, 'wait' if reason is None else f'reason {reason}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('factory', type=Path)
    cli.add_argument('borrowed', type=Path)
    args = cli.parse_args()
    check('factory', args.factory, 'baec5aaab0d127b2c9aef93898dfcdaf97acd6c566e57bfcd8ce46f75e5e5fe2',
          0x1000B654, 0x1000B756, 0x1000BDF4)
    check('borrowed', args.borrowed, '88be586b27da016b6cb460c03d6c27e6e410bf28c34ecb2297190ef933e0c549',
          0x1000B6C0, 0x1000B82A, 0x1000BEEC)
