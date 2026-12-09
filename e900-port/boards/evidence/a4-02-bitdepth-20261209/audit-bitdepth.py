#!/usr/bin/env python3
"""Actual probe/fallback blocks and bitdepth field helpers; mocked registers.
Usage: audit-bitdepth.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'model.json').unlink(missing_ok=True)
v=root/'drivers/amlogic/media/enhancement/amvecm';pq=(v/'amvecm.c').read_text();bits=(v/'bitdepth.c').read_text();hw=(root/'drivers/amlogic/media/video_sink/video_hw.c').read_text()
def function(text,name):
 m=re.search(r'void '+name+r'\([^;]*?\)\s*\{',text,re.S);assert m,name
 end=m.end();depth=1
 while depth:
  depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[m.start():end]
a=pq.index('\tif (is_meson_txlx_cpu()) {',pq.index('init_pattern_detect();'));b=pq.index('\n\tmemset(&vpp_hist_param',a);probe=pq[a:b]
a=hw.index('\tif (is_meson_gxm_cpu()) {',hw.index('int video_hw_init('));b=hw.index('\n\t/* select afbcd output',a);fallback=hw[a:b]
cpu=root/'include/linux/amlogic/cpu_version.h';defs='\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))
headers=[v/'arch/vpp_regs.h',v/'arch/vpp_dolbyvision_regs.h',v/'bitdepth.h']
source='''#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
'''+defs+'\n'+'\n'.join('#include '+json.dumps(str(p)) for p in headers)+'\n'+'''
u32 regs[65536];int cpu_id,profile,writes;u32 last_addr;
int cpu_after_eq(int id){return cpu_id>=id;}
'''
for name,ident in [('gxm','GXM'),('txlx','TXLX'),('txhd','TXHD'),('g12a','G12A'),('g12b','G12B')]:source+='int is_meson_'+name+'_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_'+ident+';}\n'
source+='''
void wr(u32 r,u32 x){regs[r]=x;last_addr=r;writes++;}
void rmw(u32 r,u32 x,unsigned s,unsigned w){u32 m=(u32)(((1ULL<<w)-1)<<s);wr(r,(regs[r]&~m)|((x<<s)&m));}
#define WRITE_VPP_REG(r,x) wr(r,x)
#define WRITE_VPP_REG_BITS(r,x,s,w) rmw(r,x,s,w)
#define WRITE_VCBUS_REG(r,x) wr(r,x)
#define WRITE_VCBUS_REG_BITS(r,x,s,w) rmw(r,x,s,w)
void vpp_set_12bit_datapath2(void){profile=122;}
void vpp_set_10bit_datapath1(void){profile=10;}
void vpp_set_12bit_datapath_g12a(void){profile=123;}
'''
helpers=['vpp_set_pre_u2s','vpp_set_post_u2s','vpp_set_pre_s2u','vpp_set_post_s2u','vpp_vd1_if_bits_mode','vpp_vd2_if_bits_mode']
source+='\n'.join(function(bits,n) for n in helpers)
source+='\nvoid probe(void){'+probe+'}\nvoid fallback(void){'+fallback+'}\n'
source+='''
int main(void){int c,seed,helper,mode;u32 seeds[]={0,0xffffffff,0x08000800,0x20002000};
for(c=0;c<128;c++)for(seed=0;seed<4;seed++){
cpu_id=c;regs[0x1a07]=regs[0x1d93]=regs[0x1d94]=regs[0x1d95]=seeds[seed];profile=writes=0;probe();fallback();
printf("P %x %x %d %x %x %x %x\\n",c,seeds[seed],profile,regs[0x1a07],regs[0x1d93],regs[0x1d94],regs[0x1d95]);}
cpu_id=0x2a;
for(helper=0;helper<4;helper++)for(mode=0;mode<5;mode++)for(seed=0;seed<4;seed++){
regs[0x1d94]=regs[0x1d95]=seeds[seed];writes=0;
switch(helper){case 0:vpp_set_pre_u2s(mode);break;case 1:vpp_set_post_u2s(mode);break;case 2:vpp_set_pre_s2u(mode);break;case 3:vpp_set_post_s2u(mode);break;}
printf("C %d %d %x %x %x %x\\n",helper,mode,seeds[seed],last_addr,regs[0x1d94],regs[0x1d95]);}
{int cpus[]={0x21,0x2a,0x28,0x29};for(c=0;c<4;c++)for(helper=0;helper<2;helper++)for(mode=0;mode<4;mode++){
cpu_id=cpus[c];writes=0;if(helper==0)vpp_vd1_if_bits_mode(mode);else vpp_vd2_if_bits_mode(mode);
printf("M %x %d %d %x\\n",cpu_id,helper,mode,last_addr);}}
return 0;}
'''
(out/'actual-bitdepth.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-bitdepth-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-bitdepth.c'),'-o',str(exe)],check=True);trace=subprocess.check_output([str(exe)],text=True)
probes=[];convs=[];modes=[]
for line in trace.splitlines():
 p=line.split()
 if p[0]=='P':
  c,seed=int(p[1],16),int(p[2],16);profile=int(p[3]);values=list(map(lambda x:int(x,16),p[4:]));probes.append(dict(cpu=c,seed=seed,profile=profile,values=values))
  if c in [0x21,0x2a]:assert profile==0 and values==[seed]*4
 elif p[0]=='C':
  helper,mode=int(p[1]),int(p[2]);seed,addr,para0,para1=map(lambda x:int(x,16),p[3:]);mask=0x3fff0000 if helper<2 else 0x3fff
  changed=para0 if helper in [0,2] else para1;other=para1 if helper in [0,2] else para0
  assert ((changed^seed)&~mask)==0 and other==seed
  convs.append(dict(helper=helper,mode=mode,seed=seed,addr=addr,para0=para0,para1=para1))
 else:modes.append([int(p[1],16),int(p[2]),int(p[3]),int(p[4],16)])
for layer in [0,1]:
 assert {r[3] for r in modes if r[0]==0x21 and r[1]==layer}=={r[3] for r in modes if r[0]==0x2a and r[1]==layer}
 assert {r[3] for r in modes if r[0]==0x2a and r[1]==layer}!={r[3] for r in modes if r[0]==0x28 and r[1]==layer}
(out/'trace.txt').write_text(trace)
files=[v/'amvecm.c',v/'bitdepth.c',root/'drivers/amlogic/media/video_sink/video_hw.c',cpu]+headers
(out/'model.json').write_text(json.dumps(dict(probe_cases=len(probes),conversion_cases=len(convs),mode_cases=len(modes),gxlx2_probe=[r for r in probes if r['cpu']==0x2a],conversions=convs,modes=modes,files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},boundary='Selected actual blocks/helpers. Profile child calls mocked: no claim on their register effects for other CPUs. Fallback models opt-out, not the default deferred GXLX2 initialization. All register reads/writes synthetic.'),indent=2)+'\n')
print('PASS:',len(probes),'probe/fallback cases,',len(convs),'conversion-field cases,',len(modes),'MIF mode cases; GXLX2 preserves tested initial controls and selects legacy MIF')
