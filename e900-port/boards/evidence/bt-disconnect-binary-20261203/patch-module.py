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
stub=first+second+asm('nop; nop; nop; nop; nop; nop; nop; nop',size+32)
assert len(stub)==64
# No existing relocation can overwrite either branch or the new tail.
assert not any(p in (0x1e1c,0x1d98) or size<=p<size+64 for p in relocs)
b[start+0x1e1c:start+0x1e20]=asm('b 0x%x'%size,0x1e1c)
b[start+0x1d98:start+0x1d9c]=asm('b 0x%x'%(size+16),0x1d98)
cut=start+size;b[cut:cut]=stub
for i,s in enumerate(sects):
 if i==idx:s[5]+=64
 elif s[4]>=cut:s[4]+=64
 struct.pack_into('<IIQQQQIIQQ',b,shoff+64+i*ents,*s)
struct.pack_into('<Q',b,40,shoff+64)
(r/'patched.ko').write_bytes(b)
# Execute actual branch+stub+store paths on ARM64, including status values.
code=bytes(b[start:start+size+64]);tests=0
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
report=dict(original_sha256=hashlib.sha256((r/'original.ko').read_bytes()).hexdigest(),patched_sha256=hashlib.sha256(b).hexdigest(),text_tail=hex(size),text_growth=64,unicorn_cases=tests,sites=['.text+0x1e1c failed-disconnect token','.text+0x1d98 successful-LE token reset'],scope='temporary current GXLX2 box only; no new printk diagnostics')
(r/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
for code,addr in [(first,size),(second,size+16)]:
 for i in Cs(CS_ARCH_ARM64,CS_MODE_LITTLE_ENDIAN).disasm(code,addr):print(hex(i.address),i.mnemonic,i.op_str)
