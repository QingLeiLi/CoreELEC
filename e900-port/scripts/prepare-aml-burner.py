#!/usr/bin/env python3
"""Derive local-only E900 burn DT and USB loader; never access a device.

The runtime USB loader imports the verified env partition at save_setting,
instead of restoring Android defaults. Persistent BL33 remains unchanged.
"""
import ctypes
import ctypes.util
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile

BASE_USB='b335e722bfb12adfcc775df2962a44b8cb66d9b1f75f49a701849e92b9027422'
BASE_BL33='70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66'
BASE=0x1000000
PATCHES=[(0x4e340,bytes.fromhex('f303002a'),struct.pack('<I',0x52800033)),
         (0x4e344,bytes.fromhex('80000034'),bytes.fromhex('1f2003d5')),
         (0x4e350,struct.pack('<I',0x94000000|(((0x3977c-0x4e350)//4)&0x3ffffff)),
          struct.pack('<I',0x94000000|(((0xd070-0x4e350)//4)&0x3ffffff)))]


def digest(data):return hashlib.sha256(data).hexdigest()


def patch_bl33(data):
    if digest(data)!=BASE_BL33:raise ValueError('Unsupported USB BL33')
    out=bytearray(data)
    for off,before,after in PATCHES:
        if out[off:off+4]!=before:raise ValueError('USB completion instruction mismatch')
        out[off:off+4]=after
    return bytes(out)


def target_dtb(data):
    if data[:2]==b'\x1f\x8b':data=gzip.decompress(data)
    if struct.unpack_from('<3I',data)!=(0x5f4c4d41,2,13):raise ValueError('Unknown base multi-DTB')
    found=[]
    for n in range(13):
        p=12+56*n
        names=[]
        for j in range(3):
            field=data[p+16*j:p+16*(j+1)]
            names.append(b''.join(field[k:k+4][::-1] for k in range(0,16,4)).decode().strip(' \0'))
        off,size=struct.unpack_from('<II',data,p+48)
        if '_'.join(names)=='gxlx2_p291_1g':found.append(data[off:off+size])
    if len(found)!=1:raise ValueError('Target DTB not unique')
    return found[0]


def prepare(components,gxlimg,dtc):
    components=Path(components);gxlimg=Path(gxlimg);dtc=Path(dtc)
    usb=(components/'UBOOT.USB').read_bytes()
    if digest(usb)!=BASE_USB:raise ValueError('Unknown USB loader input')
    spec=importlib.util.spec_from_file_location('burn_board',Path(__file__).with_name('validate-board.py'))
    board=importlib.util.module_from_spec(spec);spec.loader.exec_module(board)
    original=target_dtb((components/'meson1.dtb').read_bytes());nodes=board.read_fdt(original)
    parts=nodes['/partitions'];count=struct.unpack('>I',parts['parts'])[0]
    if count!=14 or '/partitions/env' in nodes:raise ValueError('Unexpected logical burn partitions')
    last=parts['part-13'];assert last==nodes['/partitions/data']['phandle']
    ph=max(struct.unpack('>I',props['phandle'])[0] for props in nodes.values() if 'phandle' in props)+1
    with tempfile.TemporaryDirectory(prefix='e900-burner-') as directory:
        tmp=Path(directory)
        src=tmp/'base.dtb';src.write_bytes(original);text=tmp/'burn.dts';out=tmp/'burn.dtb'
        subprocess.run([str(dtc),'-q','-I','dtb','-O','dts','-o',str(text),str(src)],check=True)
        with text.open('a') as f:
            f.write('\n/ { partitions { parts = <15>; part-13 = <'+str(ph)+'>; part-14 = <'+str(struct.unpack('>I',last)[0])+'>; env { pname = "env"; size = <0 0x800000>; mask = <0>; phandle = <'+str(ph)+'>; }; }; };\n')
        subprocess.run([str(dtc),'-q','-I','dts','-O','dtb','-o',str(out),str(text)],check=True)
        expected={p:dict(v) for p,v in nodes.items()}
        expected['/partitions'].update(parts=struct.pack('>I',15),**{'part-13':struct.pack('>I',ph),'part-14':last})
        expected['/partitions/env']={'pname':b'env\0','size':struct.pack('>Q',0x800000),'mask':bytes(4),'phandle':struct.pack('>I',ph)}
        if board.read_fdt(out.read_bytes())!=expected:raise ValueError('Unexpected DTB changes')
        new_dtb=out.read_bytes()
        # USB consists of five AMLC stages. The final BL33 stage begins at
        # 0x2c000; its decoded original equals the fixed persistent BL33.
        enc=tmp/'bl33.enc';enc.write_bytes(usb[0x2c000:]);lz=tmp/'bl33.lz4'
        subprocess.run([str(gxlimg),'-t','bl3x','-d',str(enc),str(lz)],check=True)
        data=lz.read_bytes();magic,res,hdr,size,n=struct.unpack_from('<IHHII',data)
        if (magic,res,hdr,size)!=(0x43345a4c,0,128,930168):raise ValueError('Unexpected USB LZ4C')
        lib=ctypes.CDLL(ctypes.util.find_library('lz4'))
        fn=lib.LZ4_decompress_safe;fn.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int];fn.restype=ctypes.c_int
        dest=ctypes.create_string_buffer(size);source=ctypes.create_string_buffer(data[hdr:hdr+n])
        if fn(source,dest,n,size)!=size:raise ValueError('USB BL33 decode failed')
        patched=patch_bl33(dest.raw)
        # Retain the stock LZ4C envelope format, timestamp and nonce. Match
        # gxlimg/bl3.c: HC level12, file digest only for 16-aligned input,
        # SHA256 of header[0:0x60] at 0x60. Do not switch USB BL33 to raw.
        if digest(data[:96]) != data[96:128].hex():
            raise ValueError('Invalid original LZ4C header digest')
        compress=lib.LZ4_compress_HC
        compress.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int]
        compress.restype=ctypes.c_int
        packed=ctypes.create_string_buffer(len(patched)+0x400)
        src=ctypes.create_string_buffer(patched)
        used=compress(src,packed,len(patched),len(packed),12)
        if used<=0:raise ValueError('LZ4C compression failed')
        header=bytearray(data[:128]);struct.pack_into('<I',header,12,used)
        header[16:48]=hashlib.sha256(patched).digest() if len(patched)%16==0 else bytes(32)
        header[96:128]=hashlib.sha256(header[:96]).digest()
        wrapped=bytes(header)+packed.raw[:used]
        plain=tmp/'new-bl33.lz4';plain.write_bytes(wrapped);encrypted=tmp/'new-bl33.enc'
        subprocess.run([str(gxlimg),'-t','bl3x','-c',str(plain),str(encrypted)],check=True)
        back=tmp/'readback';subprocess.run([str(gxlimg),'-t','bl3x','-d',str(encrypted),str(back)],check=True)
        check=back.read_bytes()
        if check[:len(wrapped)]!=wrapped or any(check[len(wrapped):]):raise ValueError('USB LZ4C roundtrip failed')
        decoded=ctypes.create_string_buffer(len(patched));encoded=ctypes.create_string_buffer(check[128:128+used])
        if fn(encoded,decoded,used,len(patched))!=len(patched) or decoded.raw!=patched:
            raise ValueError('USB BL33 decoded instructions changed')
        block=encrypted.read_bytes();start=0x2c000;end=start+len(block)
        if end>len(usb):raise ValueError('USB BL33 exceeds existing transfer area')
        new_usb=usb[:start]+block+usb[end:]
    report=dict(status='experimental-USB-burn-path-not-hardware-validated',
                usb_before=digest(usb),usb_after=digest(new_usb),
                decoded_bl33_before=BASE_BL33,decoded_bl33_after=digest(patched),
                usb_stage_offset=0x2c000,usb_stage_bytes=len(block),raw_bl33=False,lz4c_header_hash_valid=True,
                compression="LZ4C-HC12 (stock format)",compressed_bytes=used,
                decoded_instruction_changes=[dict(offset=hex(a),before=b.hex(),after=c.hex()) for a,b,c in PATCHES],
                unchanged_prefix_bytes=0x2c000,unchanged_tail_from=end,
                burn_dtb_before=digest(original),burn_dtb_after=digest(new_dtb),
                env_logical_bytes=0x800000,env_overrides_existing_inherent=True,
                persistent_bl33_changed=False,
                pending=['physical USB loader handshake/authentication','real partition/MPT geometry','full burn and completion ENV import'])
    (components/'UBOOT.USB').write_bytes(new_usb);(components/'meson1.dtb').write_bytes(new_dtb)
    return report
