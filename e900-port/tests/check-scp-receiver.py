#!/usr/bin/env python3
"""Execute vendor BL30 receiver and task-stack initialization, without a device.

Args: pinned bl30.bin, BL301 candidate.bin, optional JSON report path.
Transport queues/hash calculation are modeled; real memcpy/memcmp execute.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

data = Path(sys.argv[1]).read_bytes()
candidate = Path(sys.argv[2]).read_bytes()
assert hashlib.sha256(data).hexdigest() == '85c5663a6cdf8056901d3bf86e99c3893b515b75ab5eb707ea6420879d61c498'
assert len(candidate) % 512 == 0 and len(candidate) <= 0x3000
RET = 0x1000ff00
SHARE = 0xd9013a00
BASE = 0x1000a400


def new():
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    uc.mem_map(0x10000000, 0x10000)
    uc.mem_map(0xd9013000, 0x1000)
    uc.mem_map(0xe000e000, 0x1000)
    uc.mem_write(0x10000000, data)
    uc.reg_write(UC_ARM_REG_SP, 0x1000f000)
    uc.reg_write(UC_ARM_REG_LR, RET | 1)
    def stop(uc, pc, size, user):
        if pc == RET:
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, stop)
    return uc


def receive(payload, corrupt=False):
    uc = new()
    uc.mem_write(BASE, b'\xa5'*0x3000)
    queue = [(0xd2, struct.pack('<I', len(payload)))]
    queue += [(0xd4, payload[i:i+512]) for i in range(0, len(payload), 512)]
    digest = hashlib.sha256(payload).digest()
    if corrupt:
        digest = bytes([digest[0] ^ 1])+digest[1:]
    queue += [(0xd0, digest), (0xd1, b''), (0xd5, b'')]
    acks = []
    exhausted = []
    def transport(uc, pc, size, user):
        if pc == 0x10002cf0:  # fetch next command to caller's stack slot
            if not queue:
                exhausted.append(True)
                uc.emu_stop()
                return
            command, message = queue.pop(0)
            uc.mem_write(SHARE, message)
            uc.mem_write(uc.reg_read(UC_ARM_REG_R0), struct.pack('<I', command))
        elif pc == 0x10002cd8:
            acks.append(uc.reg_read(UC_ARM_REG_R0) & 0xff)
        elif pc == 0x10002d04:
            pass
        elif pc == 0x1000228c:  # compute digest over actual received SRAM bytes
            address = uc.reg_read(UC_ARM_REG_R0)
            length = uc.reg_read(UC_ARM_REG_R1)
            assert address == BASE and length == len(payload)
            uc.mem_write(uc.reg_read(UC_ARM_REG_R2), hashlib.sha256(uc.mem_read(address, length)).digest())
        else:
            return
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, transport)
    uc.reg_write(UC_ARM_REG_R0, BASE)
    uc.reg_write(UC_ARM_REG_R1, 3)
    uc.emu_start(0x10002d11, 0, count=2000000)
    assert bytes(uc.mem_read(BASE, len(payload))) == payload
    # The receiver copies the rounded block payload; no bytes beyond it change.
    assert bytes(uc.mem_read(BASE+len(payload), 16)) == b'\xa5'*16
    if corrupt:
        assert exhausted and uc.reg_read(UC_ARM_REG_PC) != RET
        # The loop can acknowledge an unsupported/failed command on retry;
        # only returning from the transfer after a valid digest means accepted.
    else:
        assert not queue and not exhausted and uc.reg_read(UC_ARM_REG_PC) == RET
        assert acks[-3:] == [0xd0, 0xd1, 0xd5]
        assert uc.reg_read(UC_ARM_REG_SP) == 0x1000f000
    return dict(bytes=len(payload), digest_corrupt=corrupt,
                received_exact=True, accepted=not corrupt, acks=acks)


results = [receive(candidate), receive(candidate, True), receive(candidate+bytes(512))]
# Exercise another payload with an early END marker and distinctive later bytes.
pattern = bytearray((i*13+17) & 255 for i in range(0x2400))
pattern[0x100:0x104] = bytes.fromhex('454e44ea')
results.append(receive(bytes(pattern)))

uc = new()
# Model the exact reset zero-clear bounds already checked against the pinned
# reset literals. Execute the REAL nine-task setup and all its stack fills.
uc.mem_write(0x10005cf0, bytes(0x72d8-0x5cf0))
uc.mem_write(BASE, candidate)
extension_size = len(candidate)-0x2200
before = bytes(uc.mem_read(BASE+0x2200, extension_size))
writes = []
def write(uc, access, address, size, value, user):
    if 0x1000a400 <= address < 0x1000d400:
        writes.append((address, size))
uc.hook_add(UC_HOOK_MEM_WRITE, write)
uc.emu_start(0x100006cd, 0, count=2000000)
assert uc.reg_read(UC_ARM_REG_PC) == RET, 'Task setup did not return'
assert bytes(uc.mem_read(BASE+0x2200, extension_size)) == before
assert not any(address < BASE+len(candidate) and address+size > 0x1000c600 for address, size in writes)
report = dict(receiver_cases=results, task_setup_returned=True,
              extension_unchanged=True, extension_end=hex(BASE+len(candidate)),
              task_setup_writes=[dict(address=hex(a), bytes=s) for a, s in writes],
              scope='Real M3 receiver memcpy/memcmp and task-stack fills; modeled command transport/hash/reset-clear. No hardware IRQ/authentication proof.')
if len(sys.argv) > 3:
    Path(sys.argv[3]).write_text(json.dumps(report, indent=2)+'\n')
print('PASS: vendor BL301 receiver copies full candidate beyond END, rejects bad digest; real task-stack setup preserves the whole candidate extension')
