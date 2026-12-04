#!/usr/bin/env python3
"""Execute the emitted poweroff variant plus real vendor mode-0 detector.
Args: exact decrypted borrowed components. MMIO and arrival are modeled.
"""
from pathlib import Path
import hashlib,runpy,struct,sys,tempfile
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
G=runpy.run_path(str(Path(__file__).with_name('check-wol-firmware.py')))
wol=G['wol'];machine=G['machine'];preserved=G['preserved'];u32=G['u32'];stub=G['stub'];RET=G['RET']
def run(u,pc):
 u.reg_write(UC_ARM_REG_LR,RET|1);G['run'](u,pc)
with tempfile.TemporaryDirectory(prefix='e900-poweroff-fw-') as tmp:
 r=Path(tmp);original,wired,_=wol.prepare(Path(sys.argv[1]),r/'wired')
 assert hashlib.sha256(wired['bl30']).hexdigest()=='0cefd411f09661e102b33710805021497f2f33b232de1df2ff8b29492fb3323a'
 assert hashlib.sha256(wired['bl301']).hexdigest()=='7166390b62359ee76aa8e970bbbeb00acb44672de58b84a51874f399ad09a9b1'
 _,candidate,report=wol.prepare(Path(sys.argv[1]),r/'poweroff',poweroff_wol=True)
 assert report['poweroff_wol_experimental'] and not report['hardware_poweroff_wol_validated']
 assert candidate['bl30']==wired['bl30'] and len(candidate['bl301'])==0x2400
 changed=[i for i,(x,y) in enumerate(zip(wired['bl301'],candidate['bl301'])) if x!=y]
 assert changed and all(0x1000c700-wol.BASE['bl301']<=i<0x1000c740-wol.BASE['bl301'] for i in changed)
 try:
  wol.prepare(Path(sys.argv[1]),r/'invalid',wowlan=True,poweroff_wol=True)
  raise AssertionError('Unvalidated combination accepted')
 except ValueError:
  assert not (r/'invalid').exists()
 # Entire vendor response differs only in Ethernet bit9, for mode0 and suspend.
 for mode in [0,1,2,0xffffffff]:
  buffers=[]
  for image,entry in [(original,0x1000a770),(candidate,0x1000c700)]:
   u,c,w=machine(image);u.mem_write(0x1000e000,b'\xa5'*256)
   u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,mode);run(u,entry);preserved(u)
   buffers.append(bytes(u.mem_read(0x1000e000,256)))
  expected=bytearray(buffers[0]);struct.pack_into('<I',expected,4,struct.unpack_from('<I',expected,4)[0]|0x200)
  assert buffers[1]==expected
 # Real mode0 and mode1 detector, including prologue and vendor return.
 # Set IRQ23 only after three loop visits: no unsolicited early return.
 for mode in [0,1]:
  for event in [False,True]:
   u,c,w=machine(candidate)
   u.mem_map(0xc8100000,0x1000);u.mem_map(0xc8834000,0x1000)
   u.mem_write(0x1000d380,b'\xff'*0x40)
   for pc in [0x1000a59c,0x1000a5b4,0x1000a6d8]:stub(u,pc,c)
   visits=[]
   def loop(u,pc,size,user):
    if pc==0x1000b82a:
     if event:u.reg_write(UC_ARM_REG_PC,0x1000b82d) # modeled unrelated wake from WFI
     else:u.emu_stop() # real detector reached wait without returning
    if pc==0x1000b726:
     visits.append(pc)
     if event and len(visits)==3:u.mem_write(0x1000d3a8,struct.pack('<I',23))

   u.hook_add(UC_HOOK_CODE,loop);u.reg_write(UC_ARM_REG_R0,mode)
   u.emu_start(0x1000b6c1,0,count=10000)
   if event:
    assert len(visits)==3 and u.reg_read(UC_ARM_REG_PC)==RET
    assert u.reg_read(UC_ARM_REG_R0)==10 and u32(u,0x1000d3a8)==0xffffffff
    preserved(u)
   else:
    assert len(visits)==1 and u.reg_read(UC_ARM_REG_PC)==0x1000b82a
 # Run actual source callback and actual original GPIO configuration/cleanup
 # through our wrappers, alternating poweroff/suspend on the same machine.
 u,c,w=machine(candidate);u.mem_map(0xc1109000,0x1000);u.mem_map(0xc8100000,0x1000)
 for mode in [0,1,0,1]:
  u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,mode);run(u,0x1000c700)
  assert u32(u,0x1000e004)==(0x2d4 if mode==0 else 0x3d4)
  u.mem_write(0x1000d3a8,struct.pack('<I',23))
  u.reg_write(UC_ARM_REG_R0,0x1000e000);run(u,0x1000c640);preserved(u)
  assert u32(u,0x1000d3a8)==0xffffffff and u32(u,0x1000009c)==0x1000c601
  assert u32(u,0x10007050)&0x200
  run(u,0x1000c6a0);preserved(u)
  assert u32(u,0x1000009c)==0x1000016f and u32(u,0x1000d3a8)==0xffffffff
  assert u32(u,0xe000e180)==1<<23 and u32(u,0xe000e280)==1<<23
print('PASS: unchanged wired hashes; exact poweroff-only source variant; real mode0/1 detector waits then returns ETH10; repeated arm/cleanup')
print('PENDING: physical shutdown rail/clock retention, BL31 restart rather than resume, authentication, silent-off and Magic wake')
