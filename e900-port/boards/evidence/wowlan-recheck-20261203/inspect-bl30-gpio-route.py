from pathlib import Path
import sys
import struct,json
from unicorn import *
from unicorn.arm_const import *
P=Path(sys.argv[1]).resolve();d=(P/'trial-build297/bootloader-offline/bl30.bin').read_bytes()
r=[]
for pin in [97,86]:
 u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
 for base,size in [(0x10000000,0x10000),(0xc1109000,0x1000),(0xe000e000,0x1000)]:u.mem_map(base,size)
 u.mem_write(0x10000000,d);u.reg_write(UC_ARM_REG_SP,0x1000f000);u.reg_write(UC_ARM_REG_LR,0x1000ff01)
 # A single non-AO GPIO wake descriptor, original board uses IRQ8/falling.
 u.mem_write(0x1000e000,struct.pack('<7i',16,pin,0,-1,-1,8,2));u.reg_write(UC_ARM_REG_R0,0x1000e000)
 writes=[]
 def hook(u,access,addr,size,value,extra):
  if addr>=0xc0000000:writes.append(dict(address=hex(addr),size=size,value=hex(value)))
 def stop(u,addr,size,extra):
  if addr==0x1000ff00:u.emu_stop()
 u.hook_add(UC_HOOK_MEM_WRITE,hook);u.hook_add(UC_HOOK_CODE,stop)
 u.emu_start(0x10003c91,0,count=10000);assert u.reg_read(UC_ARM_REG_PC)==0x1000ff00
 r.append({'offline_only':True,'input_gpio_idx':pin,'irq':8,'trigger':2,'writes':writes,'gpio_irq_pin_selector':hex(struct.unpack('<I',u.mem_read(0xc1109884,4))[0])})
print(json.dumps(r,indent=2))
