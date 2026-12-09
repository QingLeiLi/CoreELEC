#!/usr/bin/env python3
"""Execute real speed-check/config functions with synthetic timing and VPU clock.
Usage: audit-speed.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import gzip,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
for n in ['trace.txt.gz','model.json']:(out/n).unlink(missing_ok=True)
p=root/'drivers/amlogic/media/video_sink/vpp.c';text=p.read_text()
def function(signature):
 start=text.index(signature);end=text.index('{',start)+1;depth=1
 while depth:
  depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]
paths=[root/'include/linux/amlogic/cpu_version.h',root/'include/linux/amlogic/media/video_sink/video.h',root/'include/linux/amlogic/media/video_sink/vpp.h',root/'include/linux/amlogic/media/vfm/vframe.h']
old_cpu=root/'include/linux/amlogic/media/old_cpu_version.h'
macros=re.findall(r'^#define MESON_CPU_MAJOR_ID_(?:M6|M8)\s+[^\n]+',old_cpu.read_text(),re.M)
for f in paths:
 for line in f.read_text().splitlines():
  if re.match(r'#define (MESON_CPU_MAJOR_ID_|VPP_|VIDTYPE_|SPEED_CHECK_|MAX_VSKIP_COUNT)',line) and not line.rstrip().endswith('\\'):macros.append(line)
source='''#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
typedef uint32_t u32;typedef int32_t s32;typedef uint64_t u64;
#define BIT(x) (1U<<(x))
'''+ '\n'.join(macros)+'\n'
priv=root/'drivers/amlogic/media/video_sink/video_priv.h'
source+=re.search(r'#define IS_DI_POST\(vftype\).*?(?=\n#define)',priv.read_text(),re.S)[0]+'\n'
source+=re.search(r'#define VPP_SPEED_FACTOR[^\n]+',text)[0]+'\n'
source+=re.search(r'enum vframe_source_type_e\s*\{.*?\};',paths[3].read_text(),re.S)[0]+'\n'
source+='''
struct vpp_frame_par_s {u32 vscale_skip_count,hscale_skip_count,clk_in_pps;int VPP_hsc_endp,VPP_hsc_startp,nocomp;};
struct vinfo_s {u32 sync_duration_den,sync_duration_num,vtotal,htotal,width,height,field_height;};
struct vframe_s {u32 type,source_type;};
static int cpu_id;static u32 clock_hz;
u32 bypass_ratio=205,force_vskip_cnt,min_skip_ratio=1250,max_proc_height=2160;
u32 cur_vf_type,cur_proc_height,cur_freq_ratio,cur_skip_ratio;
int get_cpu_type(void){return cpu_id;}
int is_meson_mtvd_cpu(void){return 0;}
int is_meson_txlx_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXLX;}
int is_meson_txl_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXL;}
int is_meson_gxbb_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXBB;}
int is_meson_gxl_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXL;}
int is_meson_gxm_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXM;}
u32 get_vpu_clk(void){return clock_hz;}
u64 div_u64(u64 n,u32 d){return n/d;}
#define READ_VCBUS_REG(r) 0U
#define amlog_mask(...) ((void)0)
'''+function('static int vpp_process_speed_check(')+'\n'+function('void vpp_bypass_ratio_config(')+'\n'
source+='''
int main(void){int config,dims,mode,fmt,di,clock,skip,src,force;
int inputs[3][2]={{1920,1080},{1280,720},{3840,2160}};
/* width,height,field_height,htotal,vtotal,fps */
int outputs[5][6]={{1920,1080,1080,2200,1125,60},{1280,720,720,1650,750,60},{720,576,576,864,625,50},{3840,2160,2160,4400,2250,60},{1920,1080,540,2640,1125,50}};
u32 clocks[3]={166000000,250000000,666000000};int forces[3]={0,1,255};
for(config=0;config<3;config++)for(dims=0;dims<3;dims++)for(mode=0;mode<5;mode++)for(fmt=0;fmt<2;fmt++)for(di=0;di<3;di++)for(clock=0;clock<3;clock++)for(skip=0;skip<3;skip++)for(src=0;src<2;src++)for(force=0;force<3;force++){
struct vinfo_s vi={0};struct vframe_s vf={0};struct vpp_frame_par_s f={0};int ret;
cpu_id=config==0?0x21:0x2a;vpp_bypass_ratio_config();if(config==2)bypass_ratio=125;
clock_hz=clocks[clock];force_vskip_cnt=forces[force];cur_skip_ratio=0;
vi.width=outputs[mode][0];vi.height=outputs[mode][1];vi.field_height=outputs[mode][2];vi.htotal=outputs[mode][3];vi.vtotal=outputs[mode][4];vi.sync_duration_num=outputs[mode][5];vi.sync_duration_den=1;
f.vscale_skip_count=skip;f.VPP_hsc_endp=vi.width-1;
vf.type=(fmt?VIDTYPE_VIU_422:0)|(di==1?VIDTYPE_PRE_INTERLACE:di==2?(VIDTYPE_PRE_INTERLACE|VIDTYPE_DI_PW):0);vf.source_type=src?VFRAME_SOURCE_TYPE_TUNER:VFRAME_SOURCE_TYPE_OTHERS;
ret=vpp_process_speed_check(0,inputs[dims][0],inputs[dims][1]/(skip+1),vi.field_height,vi.field_height,1800,1400,&f,&vi,&vf,VPP_FLAG_FROM_TOGGLE_FRAME);
printf("%d %d %d %d %d %d %d %d %d %u %d %u\\n",config,dims,mode,fmt,di,clock,skip,src,force,bypass_ratio,ret,f.clk_in_pps);
}return 0;}
'''
(out/'actual-speed.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-speed-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-speed.c'),'-o',str(exe)],check=True)
 trace=subprocess.check_output([str(exe)],text=True)
rows={}
for l in trace.splitlines():
 values=list(map(int,l.split()));rows[tuple(values[:9])]=values[9:]
diff=[];compared=0
for k,v in rows.items():
 if k[0]!=0:continue
 native=rows[(1,)+k[1:]];same_ratio=rows[(2,)+k[1:]]
 assert v==same_ratio,(k,v,same_ratio)
 compared+=1
 if v[1]!=native[1]:
  # A ratio-only change must be inside 422; normal 420 ignores this parameter.
  assert k[3]==1 and v[1]==2 and native[1]==0,(k,v,native)
  diff.append(dict(inputs=k[1:],gxl=v,gxlx2=native))
assert diff,'Matrix did not exercise the decision boundary'
# Full-size 1080 to 1080p60, no skip, no forced skip: ratio cannot change result.
assert all(rows[(0,0,0,fmt,di,clk,0,src,0)][1]==rows[(1,0,0,fmt,di,clk,0,src,0)][1] for fmt in [0,1] for di in [0,1,2] for clk in range(3) for src in [0,1])
(out/'trace.txt.gz').write_bytes(gzip.compress(trace.encode(),mtime=0))
(out/'model.json').write_text(json.dumps(dict(rows=len(rows),paired_inputs=compared,changed_decisions=len(diff),differences=diff,columns=['config','input_dimensions','output_mode','format_422','di_mode','clock_index','vskip','tuner','force_index','bypass_ratio','result','clk_in_pps'],config=['GXL native125','GXLX2 native205','GXLX2 counterfactual125'],input_dimensions=[[1920,1080],[1280,720],[3840,2160]],di_mode=['normal','DI post direct','DI post-write'],outputs=['1080p60','720p60','576p50','2160p60','1080i50'],clocks=[166000000,250000000,666000000],force=[0,1,255],files={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [p,priv,old_cpu]+paths},boundary='One real speed-check invocation per synthetic tuple; caller loop, scaler/DI clock hardware and pixel output not executed.'),indent=2)+'\n')
print('PASS:',len(rows),'calls;',compared,'paired inputs; same ratio CPU results identical;',len(diff),'native ratio decision changes, all 422 VSKIP->DONE')
