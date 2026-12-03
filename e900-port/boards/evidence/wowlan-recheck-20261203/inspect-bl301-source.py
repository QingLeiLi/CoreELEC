from pathlib import Path
import sys
import struct,json,hashlib
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_PC
P=Path(sys.argv[1]).resolve()
images={'bl30':(P/'trial-build297/bootloader-offline/bl30.bin').read_bytes(),'bl301':(P/'trial-build297/wol-offline-v4/bl301.offline.bin').read_bytes()}
r={'inputs':{k:hashlib.sha256(v).hexdigest() for k,v in images.items()},'offline_only':True,'modes':{}}
for mode in [0,1]:
 u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);u.mem_map(0x10000000,0x10000);u.mem_map(0xe000e000,0x1000)
 for k,base in [('bl30',0x10000000),('bl301',0x1000a400)]:u.mem_write(base,images[k])
 u.reg_write(UC_ARM_REG_SP,0x1000f000);u.reg_write(UC_ARM_REG_LR,0x1000ff01);u.reg_write(UC_ARM_REG_R0,0x1000e000);u.reg_write(UC_ARM_REG_R1,mode)
 def stop(u,addr,size,data):
  if addr==0x1000ff00:u.emu_stop()
 u.hook_add(UC_HOOK_CODE,stop);u.emu_start(0x1000c701,0,count=10000);assert u.reg_read(UC_ARM_REG_PC)==0x1000ff00
 data=bytes(u.mem_read(0x1000e000,180));status,sources,n=struct.unpack_from('<III',data);assert n<=6
 r['modes'][str(mode)]={'status':status,'sources':hex(sources),'wifi_source_bit5':bool(sources&(1<<5)),'gpio_count':n,'gpios':[dict(zip(['wakeup_id','gpio_in_idx','gpio_in_ao','gpio_out_idx','gpio_out_ao','irq','trig_type'],struct.unpack_from('<7i',data,12+i*28))) for i in range(n)]}
print(json.dumps(r,indent=2))
