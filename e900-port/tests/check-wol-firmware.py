#!/usr/bin/env python3
"""Execute the emitted Thumb instructions, not a Python restatement of them.

Usage: python check-wol-firmware.py /path/to/pinned/decrypted/borrowed/components
Emulated NVIC writes and mocked vendor scheduler callbacks do not validate IRQ
routing, SRAM execution, encrypted authentication or actual power/wake behavior.
"""
import importlib.util
from pathlib import Path
import struct
import sys
import tempfile

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

spec = importlib.util.spec_from_file_location('wol', Path(__file__).resolve().parents[1]/'scripts/prepare-wol-firmware.py')
wol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wol)
RET = 0x1000ff00
REGS = [UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
        UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11]


def machine(images):
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0x10000000, 0x10000)
    uc.mem_map(0xe000e000, 0x1000)
    for name, data in images.items():
        uc.mem_write(wol.BASE[name], bytes(data))
    uc.reg_write(UC_ARM_REG_SP, 0x1000f000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    for index, reg in enumerate(REGS):
        uc.reg_write(reg, 0xabc00000+index)
    calls, writes = [], []
    def write(uc, access, address, size, value, user):
        writes.append((address, size, value))
    uc.hook_add(UC_HOOK_MEM_WRITE, write)
    def stop(uc, address, size, user):
        if address == RET:
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, stop)
    return uc, calls, writes


def run(uc, address):
    uc.emu_start(address | 1, 0, count=10000)
    assert uc.reg_read(UC_ARM_REG_PC) == RET, 'Did not return to expected caller'


def u32(uc, address):
    return struct.unpack('<I', uc.mem_read(address, 4))[0]


def preserved(uc):
    assert [uc.reg_read(r) for r in REGS] == [0xabc00000+i for i in range(8)]
    assert uc.reg_read(UC_ARM_REG_SP) == 0x1000f000


def stub(uc, address, calls, effect=None):
    def call(uc, pc, size, user):
        if pc != address:
            return
        calls.append(pc)
        if effect:
            effect(uc)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, call)


with tempfile.TemporaryDirectory(prefix='e900-wol-fw-') as tmp:
    root = Path(tmp)
    original, patched, report = wol.prepare(Path(sys.argv[1]), root/'candidate')
    # Only the recorded bounded hunks may differ; power/DVFS/other IRQs remain
    # the exact input bytes. Wrong input must fail before output creation.
    for n in original:
        allowed = set()
        for p in report['patches']:
            if p['component'] == n:
                off = int(p['address'], 16)-wol.BASE[n]
                allowed.update(range(off, off+len(bytes.fromhex(p['after']))))
        assert len(patched[n]) == len(original[n]) + (512 if n == 'bl301' else 0)
        if n == 'bl301':
            assert all(i in allowed or b == 0 for i, b in enumerate(patched[n]) if i >= len(original[n]))
        assert all(i in allowed for i, (a, b) in enumerate(zip(original[n], patched[n])) if a != b)
    bad = root/'bad'; bad.mkdir()
    for n, data in original.items():
        (bad/(n+'.bin')).write_bytes(data if n == 'bl30' else data[:-1]+b'\1')
    try:
        wol.prepare(bad, root/'must-not-exist')
        raise AssertionError('Wrong firmware accepted')
    except ValueError as error:
        assert 'Unsupported firmware' in str(error)
        assert not (root/'must-not-exist').exists()

    assert patched['bl30'][0x9c:0xa0] == original['bl30'][0x9c:0xa0]
    assert patched['bl30'][0x730c:] == original['bl30'][0x730c:]
    # Run the original board registration code: the literal must really become
    # the registered source callback, with no other control-table changes.
    registrations = []
    for images in (original, patched):
        uc, calls, writes = machine(images)
        run(uc, 0x1000aa00)
        registrations.append(bytes(uc.mem_read(0x1000bdb8, 0x140)))
    expected = registrations[0].replace(struct.pack('<I', 0x1000a771),
                                        struct.pack('<I', 0x1000c701))
    assert expected != registrations[0] and registrations[1] == expected

    # Run the REAL original source callback and patched callback with the same
    # entire response buffer. Only bit9 may differ and only for suspend != 0.
    for mode in [0, 1, 2, 0xffffffff]:
        buffers = []
        for images, entry in [(original, 0x1000a770), (patched, 0x1000c700)]:
            uc, calls, writes = machine(images)
            uc.mem_write(0x1000e000, b'\xa5'*256)
            uc.reg_write(UC_ARM_REG_R0, 0x1000e000)
            uc.reg_write(UC_ARM_REG_R1, mode)
            run(uc, entry); preserved(uc)
            buffers.append(bytes(uc.mem_read(0x1000e000, 256)))
        expected = bytearray(buffers[0])
        if mode:
            struct.pack_into('<I', expected, 4, struct.unpack_from('<I', expected, 4)[0] | 0x200)
        assert buffers[1] == expected, 'Vendor response/GPIO records changed'

    for mask in [0, 0xd4, 0x1d4, 0x3d4]:
        uc, calls, writes = machine(patched)
        response = 0x1000e000
        uc.mem_write(response+4, struct.pack('<I', mask))
        uc.mem_write(0x1000d3a8, struct.pack('<I', 23))
        uc.reg_write(UC_ARM_REG_R0, response)
        stub(uc, 0x10003ca4, calls)
        run(uc, 0x1000c640); preserved(uc)
        assert calls == [0x10003ca4]
        if mask & 0x200:
            assert u32(uc, 0x1000d3a8) == 0xffffffff
            addresses = [a for a, _, _ in writes]
            assert addresses.index(0x1000d3a8) < addresses.index(0xe000e280) < addresses.index(0x1000009c) < addresses.index(0xe000e100)
            assert u32(uc, 0xe000e100) == 1 << 23
            assert u32(uc, 0x1000009c) == 0x1000c601
        else:
            assert not any(a >= 0xe000e000 or a == 0x1000d3a8 for a, _, _ in writes)
            assert u32(uc, 0x1000009c) == 0x1000016f

        uc, calls, writes = machine(patched)
        uc.mem_write(0x10007050, struct.pack('<I', mask))
        stub(uc, 0x10003800, calls)
        run(uc, 0x1000c6a0); preserved(uc)
        assert calls == [0x10003800]
        if mask & 0x200:
            assert u32(uc, 0xe000e180) == 1 << 23
            assert u32(uc, 0xe000e280) == 1 << 23
            assert u32(uc, 0x1000009c) == 0x1000016f
            assert u32(uc, 0x1000d3a8) == 0xffffffff
        else:
            assert not any(a >= 0xe000e000 or a == 0x1000d3a8 for a, _, _ in writes)

    # Execute the IRQ body with the vendor entry/exit scheduling ABI mocked.
    # The real NVIC-disable and shared-slot store instructions are exercised.
    uc, calls, writes = machine(patched)
    stub(uc, 0x10000810, calls)
    exit_args = []
    def exit(uc, address, size, user):
        if address == 0x10000b0c:
            exit_args.append(uc.reg_read(UC_ARM_REG_R0))
            uc.reg_write(UC_ARM_REG_PC, RET | 1)
    uc.hook_add(UC_HOOK_CODE, exit)
    run(uc, 0x1000c600); preserved(uc)
    assert calls == [0x10000810] and exit_args == [RET | 1]
    assert u32(uc, 0x1000d3a8) == 23
    addresses = [a for a, _, _ in writes]
    assert addresses.index(0xe000e180) < addresses.index(0x1000d3a8)

    for value in [0xffffffff, 0, 22, 23, 24]:
        uc, calls, writes = machine(patched)
        uc.mem_write(0x1000d3a8, struct.pack('<I', value))
        uc.mem_write(0x1000d398, struct.pack('<I', 45))
        def boundary(uc, pc, size, user):
            if pc in (0x1000b72a, 0x1000b830):
                calls.append(pc)
                uc.emu_stop()
        boundary_hook = uc.hook_add(UC_HOOK_CODE, boundary)
        uc.emu_start(0x1000c741, 0, count=10000)
        if value == 23:
            assert calls == [0x1000b830]
            assert uc.reg_read(UC_ARM_REG_R6) == 10
            assert u32(uc, 0x1000d3a8) == 0xffffffff
            # Complete the real vendor epilogue using the real six-word frame
            # of detect_key (r4,r5,r6,r7,r8,lr); verify reason and ABI return.
            uc.hook_del(boundary_hook)
            frame = [0xabc00000+i for i in range(5)] + [RET | 1]
            uc.reg_write(UC_ARM_REG_SP, 0x1000f000-24)
            uc.mem_write(0x1000f000-24, struct.pack('<6I', *frame))
            run(uc, 0x1000b830)
            assert uc.reg_read(UC_ARM_REG_R0) == 10
            preserved(uc)
        else:
            assert calls == [0x1000b72a]
            assert uc.reg_read(UC_ARM_REG_R3) == 0x1000d398
            assert uc.reg_read(UC_ARM_REG_R2) == 45
            assert u32(uc, 0x1000d3a8) == value
            preserved(uc)

print('PASS: emitted Thumb source response, IRQ publish/masking, arm/disarm, vendor poll fallback and exact-input rejection')
print('PENDING: actual GXLX2 M3 routing, execution/authentication and hardware sleep/resume; NOT FOR FLASH')
