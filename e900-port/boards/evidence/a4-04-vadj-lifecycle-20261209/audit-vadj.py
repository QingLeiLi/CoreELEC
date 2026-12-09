#!/usr/bin/env python3
"""Actual VADJ helpers/latch and offset cleanup, with synthetic caller stages.
Usage: audit-vadj.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'model.json').unlink(missing_ok=True)
vecm=root/'drivers/amlogic/media/enhancement/amvecm';pq=(vecm/'amvecm.c').read_text();ve=(vecm/'amve.c').read_text();csc=(vecm/'amcsc.c').read_text()
def function(text,name):
 masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:re.sub(r'[^\n]',' ',m[0]),text,flags=re.S)
 m=re.search(r'void '+name+r'\([^;]*?\)\s*\{',masked,re.S);assert m,name
 end=m.end();depth=1
 while depth:
  depth+=(masked[end]=='{')-(masked[end]=='}');end+=1
 return text[m.start():end]
a=csc.index('\tif (need_adjust_contrast_saturation & 1)');b=csc.index('\n\tif (cur_csc_type',a);cleanup=csc[a:b]
cpu=root/'include/linux/amlogic/cpu_version.h';flags=root/'include/linux/amlogic/media/amvecm/amvecm.h'
defs='\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))
defs+='\n'+'\n'.join(re.findall(r'^#define FLAG_(?:VADJ1_(?:CON|BRI|COLOR)|BRI_CON)\s+[^\n]+',flags.read_text(),re.M))
source='''#include <stdint.h>
#include <stdio.h>
#include <stdarg.h>
#include <assert.h>
typedef uint32_t u32;typedef int16_t s16;
'''+defs+'\n#include '+json.dumps(str(vecm/'arch/vpp_regs.h'))+'\n'+'''
struct vframe_s {unsigned source_type,signal_type;};
#define VFRAME_SOURCE_TYPE_OTHERS 0
#define VFRAME_SOURCE_TYPE_TUNER 1
#define VFRAME_SOURCE_TYPE_CVBS 2
#define VFRAME_SOURCE_TYPE_COMP 3
#define VFRAME_SOURCE_TYPE_HDMI 4
#define PROC_SDR_TO_HDR 1
u32 regs[65536],vecm_latch_flag;int cpu_id,amve_debug,contrast_adj_sel;
s16 saturation_ma,saturation_mb,saturation_ma_shift,saturation_mb_shift;
int vd1_contrast_offset,saturation_offset,sdr_saturation_offset=20,lut_289_en,sdr_process_mode[2];
int writes,unexpected;int requested_contrast=128;
int get_cpu_type(void){return cpu_id;}
int is_meson_gxtvbb_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXTVBB;}
int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}
void pr_info(const char *fmt,...){(void)fmt;}
#define pr_amve_dbg(...) ((void)0)
u32 rd(u32 r){return regs[r];}
u32 rb(u32 r,unsigned s,unsigned w){return (regs[r]>>s)&((1U<<w)-1);}
void wr(u32 r,u32 v){regs[r]=v;writes++;}
void bits(u32 r,u32 v,unsigned s,unsigned w){u32 mask=((1U<<w)-1)<<s;wr(r,(regs[r]&~mask)|((v<<s)&mask));}
#define READ_VPP_REG(r) rd(r)
#define READ_VPP_REG_BITS(r,s,w) rb(r,s,w)
#define VSYNC_WRITE_VPP_REG(r,v) wr(r,v)
#define VSYNC_WRITE_VPP_REG_BITS(r,v,s,w) bits(r,v,s,w)
void vpp_contrast_adj_by_uv(int u,int v){unexpected++;}
void vpp_vd_adj1_brightness(int b,struct vframe_s *f){unexpected++;}
void vpp_vd1_mtx_rgb_contrast(int c,struct vframe_s *f){unexpected++;}
void vd1_brightness_contrast(int b,int c){unexpected++;}
int calculate_contrast_adj(int l){return requested_contrast;}
'''
source+=function(ve,'vpp_vd_adj1_contrast')+'\n'+function(pq,'vpp_vd_adj1_saturation_hue')+'\n'+function(ve,'amvecm_bricon_process')+'\n'+function(ve,'amvecm_color_process')
source+='\nvoid normalize(int need_adjust_contrast_saturation){int vd_path=0;struct {u32 luminance[2];} value={{1000000,0}},*p=&value;'+cleanup+'}\n'
source+='''
int main(void){int c,base,step;int cpus[]={0x21,0x2a};struct vframe_s vf={0};
for(c=0;c<2;c++)for(base=0;base<2;base++){
cpu_id=cpus[c];saturation_ma=base?-32:0;saturation_mb=0;regs[VPP_VADJ1_Y]=0x2aa00;regs[VPP_VADJ_CTRL]=0;vecm_latch_flag=0;
for(step=0;step<8;step++){
writes=unexpected=0;
if(step==0)normalize(0);
if(step==1){saturation_offset=32;normalize(3);}
/* step2: no frame, no normalization. step3: normalization/preflight only. */
if(step==3)normalize(0);
if(step==6){regs[VPP_VADJ1_Y]=(regs[VPP_VADJ1_Y]&~255U)|0x77;vecm_latch_flag|=FLAG_VADJ1_CON;}
if(step==0||step==1||step==4||step==5||step==6||step==7){amvecm_bricon_process(0,step==6?2048:vd1_contrast_offset,&vf);amvecm_color_process(saturation_offset,0,&vf);}
assert(unexpected==0);
printf("%x %d %d %d %d %x %d %x %x %x %x\\n",cpu_id,base,step,vd1_contrast_offset,saturation_offset,vecm_latch_flag,writes,regs[VPP_VADJ1_Y],regs[VPP_VADJ1_MA_MB],regs[VPP_VADJ1_MC_MD],regs[VPP_VADJ_CTRL]);
}}
return 0;}
'''
(out/'actual-vadj.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-vadj-') as d:
 exe=pathlib.Path(d)/'test'
 # Old source computes dead locals; keep that unrelated host warning out of -Werror.
 subprocess.run([shutil.which('clang') or 'cc','-std=c99','-fno-strict-overflow','-Wall','-Werror','-Wno-unused-but-set-variable',str(out/'actual-vadj.c'),'-o',str(exe)],check=True)
 trace=subprocess.check_output([str(exe)],text=True)
rows={}
for line in trace.splitlines():
 p=line.split();key=(int(p[0],16),int(p[1]),int(p[2]));rows[key]=[int(p[3]),int(p[4]),int(p[5],16),int(p[6])]+[int(v,16) for v in p[7:]]
for c in [0x21,0x2a]:
 for base in [0,1]:
  r=[rows[c,base,i] for i in range(8)]
  assert r[0][4:]==r[4][4:] and r[0][4:]!=r[1][4:]
  assert r[2][3]==r[3][3]==r[5][3]==r[7][3]==0
  assert r[3][0:2]==[0,0] and r[3][2]!=0 and r[3][4:]==r[1][4:]
  assert r[4][2]==0 and r[6][2]==0 and r[6][3]==0 and (r[6][4]&255)==0x77
for base in [0,1]:
 for step in range(8):assert rows[0x21,base,step]==rows[0x2a,base,step]
(out/'trace.txt').write_text(trace)
(out/'model.json').write_text(json.dumps(dict(stages=len(rows),steps=['neutral applied','synthetic HDR adjustment applied','no frame/no producer','neutral producer/preflight, no consumer','next frame consumes neutral','steady frame no request','invalid contrast consumes latch/no write','no automatic retry'],files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [vecm/'amvecm.c',vecm/'amve.c',vecm/'amcsc.c',cpu,flags,root/'Makefile']},boundary='Selected real cleanup/helpers/latch functions. Caller scheduling and contrast calculation mocked. Hue=0 only; host uses kernel -fno-strict-overflow; no ARM compiler or full-pipeline certification. MMIO/RDMA is synthetic.'),indent=2)+'\n')
print('PASS:',len(rows),'stages; GXL/GXLX2 writes identical; next-frame neutral restores baseline; invalid contrast clears latch without retry')
