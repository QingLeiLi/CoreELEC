from pathlib import Path
import re,subprocess,tempfile,hashlib,json,shutil
r=Path('/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/gen3-research-20261124/linux-amlogic')
out=Path('/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/github-CoreELEC/e900-port/boards/evidence/iptv-first-20261205')
s=(r/'drivers/amlogic/media/deinterlace/deinterlace_hw.c').read_text();reg=(r/'drivers/amlogic/media/deinterlace/register.h').read_text()
reg+='\n'+(r/'include/linux/amlogic/media/registers/regs/di_regs.h').read_text()+'\n'+(r/'include/linux/amlogic/media/registers/regs/viu_regs.h').read_text()
def fn(name):
 m=re.search(r'^(?:static )?(?:void|int) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]
names=['di_hpre_gl_sw','ma_di_init','di_interrupt_ctrl','pre_hold_block_mode_config']
body='\n'.join(fn(n) for n in names)
regs=sorted(set(re.findall(r'\b(?:DI|MCDI|VD1)_[A-Z0-9_]+\b',body)))
defs=[]
for n in regs:
 m=re.search(r'^#define\s+'+n+r'\s+([^\n]+)',reg,re.M);assert m,n;defs.append('#define '+n+' '+m[1].split('/*')[0])
# Actual arbitration branch from di_hw_init, isolated without changing its code.
a=s.index('\tif (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {\n\t\tDI_Wr(DI_IF0_LUMA_FIFO_SIZE',s.index('void di_hw_init'))
b=s.index('\n\t/* 17b3',a);arb=s[a:b]
for n in ['DI_IF0_LUMA_FIFO_SIZE','DI_ARB_CTRL']:
 if n not in regs:
  m=re.search(r'^#define\s+'+n+r'\s+([^\n]+)',reg,re.M);defs.append('#define '+n+' '+m[1].split('/*')[0])
code='''#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define MESON_CPU_MAJOR_ID_G12B 0x29
#define MESON_CPU_MAJOR_ID_GXLX 0x26
static unsigned cpu,registers[0x4000];
static unsigned short line_num_pre_frst=5;
static bool cpu_after_eq(unsigned x){return cpu>=x;}
static bool is_meson_txlx_cpu(void){return cpu==0x24;}
static void wr(unsigned r,unsigned v){registers[r]=v;}
static void bits(unsigned r,unsigned v,unsigned start,unsigned len){unsigned m=((1U<<len)-1)<<start;registers[r]=(registers[r]&~m)|((v<<start)&m);}
#define RDMA_WR wr
#define DI_Wr wr
#define RDMA_WR_BITS bits
#define DI_Wr_reg_bits bits
'''+ '\n'.join(defs)+'\n'+body+'\nstatic void arb(void){unsigned short fifo_size_di=0xc0;\n'+arb+'\n}\n'+'''
int main(void){unsigned cpus[]={0x21,0x2a,0x28,0x29},i;
 for(i=0;i<4;i++){
  cpu=cpus[i];for(unsigned j=0;j<0x4000;j++)registers[j]=0;ma_di_init();di_interrupt_ctrl(1,0,0,0,0);pre_hold_block_mode_config();arb();
  printf("cpu=0x%x motion=0x%x hold=0x%x intr=0x%x arb=0x%x\\n",cpu,registers[DI_MTN_1_CTRL1],registers[DI_PRE_HOLD],registers[DI_INTR_CTRL],registers[DI_ARB_CTRL]);
 }
 return 0;
}
'''
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'test.c';p.write_text(code);subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Wextra','-Werror',str(p),'-o',str(p.with_suffix(''))],check=True);result=subprocess.check_output([str(p.with_suffix(''))],text=True)
(out/'di-branch-audit.txt').write_text(result+'\nThis executes the pinned original functions with mocked register writes; it proves software branch selection, not hardware behavior.\n')
(out/'di-audit-functions.c').write_text(code)
(out/'di-source-hashes.json').write_text(json.dumps({str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [r/'drivers/amlogic/media/deinterlace/deinterlace_hw.c',r/'drivers/amlogic/media/deinterlace/register.h']},indent=2)+'\n')
print(result)
