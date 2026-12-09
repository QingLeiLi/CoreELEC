#!/usr/bin/env python3
"""Actual white-balance helpers, unselected bank-width candidate and cache model.
Usage: audit-wb.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import difflib,gzip,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'model.json').unlink(missing_ok=True)
v=root/'drivers/amlogic/media/enhancement/amvecm';ve=(v/'amve.c').read_text();pq=(v/'amvecm.c').read_text();csc=(v/'amcsc.c').read_text();ch=(v/'amcsc.h').read_text()
def function(text,sig):
 masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:re.sub(r'[^\n]',' ',m[0]),text,flags=re.S)
 m=re.search(re.escape(sig)+r'[^;{]*\{',masked,re.S);assert m,sig
 start=m.start();end=m.end();depth=1
 while depth:
  depth+=(masked[end]=='{')-(masked[end]=='}');end+=1
 return text[start:end]
old=function(ve,'void vpp_set_rgb_ogo(');needle='WRITE_VPP_REG_BITS(VPP_MATRIX_CTRL, 3, 8, 2);';assert old.count(needle)==1
new=old.replace(needle,'WRITE_VPP_REG_BITS(VPP_MATRIX_CTRL, 3, 8, 3);')
(out/'candidate.diff').write_text(''.join(difflib.unified_diff(ve.splitlines(True),ve.replace(old,new).splitlines(True),fromfile='a/drivers/amlogic/media/enhancement/amvecm/amve.c',tofile='b/drivers/amlogic/media/enhancement/amvecm/amve.c')))
cpu=root/'include/linux/amlogic/cpu_version.h';amstream=root/'include/linux/amlogic/media/utils/amstream.h'
source='''#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
typedef uint32_t u32;
'''+ '\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))+'\n'
for name in ['arch/vpp_regs.h','arch/vpp_dolbyvision_regs.h']:source+='#include '+json.dumps(str(v/name))+'\n'
source+=re.search(r'struct tcon_rgb_ogo_s\s*\{.*?\}',amstream.read_text(),re.S)[0]+';\n'
source+=re.search(r'^#define COEFF_NORM[^\n]+',csc,re.M)[0]+'\n#define MATRIX_5x3_COEF_SIZE 24\n'
source+='#define MTX_BYPASS_RGB_OGO 1\n#define MTX_RGB2YUVL_RGB_OGO 2\n'
for name in ['bypass_coeff','RGB709_to_YUV709l_coeff']:source+=re.search(r'static int '+name+r'\[[^;]+?;',csc,re.S)[0]+'\n'
source+=re.search(r'static int wb_init_bypass_coef\[[^;]+?;',pq,re.S)[0]+'\n'
source+=re.search(r'enum mtx_en_e\s*\{.*?\};',ch,re.S)[0]+'\n'
source+='\n'.join(re.findall(r'^#define (?:POST|VD2|VD1|XVY|OSD1)_MTX_EN_MASK[^\n]+',ch,re.M))+'\n'
source+='''
u32 event_addr[128],event_value[128],saved_addr[128],saved_value[128];int event_count,saved_count;
u32 regs[65536],data_hash,mtx_en_mux;int cpu_id,lcd,video_rgb_ogo_xvy_mtx,video_rgb_ogo_xvy_mtx_latch,wb_en;
int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}
int is_meson_txlx_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXLX;}
int is_meson_txhd_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXHD;}
int is_meson_tm2_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TM2;}
int vinfo_lcd_support(void){return lcd;}
void wr(u32 r,u32 x){regs[r]=x;if(r!=VPP_MATRIX_CTRL){assert(event_count<128);event_addr[event_count]=r;event_value[event_count++]=x;data_hash=(data_hash^r)*16777619U^x;}}
void bits(u32 r,u32 x,unsigned s,unsigned n){u32 mask=((1U<<n)-1)<<s;wr(r,(regs[r]&~mask)|((x<<s)&mask));}
#define WRITE_VPP_REG(r,x) wr(r,x)
#define WRITE_VPP_REG_BITS(r,x,s,n) bits(r,x,s,n)
#define READ_VPP_REG(r) regs[r]
#define VSYNC_WRITE_VPP_REG(r,x) wr(r,x)
'''
source+=old+'\n'+new.replace('vpp_set_rgb_ogo(','candidate_rgb_ogo(',1)+'\n'+function(pq,'static void amvecm_wb_init(')+'\n'+function(ve,'void amvecm_wb_enable(')+'\n'+function(csc,'static void vpp_set_mtx_en_read(')+'\n'+function(csc,'static void vpp_set_mtx_en_write(')
source+='''
int main(void){int c,route,bank,en,param,latch,variant;int cpus[]={0x21,0x2a,0x24,0x28};
for(c=0;c<4;c++)for(route=0;route<2;route++)for(bank=0;bank<8;bank++)for(en=0;en<2;en++)for(param=0;param<3;param++)for(latch=0;latch<3;latch++)for(lcd=0;lcd<2;lcd++)for(variant=0;variant<2;variant++){
struct tcon_rgb_ogo_s p={0};p.en=en;p.r_gain=1024;p.g_gain=1024;p.b_gain=1024;
if(param==1){p.r_gain=2047;p.r_pre_offset=1023;p.g_post_offset=511;}else if(param==2){p.b_pre_offset=-512;p.r_post_offset=-64;}
memset(regs,0,sizeof(regs));regs[VPP_MATRIX_CTRL]=0x80000000U|(bank<<8);cpu_id=cpus[c];video_rgb_ogo_xvy_mtx=route;video_rgb_ogo_xvy_mtx_latch=latch;data_hash=0;event_count=0;
if(variant)candidate_rgb_ogo(&p);else vpp_set_rgb_ogo(&p);
if(!variant){saved_count=event_count;memcpy(saved_addr,event_addr,event_count*sizeof(u32));memcpy(saved_value,event_value,event_count*sizeof(u32));}else{assert(saved_count==event_count);assert(memcmp(saved_addr,event_addr,event_count*sizeof(u32))==0);assert(memcmp(saved_value,event_value,event_count*sizeof(u32))==0);}
printf("T %x %d %d %d %d %d %d %d %x %x\\n",cpu_id,route,bank,en,param,latch,lcd,variant,regs[VPP_MATRIX_CTRL],data_hash);
}
{struct tcon_rgb_ogo_s p={0};cpu_id=0x2a;video_rgb_ogo_xvy_mtx=0;regs[VPP_GAINOFF_CTRL0]=0;amvecm_wb_init(false);printf("S 0 %x\\n",regs[VPP_GAINOFF_CTRL0]);amvecm_wb_enable(1);printf("S 1 %x\\n",regs[VPP_GAINOFF_CTRL0]);p.en=1;p.r_gain=p.g_gain=p.b_gain=1024;vpp_set_rgb_ogo(&p);printf("S 2 %x\\n",regs[VPP_GAINOFF_CTRL0]);amvecm_wb_enable(0);printf("S 3 %x\\n",regs[VPP_GAINOFF_CTRL0]);}
video_rgb_ogo_xvy_mtx=1;regs[VPP_MATRIX_CTRL]=0;vpp_set_mtx_en_read();amvecm_wb_enable(1);printf("C 0 %x\\n",regs[VPP_MATRIX_CTRL]);vpp_set_mtx_en_write();printf("C 1 %x\\n",regs[VPP_MATRIX_CTRL]);
return 0;}
'''
(out/'actual-wb.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-wb-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-fno-strict-overflow','-Wall','-Werror',str(out/'actual-wb.c'),'-o',str(exe)],check=True);trace=subprocess.check_output([str(exe)],text=True)
rows={};seq={};cache={}
for line in trace.splitlines():
 p=line.split()
 if p[0]=='T':rows[(int(p[1],16),)+tuple(map(int,p[2:9]))]=[int(p[9],16),int(p[10],16)]
 elif p[0]=='S':seq[int(p[1])]=int(p[2],16)
 else:cache[int(p[1])]=int(p[2],16)
diffs=0
for k,original in rows.items():
 if k[-1]!=0:continue
 fixed=rows[k[:-1]+(1,)];assert original[1]==fixed[1]
 if k[1]==1 and k[0]!=0x28:
  assert ((fixed[0]>>8)&7)==3
  assert ((original[0]>>8)&7)==(3|(k[2]&4))
  assert (original[0]^fixed[0])==(0x400 if k[2]&4 else 0)
 else:assert original==fixed
 diffs+=original!=fixed
 if k[0]==0x21:assert original==rows[(0x2a,)+k[1:]]
assert seq=={0:0,1:0x80000000,2:0x84000400,3:0x04000400},seq
assert cache=={0:64,1:0},cache
(out/'trace.txt.gz').write_bytes(gzip.compress(trace.encode(),mtime=0))
files=[v/'amve.c',v/'amvecm.c',v/'amcsc.c',v/'amcsc.h',cpu,amstream]
(out/'model.json').write_text(json.dumps(dict(cases=len(rows),changed_pairs=diffs,exact_non_ctrl_write_sequences=True,enable_sequence=seq,cache_interleaving=cache,files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},candidate='candidate.diff is archived only, NOT installed',boundary='Real functions, mocked register array and synthetic selector seeds. Matrix bank routing/pixels/RDMA and live scheduling not simulated. Cache sequence is a possible interleaving, not a measured race.'),indent=2)+'\n')
print('PASS:',len(rows),'white-balance cases;',diffs,'selector bit10 differences only; coefficients identical; GXL/GXLX2 match; enable and cache sequences reproduced')
