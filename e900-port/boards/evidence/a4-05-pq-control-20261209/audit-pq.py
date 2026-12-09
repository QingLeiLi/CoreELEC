#!/usr/bin/env python3
"""Reproduce real legacy PQ filter mismatch and test an UNSELECTED candidate.
Usage: audit-pq.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import difflib,gzip,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'model.json').unlink(missing_ok=True)
v=root/'drivers/amlogic/media/enhancement/amvecm';ve=(v/'amve.c').read_text();pq=(v/'amvecm.c').read_text()
def function(text,signature):
 masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:re.sub(r'[^\n]',' ',m[0]),text,flags=re.S)
 start=masked.index(signature);end=masked.index('{',start)+1;depth=1
 while depth:
  depth+=(masked[end]=='{')-(masked[end]=='}');end+=1
 return text[start:end]
old=function(ve,'unsigned int skip_pq_ctrl_load(')
a=old.index('\tif (!cfg.vadj1_en)');b=old.index('\n\tif (!cfg.vd1_ctrst_en)',a)
new=old[:a]+'''\t/* Legacy VADJ1/2 share CTRL; protect both enable bits together. */
	if (!meson_vpp_has_g12a_layout() && p->addr == VPP_VADJ_CTRL) {
		if (!cfg.vadj1_en)
			ret |= 1 << 0;
		if (!cfg.vadj2_en)
			ret |= 1 << 2;
		return ret;
	}
	if (!cfg.vadj1_en && meson_vpp_has_g12a_layout() &&
	    p->addr == VPP_VADJ1_MISC) {
		ret |= 1 << 0;
		return ret;
	}
'''+old[b:]
a=new.index('\tif (!cfg.vadj2_en) {');b=new.index('\n\tif (!cfg.post_ctrst_en)',a)
new=new[:a]+'''\tif (!cfg.vadj2_en && meson_vpp_has_g12a_layout() &&
	    p->addr == VPP_VADJ2_MISC) {
		ret |= 1 << 0;
		return ret;
	}
'''+new[b:]
assert ve.count(old)==1
(out/'candidate.diff').write_text(''.join(difflib.unified_diff(ve.splitlines(True),ve.replace(old,new).splitlines(True),fromfile='a/drivers/amlogic/media/enhancement/amvecm/amve.c',tofile='b/drivers/amlogic/media/enhancement/amvecm/amve.c')))
cpu=root/'include/linux/amlogic/cpu_version.h';amvecm_h=root/'include/linux/amlogic/media/amvecm/amvecm.h';defs='\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))
source='''#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8;typedef uint32_t u32;typedef int16_t s16;
#define BIT(x) (1U<<(x))
'''+defs+'\n'
for name in ['arch/vpp_regs.h','arch/ve_regs.h','arch/cm_regs.h']:source+='#include '+json.dumps(str(v/name))+'\n'
source+=re.search(r'struct pq_ctrl_s\s*\{.*?\};',(v/'amve.h').read_text(),re.S)[0]+'\n'
source+=re.search(r'enum dv_pq_ctl_e\s*\{.*?\};',amvecm_h.read_text(),re.S)[0]+'\n'
source+='''
struct vframe_s;
struct am_reg_s {u32 type,addr,mask,val;};
struct pq_ctrl_s pq_cfg,dv_cfg_bypass;int dv_pq_bypass,cpu_id,dnlp_en,cm_en,gamma_en,lc_en;
u32 regs[65536],vecm_latch_flag;
struct {u32 vadj1_en,vadj2_en;} vdj_mode_s;
s16 saturation_ma,saturation_mb,saturation_ma_shift,saturation_mb_shift;
int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}
int is_meson_tl1_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TL1;}
int is_meson_tm2_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TM2;}
void wr(u32 r,u32 v){regs[r]=v;}
void bits(u32 r,u32 v,unsigned s,unsigned n){u32 mask=((1U<<n)-1)<<s;wr(r,(regs[r]&~mask)|((v<<s)&mask));}
#define VSYNC_WRITE_VPP_REG(r,v) wr(r,v)
#define VSYNC_WRITE_VPP_REG_BITS(r,v,s,n) bits(r,v,s,n)
#define READ_VPP_REG_BITS(r,s,n) ((regs[r]>>(s))&((1U<<(n))-1))
#define pr_amve_dbg(...) ((void)0)
#define pr_amvecm_dbg(...) ((void)0)
void ve_enable_dnlp(void){} void ve_disable_dnlp(void){} void amcm_enable(void){} void amcm_disable(void){}
void amvecm_wb_enable(int x){} void lc_disable(void){}
'''
source+=re.search(r'^#define FLAG_VADJ_EN[^\n]+',amvecm_h.read_text(),re.M)[0]+'\n'
source+=function(ve,'int vpp_pq_ctrl_config(')+'\n'+function(ve,'int dv_pq_ctl(')+'\n'
source+=old.replace('skip_pq_ctrl_load(','baseline_filter(',1)+'\n'+new.replace('skip_pq_ctrl_load(','candidate_filter(',1)+'\n'
source+=function(pq,'void amvecm_vadj_latch_process(')+'\n'+function(pq,'void vpp_vd_adj1_saturation_hue(')+'\n'
source+='''
int main(void){int c,a,b,mode,addr;u32 targets[]={VPP_VADJ_CTRL,VPP_VADJ1_Y,VPP_VADJ2_Y,VPP_VADJ1_MISC,VPP_VADJ2_MISC,VPP_VE_ENABLE_CTRL,VPP_VD1_RGB_CTRST,0xffff};
for(c=0;c<128;c++)for(a=0;a<2;a++)for(b=0;b<2;b++)for(mode=0;mode<3;mode++)for(addr=0;addr<8;addr++){
struct am_reg_s p={0};u32 before,after;cpu_id=c;memset(&pq_cfg,0,sizeof(pq_cfg));memset(&dv_cfg_bypass,0,sizeof(dv_cfg_bypass));pq_cfg.vadj1_en=a;pq_cfg.vadj2_en=b;dv_pq_bypass=mode;p.addr=targets[addr];before=baseline_filter(&p);after=candidate_filter(&p);
printf("F %x %d %d %d %x %x %x\\n",c,a,b,mode,p.addr,before,after);
}
cpu_id=0x2a;pq_cfg.vadj1_en=0;pq_cfg.vadj2_en=0;memset(&dv_cfg_bypass,0,sizeof(dv_cfg_bypass));
vpp_pq_ctrl_config(pq_cfg);printf("S 0 %x\\n",regs[VPP_VADJ_CTRL]);
vpp_vd_adj1_saturation_hue(0,0,NULL);printf("S 1 %x\\n",regs[VPP_VADJ_CTRL]);
vdj_mode_s.vadj1_en=0;vdj_mode_s.vadj2_en=0;vecm_latch_flag|=FLAG_VADJ_EN;amvecm_vadj_latch_process();printf("S 2 %x\\n",regs[VPP_VADJ_CTRL]);
vpp_vd_adj1_saturation_hue(0,0,NULL);printf("S 3 %x\\n",regs[VPP_VADJ_CTRL]);
pq_cfg.vadj1_en=1;pq_cfg.vadj2_en=1;dv_pq_ctl(DV_PQ_BYPASS);printf("D 0 %x %d\\n",regs[VPP_VADJ_CTRL],dv_pq_bypass);
dv_pq_ctl(DV_PQ_CERT);printf("D 1 %x %d\\n",regs[VPP_VADJ_CTRL],dv_pq_bypass);
dv_pq_ctl(DV_PQ_REC);printf("D 2 %x %d\\n",regs[VPP_VADJ_CTRL],dv_pq_bypass);
return 0;}
'''
(out/'actual-pq.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-pq-filter-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-fno-strict-overflow','-Wall','-Werror',str(out/'actual-pq.c'),'-o',str(exe)],check=True);trace=subprocess.check_output([str(exe)],text=True)
rows=[];stages={};dv={};differences=0
for line in trace.splitlines():
 p=line.split()
 if p[0]=='F':
  c,a,b,mode,addr,oldmask,newmask=int(p[1],16),int(p[2]),int(p[3]),int(p[4]),int(p[5],16),int(p[6],16),int(p[7],16)
  new_layout=c>=0x28 and c!=0x2a;ea=0 if mode==1 else a;eb=0 if mode in [1,2] else b
  if not new_layout and addr==0x1d40:assert newmask==((0 if ea else 1)|(0 if eb else 4))
  elif not new_layout and addr==0x1d44:assert newmask==0
  else:assert oldmask==newmask,(c,a,b,mode,addr,oldmask,newmask)
  differences+=oldmask!=newmask;rows.append([c,a,b,mode,addr,oldmask,newmask])
 elif p[0]=='S':stages[int(p[1])]=int(p[2],16)
 else:dv[int(p[1])]=[int(p[2],16),int(p[3])]
assert stages=={0:0,1:1,2:0,3:1},stages
assert dv=={0:[1,2],1:[0,1],2:[5,0]},dv
assert any(r[0]==0x2a and r[1:5]==[0,0,0,0x1d40] and r[5:]==[1,5] for r in rows)
(out/'trace.txt.gz').write_bytes(gzip.compress(trace.encode(),mtime=0))
files=[v/'amve.c',v/'amvecm.c',v/'amve.h',cpu,amvecm_h]
(out/'model.json').write_text(json.dumps(dict(filter_cases=len(rows),changed_cases=differences,enable_sequence=stages,dv_sequence=dv,files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},candidate='candidate.diff is NOT in patches/linux and NOT selected by installer',boundary='Actual functions; PQ child modules and register MMIO mocked. Candidate filter only, no full amcm/RDMA execution. Sequence demonstrates competing explicit writers, not a current-device observation.'),indent=2)+'\n')
print('PASS:',len(rows),'filter cases;',differences,'expected legacy CTRL/Y differences; explicit enable override and DV restore sequences reproduced; candidate NOT selected')
