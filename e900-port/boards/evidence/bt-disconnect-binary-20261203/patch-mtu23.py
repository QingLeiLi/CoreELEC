"""Version-locked, temporary ELF module patch; original file remains unchanged."""
import struct,hashlib,json
from pathlib import Path
from keystone import Ks,KS_ARCH_ARM64,KS_MODE_LITTLE_ENDIAN
from capstone import Cs,CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0,UC_ARM64_REG_X26,UC_ARM64_REG_X27
r=Path(__file__).resolve().parent;b=bytearray((r/'original.ko').read_bytes())
assert hashlib.sha256(b).hexdigest()=='618ee28b64617d3434d6ca3b6edfd95acb72bef292c8ba61eff78377dd4eb560'
shoff=struct.unpack_from('<Q',b,40)[0];ents,n,si=struct.unpack_from('<HHH',b,58)
sects=[list(struct.unpack_from('<IIQQQQIIQQ',b,shoff+i*ents)) for i in range(n)]
shstr=b[sects[si][4]:sects[si][4]+sects[si][5]]
def z(i):return shstr[i:shstr.index(0,i)].decode()
idx=next(i for i,s in enumerate(sects) if z(s[0])=='.text');t=sects[idx];start,size=t[4:6]
assert size==0x2ce8
ks=Ks(KS_ARCH_ARM64,KS_MODE_LITTLE_ENDIAN)
def asm(code,addr):return bytes(ks.asm(code,addr)[0])
assert b[start+0x1e1c:start+0x1e20]==asm('mov w0, #0x64',0x1e1c)
assert b[start+0x1d98:start+0x1d9c]==asm('ldr x0, 0x2100',0x1d98)
# Validate literal relocations, not just instructions referencing them.
symsec=next(s for s in sects if s[1]==2);st=sects[symsec[6]];strings=b[st[4]:st[4]+st[5]]
syms=[]
for off in range(symsec[4],symsec[4]+symsec[5],symsec[9]):
 sn,info,other,sec,val,sz=struct.unpack_from('<IBBHQQ',b,off)
 syms.append((bytes(strings[sn:strings.index(0,sn)]).decode(),sec,val,sz))
rela=next(s for s in sects if s[1]==4 and s[7]==idx)
relocs={}
for off in range(rela[4],rela[4]+rela[5],rela[9]):
 pos,info,add=struct.unpack_from('<QQq',b,off);relocs[pos]=(info&0xffffffff,syms[info>>32],add)
# .bss base literal +0x280; dis_flag .bss+0x2b0.
assert relocs[0x20b0][0]==257 and relocs[0x20b0][2]==0x280
assert relocs[0x2100][0]==257
assert next(s for s in syms if s[0]=='dis_flag')[2:]==(0x2b0,1)
first=asm('cmp w27, #0; mov w0, #0x64; csel w0, w0, wzr, eq; b 0x1e20',size)
second=asm('ldr x0, 0x20b0; strb wzr, [x0, #0x30]; ldr x0, 0x2100; b 0x1d9c',size+len(first))
assert len(first)==len(second)==16
def mtu_stub(addr,tx):
 flags=0x10 if tx else 0x2010
 opcode=2 if tx else 3
 previous=517 if tx else 28
 pointer='add x2, x22, #4' if tx else 'mov x2, x21'
 restore='ldr x19, 0x14b8; b 0x117c' if tx else 'mov w1, w20; b 0x1cb0'
 length=16 if tx else 12
 padding='ldr w0, [x2, #12]; cbnz w0, done' if tx else ''
 code=f"""
 {pointer}
 cmp w20, #{length}
 b.ne done
 ldrb w0, [x2]
 cmp w0, #2
 b.ne done
 ldurh w0, [x2, #1]
 mov w1, #{flags}
 cmp w0, w1
 b.ne done
 ldurh w0, [x2, #3]
 cmp w0, #7
 b.ne done
 ldurh w0, [x2, #5]
 cmp w0, #3
 b.ne done
 ldurh w0, [x2, #7]
 cmp w0, #4
 b.ne done
 ldrb w0, [x2, #9]
 cmp w0, #{opcode}
 b.ne done
 ldrh w0, [x2, #10]
 cmp w0, #{previous}
 b.ne done
 {padding}
 mov w0, #23
 strh w0, [x2, #10]
 done:
 {restore}
 """
 return asm(code,addr)
tx_at=size+32;tx=mtu_stub(tx_at,True);rx_at=tx_at+len(tx);rx=mtu_stub(rx_at,False)
stub=first+second+tx+rx
growth=(len(stub)+63)//64*64
stub+=asm('; '.join(['nop']*((growth-len(stub))//4)),size+len(stub)) if growth>len(stub) else b''
assert len(stub)==growth
assert b[start+0x1178:start+0x117c]==asm('ldr x19, 0x14b8',0x1178)
assert b[start+0x1cac:start+0x1cb0]==asm('mov w1, w20',0x1cac)
assert relocs[0x14b8][0]==257
assert not any(p in (0x1178,0x1cac) for p in relocs)
b[start+0x1178:start+0x117c]=asm('b 0x%x'%tx_at,0x1178)
b[start+0x1cac:start+0x1cb0]=asm('b 0x%x'%rx_at,0x1cac)
# No existing relocation can overwrite either branch or the new tail.
assert not any(p in (0x1e1c,0x1d98) or size<=p<size+growth for p in relocs)
b[start+0x1e1c:start+0x1e20]=asm('b 0x%x'%size,0x1e1c)
b[start+0x1d98:start+0x1d9c]=asm('b 0x%x'%(size+16),0x1d98)
cut=start+size;b[cut:cut]=stub
for i,s in enumerate(sects):
 if i==idx:s[5]+=growth
 elif s[4]>=cut:s[4]+=growth
 struct.pack_into('<IIQQQQIIQQ',b,shoff+growth+i*ents,*s)
struct.pack_into('<Q',b,40,shoff+growth)
(r/'mtu23.ko').write_bytes(b)
# Execute actual branch+stub+store paths on ARM64, including status values.
code=bytes(b[start:start+size+growth]);tests=0
for status in [0,1,2,0x12,0x3e,255]:
 for previous in [0,100]:
  u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(0,0x10000);u.mem_write(0,code)
  u.reg_write(UC_ARM64_REG_X26,0x8000);u.reg_write(UC_ARM64_REG_X27,status)
  u.mem_write(0x8030,bytes([previous]));u.emu_start(0x1e1c,0x1e24,count=8)
  assert bytes(u.mem_read(0x8030,1))==bytes([100 if not status else 0]);tests+=1
for previous in [0,100]:
 u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(0,0x10000);u.mem_write(0,code)
 u.mem_write(0x20b0,struct.pack('<Q',0x8000));u.mem_write(0x2100,struct.pack('<Q',0x9000))
 u.mem_write(0x8030,bytes([previous]));u.emu_start(0x1d98,0x1d9c,count=8)
 assert bytes(u.mem_read(0x8030,1))==b'\0' and u.reg_read(UC_ARM64_REG_X0)==0x9000;tests+=1
from unicorn.arm64_const import UC_ARM64_REG_X1,UC_ARM64_REG_X19,UC_ARM64_REG_X20,UC_ARM64_REG_X21,UC_ARM64_REG_X22
mtu_cases=0
for tx_direction in [True,False]:
 packet=bytearray(bytes([2])+struct.pack('<HHHHBH',0x10 if tx_direction else 0x2010,7,3,4,2 if tx_direction else 3,517 if tx_direction else 28))
 if tx_direction:packet+=bytes(4)
 exact_length=len(packet)
 variants=[(packet,exact_length,True)]
 for off in range(exact_length):
  altered=bytearray(packet);altered[off]^=0x40;variants.append((altered,exact_length,False))
 for nbytes in [0,1,2,5,11,12,13,15,16,17,20]:
  if nbytes!=exact_length:variants.append((packet,nbytes,False))
 for data,nbytes,change in variants:
  u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(0,0x10000);u.mem_write(0,code)
  u.mem_write(0x14b8,struct.pack('<Q',0x8800));u.reg_write(UC_ARM64_REG_X20,nbytes)
  ptr=0x8000 if nbytes==exact_length else 0x20000
  if nbytes==exact_length:u.mem_write(ptr,bytes(data))
  u.reg_write(UC_ARM64_REG_X21,ptr);u.reg_write(UC_ARM64_REG_X22,ptr-4)
  u.emu_start(0x1178 if tx_direction else 0x1cac,0x117c if tx_direction else 0x1cb0,count=50)
  if nbytes==exact_length:
   expected=bytearray(data)
   if change:expected[10:12]=struct.pack('<H',23)
   assert bytes(u.mem_read(ptr,exact_length))==bytes(expected)
  if tx_direction:assert u.reg_read(UC_ARM64_REG_X19)==0x8800
  else:assert u.reg_read(UC_ARM64_REG_X1)==nbytes
  mtu_cases+=1
report=dict(mtu_unicorn_cases=mtu_cases,original_sha256=hashlib.sha256((r/'original.ko').read_bytes()).hexdigest(),patched_sha256=hashlib.sha256(b).hexdigest(),text_tail=hex(size),text_growth=growth,unicorn_cases=tests,sites=['.text+0x1e1c failed-disconnect token','.text+0x1d98 successful-LE token reset','.text+0x1178 MTU request after owned-buffer copy (16-byte SITM frame)','.text+0x1cac MTU response before upper_cb (12-byte H4 packet)'],scope='temporary GXLX2 handle16: SITM-padded16-byte TX and12-byte RX; MTU517/28 to23; no socket changes')
(r/'manifest-mtu23.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
for code,addr in [(first,size),(second,size+16)]:
 for i in Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN).disasm(code,addr):print(hex(i.address),i.mnemonic,i.op_str)
