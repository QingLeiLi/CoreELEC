#!/usr/bin/env python3
"""Actual PPS config/control blocks, mocked MMIO; not a pixel/hardware test.
Usage: audit-pps.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIR
"""
import gzip,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'trace.txt.gz').unlink(missing_ok=True)
(out/'model.json').unlink(missing_ok=True)
p=root/'drivers/amlogic/media/video_sink/video_hw.c';hw=p.read_text()
def function(text,signature):
 start=text.index(signature);pos=text.index('{',start)+1;depth=1
 while depth:
  depth+=(text[pos]=='{')-(text[pos]=='}');pos+=1
 return text[start:pos]
config=function(hw,'s32 config_vd_pps(');dvel=function(hw,'s32 config_dvel_pps(')
blocks=[]
for name in ['vd1_scaler_setting','vd2_scaler_setting']:
 body=function(hw,'static void '+name+'(')
 a=body.index('\tif (setting->sc_top_enable)');b=body.index('\n\t/* horitontal filter settings */',a)
 blocks.append(body[a:b])
cpu=root/'include/linux/amlogic/cpu_version.h';header=root/'include/linux/amlogic/media/video_sink/video.h'
defs='\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))
defs+='\n'+'\n'.join(l for l in header.read_text().splitlines() if l.startswith('#define VPP_') and not l.rstrip().endswith('\\'))
head='''#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t u32; typedef int32_t s32;
#define BIT(x) (1U<<(x))
'''+defs+'\n#include '+json.dumps(str(root/'include/linux/amlogic/media/registers/regs/vpp_regs.h'))+'\n'+'''
struct vppfilter_mode_s {u32 vpp_hsc_start_phase_step,vpp_hf_start_phase_step,vpp_vsc_start_phase_step;int vpp_pre_vsc_en,vpp_pre_hsc_en;int vpp_horz_coeff[2],vpp_vert_coeff[2];};
struct vpp_frame_par_s {struct vppfilter_mode_s vpp_filter;int video_input_w,video_input_h,supsc0_hori_ratio,supsc0_vert_ratio;int VPP_hsc_endp,VPP_hsc_startp,VPP_vsc_endp,VPP_vsc_startp;};
struct video_layer_s {struct vpp_frame_par_s *cur_frame_par;int layer_id,misc_reg_offt,bypass_pps;};
struct scaler_setting_s {struct vpp_frame_par_s *frame_par;int support,id,misc_reg_offt;bool sc_top_enable,sc_h_enable,sc_v_enable,last_line_fix;int vinfo_width,vinfo_height;};
struct vinfo_s {int width,height;};
struct {int pps_support;} glayer_info[2];
struct video_layer_s vd_layer[2];
int cpu_id;
int cpu_after_eq(int id){return cpu_id>=id;}
int pre_hscaler_ntap_enable[2],hscaler_8tap_enable[2];
int has_pre_hscaler_ntap(int id){return 0;}
u32 reg_value,reg_addr;int write_kind;
void wr(u32 r,u32 v){reg_addr=r;reg_value=v;write_kind=1;}
void bits(u32 r,u32 v,unsigned s,unsigned w){u32 mask=((1U<<w)-1U)<<s;reg_addr=r;reg_value=(reg_value&~mask)|((v<<s)&mask);write_kind=2;}
#define VSYNC_WR_MPEG_REG(r,v) wr(r,v)
#define VSYNC_WR_MPEG_REG_BITS(r,v,s,w) bits(r,v,s,w)
'''
source=head+config+'\n'+dvel
for i,block in enumerate(blocks):
 source+='\nvoid control'+str(i)+'(struct scaler_setting_s *setting){u32 misc_off=setting->misc_reg_offt;struct vppfilter_mode_s *vpp_filter=&setting->frame_par->vpp_filter;'+block+'}\n'
source+='''
int main(void){int dims,pre,step,layer,mode,old,cpu;
struct vinfo_s info={1920,1080};
for(cpu=0;cpu<128;cpu++)for(layer=0;layer<2;layer++)for(mode=0;mode<2;mode++)for(dims=0;dims<2;dims++)for(pre=0;pre<4;pre++)for(old=0;old<2;old++){
struct vpp_frame_par_s f={0};struct video_layer_s l={0};struct scaler_setting_s s={0};
f.video_input_w=dims?1280:1920;f.video_input_h=dims?720:1080;f.VPP_hsc_endp=1919;f.VPP_vsc_endp=1079;
f.vpp_filter.vpp_hsc_start_phase_step=f.vpp_filter.vpp_hf_start_phase_step=f.vpp_filter.vpp_vsc_start_phase_step=0x1000000;
f.vpp_filter.vpp_pre_hsc_en=pre&1;f.vpp_filter.vpp_pre_vsc_en=(pre>>1)&1;
f.vpp_filter.vpp_horz_coeff[0]=4;f.vpp_filter.vpp_vert_coeff[0]=4;
l.cur_frame_par=&f;l.layer_id=layer;glayer_info[0].pps_support=1;glayer_info[1].pps_support=0;
cpu_id=cpu;reg_value=old?VPP_PPS_LAST_LINE_FIX:0;
for(step=0;step<3;step++){
l.bypass_pps=(step==1);
if(mode)config_dvel_pps(&l,&s,&info);else config_vd_pps(&l,&s,&info);
write_kind=0;reg_addr=0;
/* Real vd_scaler_setting support gate; child calls here cover only SC_MISC. */
if(s.support){if(layer==0)control0(&s);else control1(&s);}
printf("%x %d %d %d %d %d %d %d %d %d %x %x\\n",cpu,layer,mode,dims,pre,old,step,s.support,s.last_line_fix,write_kind,reg_addr,reg_value);
}}
return 0;}
'''
(out/'actual-pps.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-pps-control-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-pps.c'),'-o',str(exe)],check=True)
 trace=subprocess.check_output([str(exe)],text=True)
rows={}
for l in trace.splitlines():
 p=l.split();key=(int(p[0],16),)+tuple(map(int,p[1:7]));rows[key]=tuple(map(int,p[7:10]))+(int(p[10],16),int(p[11],16))
# Default legacy VD2 / dvel support remains false despite the assigned flag.
assert all(v[2]==0 for k,v in rows.items() if k[1]==1 or k[2]==1)
compared=0
for k,v in rows.items():
 if k[0]!=0x21 or k[1]!=0 or k[2]!=0:continue
 other=rows[(0x2a,)+k[1:]];assert v[0]==other[0] and v[2:4]==other[2:4]
 assert (v[4]^other[4]) & ~0x1000000 == 0
 if v[2]==1:assert (v[4]^other[4])==0x1000000
 compared+=1
for check_cpu in [0x21,0x2a]:
 first=rows[(check_cpu,0,0,0,0,0,0)];off=rows[(check_cpu,0,0,0,0,0,1)];again=rows[(check_cpu,0,0,0,0,0,2)]
 assert first[2]==again[2]==1 and off[2]==2
 assert first[4]==again[4] and off[4]==(first[4]&~0x10000)
(out/'trace.txt.gz').write_bytes(gzip.compress(trace.encode(),mtime=0))
files=[root/'drivers/amlogic/media/video_sink/video_hw.c',header,cpu,root/'include/linux/amlogic/media/registers/regs/vpp_regs.h']
(out/'model.json').write_text(json.dumps(dict(rows=len(rows),gxl_gxlx2_pairs=compared,columns=['cpu_hex','layer','dvel','dimensions','pre_flags','initial_bit24','step','support','last_line_fix','write_kind','register_hex','result_hex'],steps=['normal','bypass-request','normal'],files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},boundary='Synthetic PPS fields; actual config and SC_MISC blocks, no coefficients/phase/pixel/RDMA simulation. Legacy support modeled as VD1=1 VD2=0.'),indent=2)+'\n')
print('PASS:',len(rows),'software stages;',compared,'GXL/GXLX2 pairs, SC_MISC difference confined to bit24; unsupported VD2/dvel submits nothing')
