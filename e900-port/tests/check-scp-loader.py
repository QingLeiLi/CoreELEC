#!/usr/bin/env python3
"""Execute pinned vendor BL31 loader; model mailbox/cache peripherals only.

Usage: python check-scp-loader.py /path/to/bl31.reference.bin [report.json]
Proves sender byte coverage, not the remote ROM's copying or SRAM lifetime.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import *

data = Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(data).hexdigest() == '75880bbed592248a891bbb0f86e7d4a73794cc4d20147920a869221593401b58'
assert struct.unpack_from('<I', data)[0] == 0x12348765
assert struct.unpack_from('<Q', data, 0x20)[0] == 0x10100000
# The first 512 bytes are the vendor image header. File offset 0x200 is the
# actual entry address10100000; forgetting this shifts all analysis by512.
ENTRY = 0x10101244
RET = 0x1011f000
SOURCE = 0x01380000
MAILBOX = 0xd9013a00


def attempt(mode, size):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0x10100000, 0x20000)
    uc.mem_write(0x10100000, data[0x200:])
    uc.mem_map(0x10300000, 0x10000)
    uc.mem_map(SOURCE, 0x10000)
    uc.mem_map(0xd9013000, 0x1000)
    payload = bytearray((i*17+53) & 255 for i in range(size))
    # A marker in the middle must not truncate the sender's transfer.
    if size >= 12:
        payload[size//2:size//2+4] = bytes.fromhex('454e44ea')
    uc.mem_write(SOURCE, bytes(payload))
    uc.reg_write(UC_ARM64_REG_SP, 0x10308000)
    uc.reg_write(UC_ARM64_REG_LR, RET)
    uc.reg_write(UC_ARM64_REG_X0, SOURCE)
    uc.reg_write(UC_ARM64_REG_W1, size)
    uc.reg_write(UC_ARM64_REG_W2, mode)
    commands, chunks, lengths, dma_pointers = [], [], [], []

    def hook(uc, pc, insn_size, user):
        if pc == RET:
            uc.emu_stop()
            return
        if pc == 0x10102590:  # hash routine, original input pointer+length
            pointer = uc.reg_read(UC_ARM64_REG_X0)
            length = uc.reg_read(UC_ARM64_REG_W1)
            out = uc.reg_read(UC_ARM64_REG_X2)
            assert pointer == SOURCE and length == size
            uc.mem_write(out, hashlib.sha256(payload).digest())
        elif pc == 0x10100500:  # synchronization with remote MCU
            pass
        elif pc == 0x1010054c:  # wait remote response
            pass
        elif pc == 0x10100560:  # remote boot/status acknowledgement
            pass
        elif pc == 0x10113628:  # cache clean, modeled coherent memory
            pass
        elif pc == 0x10100e4c:  # length command + parameter
            lengths.append((uc.reg_read(UC_ARM64_REG_W0), uc.reg_read(UC_ARM64_REG_W1)))
        elif pc == 0x1010052c:  # send mailbox command
            command = uc.reg_read(UC_ARM64_REG_W0)
            commands.append(command)
            if command == 0xd4:
                remaining = size - len(chunks)*512
                chunks.append(bytes(uc.mem_read(MAILBOX, min(512, remaining))))
            elif command == 0x8000d3:
                dma_pointers.append(struct.unpack('<Q', uc.mem_read(MAILBOX, 8))[0])
        else:
            # In particular, execute the REAL memcpy101116c4 instructions.
            return
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(ENTRY, 0, count=1000000)
    assert uc.reg_read(UC_ARM64_REG_PC) == RET
    result = uc.reg_read(UC_ARM64_REG_W0)
    allowed = size != 0 and size <= (0xe000 if mode == 0 else 0x3000)
    if not allowed:
        assert result == (0xffffffff if size == 0 else 0xfffffffe)
        assert not commands and not chunks and not lengths
    else:
        assert result == 0 and lengths == [(0xd2, size)]
        assert commands[-3:] == [0xd0, 0xd1, 0xd5]
        if mode:
            assert b''.join(chunks) == payload
            assert len(chunks) == (size+511)//512
            assert not dma_pointers
        else:
            assert dma_pointers == [SOURCE] and not chunks
    return dict(mode=mode, input_bytes=size, accepted=allowed, result=result,
                chunks=len(chunks), length_commands=lengths,
                direct_pointer=dma_pointers,
                bytes_transmitted_exact=(b''.join(chunks) == payload if mode and allowed else None))


cases = [attempt(mode, size) for mode, sizes in [
    (0, [0, 1, 0x7310, 0x7400, 0x7600, 0xe000, 0xe001]),
    (1, [0, 1, 511, 512, 513, 0x2148, 0x2200, 0x2400, 0x2600, 0x3000, 0x3001])]
         for size in sizes]
report = dict(bl31_plain_sha256=hashlib.sha256(data).hexdigest(),
              entry=hex(ENTRY), header_bytes=512,
              scope='Real sender instructions and memcpy; mocked remote commands/cache/hash. NOT proof of remote SRAM copy.',
              cases=cases)
if len(sys.argv) > 2:
    Path(sys.argv[2]).write_text(json.dumps(report, indent=2)+'\n')
print('PASS: vendor BL31 real memcpy/length boundaries; BL301 full sender coverage beyond embedded END; BL30 pointer+length export')
print('PENDING: remote ROM receiver, actual descriptor lengths, SRAM retention and IRQ routing')
