from pathlib import Path
import importlib.util,struct,json
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm64_const import *
p=Path('e900-port/scripts/prepare-aml-burner.py');sp=importlib.util.spec_from_file_location('burn',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
b=Path('../aml-burn-work/integration-47279070941-20261204-230237/bl33.bin').read_bytes()
results=[]
for fixed in [False,True]:
 for tpl in [0,1]:
  for err in [0,1]:
   u=Uc(UC_ARCH_ARM64,UC_MODE_ARM);u.mem_map(m.BASE,0x100000);u.mem_write(m.BASE,m.patch_bl33(b) if fixed else b)
   u.mem_map(0x2000000,0x20000);u.reg_write(UC_ARM64_REG_SP,0x2010000);u.reg_write(UC_ARM64_REG_LR,0x201f000)
   env={'bootcmd':'run storeboot'};flashed={'bootcmd':'run start_autoscript; run storeboot','start_emmc_autoscript':'CORELEC_RAW_BOOT'};calls=[];saved=[]
   def text(a):return bytes(u.mem_read(a,256)).split(b'\0',1)[0].decode()
   def hook(u,pc,size,_):
    if pc==0x201f000:u.emu_stop();return
    if pc not in [0x1049618,0x103977c,0x100d070,0x10390e4,0x1039e48,0x103e7b0,0x10a1534]:return
    calls.append(hex(pc));v=0
    if pc==0x1049618:v=tpl
    elif pc==0x103977c:env.clear();env['bootcmd']='run storeboot'
    elif pc==0x100d070:env.clear();env.update(flashed)
    elif pc==0x10390e4:env[text(u.reg_read(UC_ARM64_REG_X0))]=text(u.reg_read(UC_ARM64_REG_X1))
    elif pc==0x103e7b0:
     assert text(u.reg_read(UC_ARM64_REG_X0))=='saveenv';saved.append(dict(env));v=err
    u.reg_write(UC_ARM64_REG_X0,v);u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_LR))
   u.hook_add(UC_HOOK_CODE,hook);u.emu_start(0x104e32c,0,count=10000)
   assert u.reg_read(UC_ARM64_REG_PC)==0x201f000 and len(saved)==1
   assert u.reg_read(UC_ARM64_REG_X0)==err
   if fixed:
    assert saved[0]['bootcmd']==flashed['bootcmd'] and saved[0]['start_emmc_autoscript']=='CORELEC_RAW_BOOT' and saved[0]['upgrade_step']=='2'
    assert '0x103977c' not in calls and calls.count('0x100d070')==1
   else:assert saved[0]['bootcmd']=='run storeboot'
   results.append(dict(fixed=fixed,tpl=tpl,save_error=err,bootcmd=saved[0]['bootcmd'],upgrade_step=saved[0]['upgrade_step'],calls=calls))
Path('/tmp/e900-burn-finish-results.json').write_text(json.dumps(results,indent=2)+'\n')
print('PASS: actual ARM64 finish baseline loses CE ENV; patched imports once, preserves CE, saves upgrade2; both tpl flags and save errors')
