#!/usr/bin/env python3
"""Execute opt-in P291 wake response, real GPIO setup, IRQ and poll cleanup.
Usage: python check-wowlan-firmware.py /pinned/decrypted/components
Modeled NVIC/MMIO and scheduler do not validate physical M3 input or CP output.
"""
from pathlib import Path
import runpy,sys,tempfile,struct,hashlib
# Reuse the wired regression's exact machine/ABI helpers; it also runs baseline.
G=runpy.run_path(str(Path(__file__).with_name('check-wol-firmware.py')))
wol=G['wol'];machine=G['machine'];run=G['run'];u32=G['u32'];stub=G['stub'];preserved=G['preserved'];RET=G['RET']
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
def run(u,entry):
 u.reg_write(UC_ARM_REG_LR,RET|1)
 G["run"](u,entry)
with tempfile.TemporaryDirectory(prefix='e900-wowlan-fw-') as tmp:
 _,wired,_=wol.prepare(Path(sys.argv[1]),Path(tmp)/'wired')
 assert hashlib.sha256(wired['bl30']).hexdigest()=='0cefd411f09661e102b33710805021497f2f33b232de1df2ff8b29492fb3323a'
 assert hashlib.sha256(wired['bl301']).hexdigest()=='7166390b62359ee76aa8e970bbbeb00acb44672de58b84a51874f399ad09a9b1'
 original,patched,manifest=wol.prepare(Path(sys.argv[1]),Path(tmp)/'candidate',wowlan=True)
 assert len(patched['bl301'])==0x2600
 assert patched['bl30'][0x64:0x68]==original['bl30'][0x64:0x68]
 assert patched['bl30'][0x730c:]==original['bl30'][0x730c:]
 # Real callbacks retain the entire original record/poweroff contract.
 for mode in [0,1,2,0xffffffff]:
  results=[]
  for entry in [0x1000c700,0x1000c800]:
   u,c,w=machine(patched);u.mem_write(0x1000e000,b'\xa5'*256)
   u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,mode);run(u,entry);preserved(u)
   results.append(bytes(u.mem_read(0x1000e000,256)))
  expected=bytearray(results[0])
  if mode:
   sources=struct.unpack_from('<I',expected,4)[0];struct.pack_into('<II',expected,4,sources|0x20,3)
   struct.pack_into('<7i',expected,68,0x20,86,0,-1,-1,9,1)
  assert results[1]==expected
 # Real GPIO route setup plus existing ETH arm, not a restated GPIO algorithm.
 for mode in [0,1]:
  u,c,w=machine(patched);u.mem_map(0xc1109000,0x1000);u.mem_map(0xc8100000,0x1000)
  u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,mode);run(u,0x1000c800)
  u.reg_write(UC_ARM_REG_R0,0x1000e000);run(u,0x1000c880);preserved(u)
  if mode:
   # Existing GPIO0/BT selector107 retained; Wi-Fi adds channel1 selector96.
   assert u32(u,0xc1109884)&0xffff==0x606b
   assert u32(u,0xc1109880)&0x20002==0 # channel1 high level, not edge/low
   assert u32(u,0x10000064)==0x1000c941
   addresses=[a for a,_,_ in w]
   vec=addresses.index(0x10000064)
   # IRQ9 enable store must occur after vector install; GPIO0 setup also enables IRQ8.
   enables=[i for i,(a,_,v) in enumerate(w) if a==0xe000e100 and v==(1<<9)]
   assert len(enables)==1 and vec<enables[0]
   assert u32(u,0x1000d388)==0xffffffff
  else:
   assert u32(u,0x10000064)==0x100037b5
  # Real original cleanup executes and descriptor iteration masks IRQ9.
  run(u,0x1000c980);preserved(u)
  assert u32(u,0x10000064)==0x100037b5
  if mode:
   assert u32(u,0x1000d388)==0xffffffff
   assert any(a==0xe000e180 and v==(1<<9) for a,_,v in w)
   assert any(a==0xe000e280 and v==(1<<9) for a,_,v in w)
 # Dirty initial registers and repeated cycles: real setup/cleanup must
 # restore added channel1 fields while retaining original vendor policy.
 u,c,w=machine(patched);u.mem_map(0xc1109000,0x1000);u.mem_map(0xc8100000,0x1000)
 seeds=[(0xa55a55a5,0x12345678,0x76543210),(0xffffffff,0xffffffff,0xffffffff),(0,0,0)]
 for edge,pins,filt in seeds:
  for cycle in range(3):
   u.mem_write(0xc1109880,struct.pack('<4I',edge,pins,0xaced1234,filt))
   u.mem_write(0x1000d388,struct.pack('<I',9)) # stale event from previous trial
   u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,1);run(u,0x1000c800)
   u.reg_write(UC_ARM_REG_R0,0x1000e000);run(u,0x1000c880)
   assert u32(u,0x1000d388)==0xffffffff
   assert u32(u,0xc1109884)==0x606b
   run(u,0x1000c980)
   assert u32(u,0xc1109884)==pins
   assert u32(u,0xc1109880)&0x20002==edge&0x20002
   assert u32(u,0xc110988c)&0xf0==filt&0xf0
   assert u32(u,0xc1109888)==0xaced1234
   assert u32(u,0x10000064)==0x100037b5
 # A fresh IRQ posted at the unmask instruction must survive the remainder
 # of arm; do not clear it as if it were a stale event after original setup.
 u,c,w=machine(patched);u.mem_map(0xc1109000,0x1000);u.mem_map(0xc8100000,0x1000)
 u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,1);run(u,0x1000c800)
 from unicorn import UC_HOOK_MEM_WRITE
 fresh=[]
 def arrival(u,access,address,size,value,user):
  if address==0xe000e100 and value==(1<<9):
   assert u32(u,0x10000064)==0x1000c941
   fresh.append(True);u.mem_write(0x1000d388,struct.pack('<I',9))
 h=u.hook_add(UC_HOOK_MEM_WRITE,arrival)
 u.reg_write(UC_ARM_REG_R0,0x1000e000);run(u,0x1000c880)
 assert len(fresh)==1 and u32(u,0x1000d388)==9
 u.hook_del(h)
 # IRQ handler ABI: execute real NVIC helper and real shared-slot publisher.
 u,c,w=machine(patched);stub(u,0x10000810,c)
 def irq_exit(u,pc,size,user):
  if pc==0x10000b0c:
   assert u.reg_read(UC_ARM_REG_R0)==RET|1
   u.reg_write(UC_ARM_REG_PC,RET|1)
 u.hook_add(UC_HOOK_CODE,irq_exit);run(u,0x1000c940);preserved(u)
 assert u32(u,0x1000d388)==9
 addresses=[a for a,_,_ in w];assert addresses.index(0xe000e180)<addresses.index(0x1000d388)
 # Armed gate, stale/unrelated slots and real epilogue; wired fallback untouched.
 for armed in [False,True]:
  for value in [0xffffffff,0,8,9,10]:
   u,c,w=machine(patched);u.mem_write(0x10007050,struct.pack('<I',0x3d4|(0x20 if armed else 0)))
   u.mem_write(0x1000d388,struct.pack('<I',value))
   def boundary(u,pc,size,user):
    if pc in [0x1000c740,0x1000b830]:c.append(pc);u.emu_stop()
   hook=u.hook_add(UC_HOOK_CODE,boundary);u.emu_start(0x1000c901,0,count=10000)
   if armed and value==9:
    assert c==[0x1000b830] and u.reg_read(UC_ARM_REG_R6)==5
    assert u32(u,0x1000d388)==0xffffffff
    u.hook_del(hook);frame=[0xabc00000+i for i in range(5)]+[RET|1]
    u.reg_write(UC_ARM_REG_SP,0x1000f000-24);u.mem_write(0x1000f000-24,struct.pack('<6I',*frame))
    run(u,0x1000b830);assert u.reg_read(UC_ARM_REG_R0)==5;preserved(u)
   else:
    assert c==[0x1000c740] and u32(u,0x1000d388)==value;preserved(u)
 # Enter the real chained polls: Wi-Fi wins if both events exist. ETH
 # is consumed by existing code when Wi-Fi is absent/unarmed. No event must
 # replay the original vendor loop with its displaced registers intact.
 for armed in [False,True]:
  for wifi in [False,True]:
   for eth in [False,True]:
    u,c,w=machine(patched)
    u.mem_write(0x10007050,struct.pack('<I',0x3d4|(0x20 if armed else 0)))
    u.mem_write(0x1000d388,struct.pack('<I',9 if wifi else 0xffffffff))
    u.mem_write(0x1000d3a8,struct.pack('<I',23 if eth else 0xffffffff))
    u.mem_write(0x1000d398,struct.pack('<I',45))
    def chained_boundary(u,pc,size,user):
     if pc in [0x1000b830,0x1000b72a]:c.append(pc);u.emu_stop()
    u.hook_add(UC_HOOK_CODE,chained_boundary)
    u.emu_start(0x1000c901,0,count=10000)
    if armed and wifi:
     assert c==[0x1000b830] and u.reg_read(UC_ARM_REG_R6)==5
     assert u32(u,0x1000d388)==0xffffffff
     assert u32(u,0x1000d3a8)==(23 if eth else 0xffffffff)
    elif eth:
     assert c==[0x1000b830] and u.reg_read(UC_ARM_REG_R6)==10
     assert u32(u,0x1000d3a8)==0xffffffff
    else:
     assert c==[0x1000b72a] and u.reg_read(UC_ARM_REG_R2)==45
print('PASS: dirty-state repeated cycles restore added GPIO fields/mux/vector; stale slots cleared, fresh unmask event retained; simultaneous Wi-Fi/ETH precedence and no-event fallback exercised')
print('PASS: opt-in real GPIO setup maps X7 to IRQ9 high, installs vector before unmask, masks before publish, returns reason5 once and restores handler; wired baseline passes')
print('PENDING: physical CP wake output, M3 IRQ route, firmware authentication and sleep/resume; no deployment')
