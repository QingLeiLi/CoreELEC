#!/usr/bin/env python3
"""Execute patched DI write helpers vs GXL reference; no hardware claims."""
from pathlib import Path
import os, json, hashlib, re, subprocess, tempfile, shutil
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT', P.parent/'coreelec-audit'))
BASE='drivers/amlogic/media/deinterlace/'
PATCH=P/'patches/linux/0065-gxlx2-legacy-di-capabilities.patch'
def fn(s,name):
 m=re.search(r'^(?:static )?(?:void|int) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;depth=1
 while depth:depth+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]
with tempfile.TemporaryDirectory(prefix='e900-di-legacy-') as td:
 root=Path(td)
 rows=[r for r in json.loads((P/'tests/source-fixtures.json').read_text()) if r['path'].startswith(BASE) and r['path'].endswith('.c')]
 old={}
 for r in rows:
  data=(A/'sources'/r['path'].replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==r['sha256']
  p=root/r['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);old[p.name]=data.decode()
 for patch in sorted((P/'patches/linux').glob('*.patch')):
  if patch.name >= PATCH.name: break
  subprocess.run(['git','apply','--include='+BASE+'*',str(patch)],cwd=root,check=True,stdout=subprocess.PIPE)
 # Compare to the actual previous patch stack, including DI diagnostics.
 old={p.name:p.read_text() for p in (root/BASE).glob('*.c')}
 subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(PATCH)],check=True,stdout=subprocess.PIPE)
 di=root/BASE
 subprocess.run(['git','apply','--include='+BASE+'e900_di_cpu.h',
                 '--include=include/linux/amlogic/media/utils/meson_compat.h',
                 str(P/'patches/linux/0066-gxlx2-central-media-capabilities.patch')],cwd=root,check=True)
 new={p.name:p.read_text() for p in di.glob('*.c')}
 touched=[name for name in old if 'cpu_after_eq(' in old[name] or 'is_meson_gxl_cpu(' in old[name]]
 assert len(touched)==7
 for name in touched:
  assert not re.search(r'(?<!\w)cpu_after_eq\(',new[name]),name
  assert not re.search(r'(?<!\w)is_meson_gxl_cpu\(',new[name]),name
  # The policy include must be outside conditional includes (e.g. DET3D).
  assert new[name].index('#include "e900_di_cpu.h"') < (new[name].index('#ifdef') if '#ifdef' in new[name] else len(new[name])),name
  if name!='deinterlace.c':
   restored=new[name].replace('#include "e900_di_cpu.h"\n','').replace('e900_di_cpu_after_eq(', 'cpu_after_eq(').replace('e900_di_is_gxl_cpu(', 'is_meson_gxl_cpu(')
   assert restored==old[name],name
 header=(di/'e900_di_cpu.h').read_text()
 assert 'module_param(e900_di_legacy, bool, 0444)' in new['deinterlace.c']
 assert 'bool e900_di_legacy = true;' in new['deinterlace.c']
 assert 'static bool e900_di_trace;' in new['deinterlace.c']
 assert 'e900_di_snapshot(E900_DI_TIMEOUT);\n\t\t\tddbg_mod_save' in new['deinterlace.c']
 # Compile the real new header, including its explicit kernel dependencies.
 (root/'linux/amlogic').mkdir(parents=True)
 (root/'linux/types.h').write_text('#include <stdbool.h>\n')
 (root/'linux/amlogic/cpu_version.h').write_text('''#ifndef MOCK_CPU_VERSION
#define MOCK_CPU_VERSION
#define MESON_CPU_MAJOR_ID_GXL 0x21
#define MESON_CPU_MAJOR_ID_GXLX 0x26
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define MESON_CPU_MAJOR_ID_G12B 0x29
static unsigned int cpu;
static unsigned int get_cpu_type(void){return cpu;}
static bool is_meson_gxlx2_cpu(void){return cpu==0x2a;}
static bool is_meson_gxl_cpu(void){return cpu==0x21;}
static bool cpu_after_eq(unsigned x){return cpu>=x;}
#endif
''')
 # Actual functions and register definitions previously audited against pin.
 audited=(P/'boards/evidence/iptv-first-20261205/di-audit-functions.c').read_text()
 defs='\n'.join(l for l in audited.splitlines() if l.startswith('#define ') and not l.startswith('#define MESON_'))
 names=['di_hpre_gl_sw','ma_di_init','di_interrupt_ctrl','pre_hold_block_mode_config']
 bodies=[]
 for tag,s in [('orig',old['deinterlace_hw.c']),('fixed',new['deinterlace_hw.c'])]:
  for name in names:
   body=fn(s,name)
   for n in names:body=re.sub(r'\b'+n+r'\(',tag+'_'+n+'(',body)
   bodies.append(body)
  # Extract the real arbitration branch from each source, not a reconstructed fix.
  pred='e900_di_cpu_after_eq' if tag=='fixed' else 'cpu_after_eq'
  a=s.index('\tif ('+pred+'(MESON_CPU_MAJOR_ID_G12A)) {\n\t\tDI_Wr(DI_IF0_LUMA_FIFO_SIZE',s.index('void di_hw_init'))
  b=s.index('\n\t/* 17b3',a)
  bodies.append('static void '+tag+'_arb(void){unsigned short fifo_size_di=0xc0;\n'+s[a:b]+'\n}')
 code='''#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "e900_di_cpu.h"
bool e900_di_legacy=true;
static uint32_t registers[0x4000],trace_hash;
static unsigned short line_num_pre_frst=5;
static bool is_meson_txlx_cpu(void){return cpu==0x24;}
static void wr(unsigned r,unsigned v){assert(r<0x4000);registers[r]=v;trace_hash=(trace_hash*16777619U)^r;trace_hash=(trace_hash*16777619U)^v;}
static void bits(unsigned r,unsigned v,unsigned start,unsigned len){unsigned m;assert(len>0&&len<=32&&start+len<=32);m=(0xffffffffU>>(32-len))<<start;wr(r,(registers[r]&~m)|((v<<start)&m));}
'''+defs+'\n'+'\n'.join(bodies)+'''
static void execute(int fixed,unsigned input){
 if(fixed){fixed_ma_di_init();fixed_di_interrupt_ctrl(input&1,input&2,input&4,input&8,input&16);fixed_pre_hold_block_mode_config();fixed_di_hpre_gl_sw(input&1);fixed_arb();}
 else {orig_ma_di_init();orig_di_interrupt_ctrl(input&1,input&2,input&4,input&8,input&16);orig_pre_hold_block_mode_config();orig_di_hpre_gl_sw(input&1);orig_arb();}
}
static void reset(unsigned seed){unsigned j;trace_hash=2166136261U;for(j=0;j<0x4000;j++)registers[j]=seed?0xa5a5a5a5U:0;}
int main(void){unsigned actual,mode,input,seed,id;uint32_t expected[0x4000],hash;unsigned reference;
 for(actual=0x10;actual<=0x40;actual++)for(mode=0;mode<2;mode++){
  e900_di_legacy=mode;cpu=actual;reference=(mode&&actual==0x2a)?0x21:actual;
  assert(e900_di_cpu_type()==reference);assert(get_cpu_type()==actual);
  assert(e900_di_is_gxl_cpu()==(reference==0x21));
  for(id=0;id<256;id++)assert(e900_di_cpu_after_eq(id)==(reference>=id));
  for(input=0;input<32;input++)for(seed=0;seed<2;seed++){
   cpu=reference;reset(seed);execute(0,input);memcpy(expected,registers,sizeof(expected));hash=trace_hash;
   cpu=actual;reset(seed);execute(1,input);assert(trace_hash==hash);assert(!memcmp(expected,registers,sizeof(expected)));
   if(actual==0x2a&&mode){assert(registers[DI_PRE_HOLD]==0x801f001f);assert((registers[DI_ARB_CTRL]&0xffff)==0xf0f);assert(registers[DI_MTN_1_CTRL1]==0xa0202015);}
  }
 }
 puts("PASS: actual DI functions/all writes match GXL for GXLX2 legacy; other CPUs and opt-out retain baseline (6272 scenarios)");return 0;
}
'''
 src=root/'test.c';src.write_text(code)
 for std in ['gnu89','gnu99']:
  exe=root/std
  subprocess.run([shutil.which('clang') or 'cc','-std='+std,'-Wall','-Wextra','-Werror','-I'+str(root),'-I'+str(root/'include'),'-I'+str(di),str(src),'-o',str(exe)],check=True)
  subprocess.run([str(exe)],check=True)
 diag=r"""
#include <stdbool.h>
#include <stdio.h>
#include <assert.h>
#include "e900_di_cpu.h"
bool e900_di_legacy=true;
static bool e900_di_trace;
struct pre {int in_seq,pre_ready_seq,pre_de_busy,pre_de_process_done,pre_de_irq_timeout_count;};
static struct pre di_pre_stru;
static unsigned reads,prints,allowed;
static unsigned Rd(unsigned reg){reads++;return reg;}
struct ratelimit_state {unsigned count;};
#define HZ 100
#define RATELIMIT_STATE_INIT(name,interval,burst) {0}
static bool __ratelimit(struct ratelimit_state *s){return s->count++ < allowed;}
static char last_log[1024];
#define pr_info(...) do {assert(snprintf(last_log,sizeof(last_log),__VA_ARGS__)>0);prints++;}while(0)
enum e900_di_stage {E900_DI_SUBMIT,E900_DI_IRQ,E900_DI_TIMEOUT};
"""+'\n'.join(l for l in defs.splitlines() if not any(n in l for n in ['RDMA_WR','DI_Wr']))+'\n'+fn(new['deinterlace.c'],'e900_di_snapshot')+r"""
int main(void){
 cpu=0x2a;allowed=1;e900_di_snapshot(E900_DI_SUBMIT);assert(!reads&&!prints);
 e900_di_trace=true;cpu=0x21;e900_di_snapshot(E900_DI_SUBMIT);assert(!reads&&!prints);
 cpu=0x2a;e900_di_snapshot(E900_DI_SUBMIT);assert(reads==5&&prints==1);
 e900_di_snapshot(E900_DI_SUBMIT);assert(reads==5&&prints==1);
 e900_di_snapshot(E900_DI_IRQ);assert(reads==10&&prints==2);
 e900_di_snapshot(E900_DI_TIMEOUT);assert(reads==15&&prints==3);
 puts("PASS: real snapshot does no MMIO when disabled/other CPU; submit/IRQ/timeout have independent limits");return 0;
}
"""
 # Snapshot uses the same validated register constants; CLK is outside the math helpers.
 if '#define DI_CLKG_CTRL ' not in diag:diag=diag.replace('enum e900_di_stage {', '#define DI_CLKG_CTRL 0x1718\nenum e900_di_stage {',1)
 src.write_text(diag)
 for std in ['gnu89','gnu99']:
  exe=root/('diag-'+std)
  subprocess.run([shutil.which('clang') or 'cc','-std='+std,'-Wall','-Wextra','-Werror','-I'+str(root),'-I'+str(root/'include'),'-I'+str(di),str(src),'-o',str(exe)],check=True)
  subprocess.run([str(exe)],check=True)
 print('PASS: seven DI translation units share policy; real header compiles; boot-only opt-out, trace default off')
 print('PENDING: full ARM build, pre IRQ, default-DI playback/Stop/replay and non-interlaced regression')
