#!/usr/bin/env python3
"""Compile the real bounded stage hooks; hardware reads are counted mocks."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,tempfile
PORT=Path(__file__).resolve().parents[1]
AUDIT=Path(os.environ.get('E900_AUDIT_ROOT',PORT.parent/'coreelec-audit'))
HW='drivers/amlogic/media/video_sink/video_hw.c'
OPS='drivers/amlogic/media/common/arch/registers/register_ops.c'
def function(source,name):
 m=re.search(r'^(?:static )?(?:unsigned int|bool|int|void) '+name+r'\([^;]*?\)\s*\{',source,re.M)
 assert m,name
 p=source.index('{',m.start());end=p+1;depth=1
 while depth:
  depth+=(source[end]=='{')-(source[end]=='}');end+=1
 return source[m.start():end]+'\n'
with tempfile.TemporaryDirectory(prefix='e900-stage-hooks-') as directory:
 root=Path(directory)
 for row in json.loads((PORT/'tests/source-fixtures.json').read_text()):
  if row['repo']!='CoreELEC/linux-amlogic':continue
  data=(AUDIT/'sources'/row['path'].replace('/','__')).read_bytes()
  assert hashlib.sha256(data).hexdigest()==row['sha256']
  p=root/row['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 for patch in sorted((PORT/'patches/linux').glob('*.patch')):
  subprocess.run(['git','apply',str(patch)],cwd=root,check=True)
 hw=(root/HW).read_text();ops=(root/OPS).read_text()
 hooks=hw[hw.index('/* E900 stage probes:'):hw.index('\nE900_DEBUG_CHANNEL("video")')]
 assert 'WRITE_VCBUS' not in hooks and 'WR_MPEG' not in hooks
 assert hw.count('e900_stage_input(layer_id, vf, layer, update_mif);')==1
 assert hw.count('e900_stage_output(vpp_misc_set, video1_off_req);')==1
 assert hw.count('e900_stage_init("before");')==1
 assert hw.count('e900_stage_init("after");')==1
 c=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <stdarg.h>
typedef uint32_t u32;typedef uint8_t u8;
#define BUS_MAX 17
#define IO_VC_BUS 4
#define IO_HHI_BUS 2
#define IO_DMC_BUS 14
#define IO_AIU_BUS 8
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define AIU_AIFIFO_CTRL 0
#define AIU_MEM_AIFIFO_MEM_CTL 255
#define CODEC_OPS_START(...) ((void)0)
#define CODEC_OPS_ERROR(...) ((void)0)
#define ARRAY_SIZE(x) (sizeof(x)/sizeof((x)[0]))
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,v) ((x)=(v))
#define VIDTYPE_COMPRESS (1U<<20)
#define VFRAME_FLAG_FAKE_FRAME 0x1
#define module_param_cb(...)
#define MODULE_PARM_DESC(...)
#define VPP_SC_MISC 0x1d19
#define VPP_HSC_START_PHASE_STEP 0x1d13
#define VPP_VSC_START_PHASE_STEP 0x1d08
#define VPP_MATRIX_CTRL 0x1d5f
#define VPP_MISC 0x1d26
#define VPP_FIFO_STATUS 0x1d28
#define VPP_LINE_IN_LENGTH 0x1d01
#define VPP_PIC_IN_HEIGHT 0x1d02
#define VPP_IN_H_V_SIZE 0x1da6
#define VPP_OUT_H_V_SIZE 0x1da5
#define VPP_PREBLEND_VD1_H_START_END 0x1d1a
#define VPP_PREBLEND_VD1_V_START_END 0x1d1b
#define VPP_VD1_PREBLEND (1U<<14)
#define VPP_VD1_POSTBLEND (1U<<10)
#define E900_PB_DIRECT 4
#define E900_PB_CANCEL 6
#define E900_PB_WORD 4
#define E900_PB_SAFE_READ 5
#define E900_PB_READ 7
#define E900_PB_SKIP_LAYOUT 0x01
#define E900_PB_SKIP_NO_FRAME 0x02
#define E900_PB_SKIP_LAYER_OFF 0x04
#define E900_PB_SKIP_COMPRESSED 0x08
#define E900_PB_SKIP_BUS 0x10
#define E900_PB_SKIP_REGISTER_BANK 0x20
#define E900_PB_SKIP_PPS_CONTEXT 0x40
#define VPP_POSTBLEND_VD1_H_START_END 0x1d1c
#define VPP_POSTBLEND_VD1_V_START_END 0x1d1d
struct kernel_param {void *arg;};
struct kernel_param_ops {int (*set)(const char*,const struct kernel_param*);int (*get)(char*,const struct kernel_param*);};
static int param_get_uint(char *b,const struct kernel_param *p){return sprintf(b,"%u",*(unsigned*)p->arg);}
static int kstrtouint(const char *s,unsigned base,unsigned *out){char *e;unsigned long n=strtoul(s,&e,base);if(e==s||(*e&&*e!='\n'))return -EINVAL;if(n>UINT32_MAX)return -ERANGE;*out=n;return 0;}
static unsigned cmpxchg(unsigned *p,unsigned old,unsigned value){unsigned seen=*p;if(seen==old)*p=value;return seen;}
static void e900_debug_event(const char *s,u32 a,u32 b,u32 c,u32 d){(void)s;(void)a;(void)b;(void)c;(void)d;}
/* The standalone 0038 ring is exercised in check-playback-timeline.py. */
static bool e900_playback_direct_selected(u32 reg){(void)reg;return false;}
static bool playback_available, pps_available;
static unsigned playback_taken,hdr_reads_recorded,quiet_layout_mask,pps_reads,skip_reasons;
static bool e900_playback_active(void){return playback_available || pps_available;}
static bool e900_playback_batch_valid(u32 batch){return e900_playback_active()&&batch==1;}
static u32 e900_playback_begin(u32 source,u32 handle,u32 trigger,u32 total){assert(source==5&&total==27);(void)handle;(void)trigger;return playback_available?1:0;}
static bool e900_playback_sample_available(void){return playback_available;}
static bool e900_playback_sample_take(void){playback_taken++;return true;}
static bool e900_playback_pps_available(void){return pps_available;}
static u32 e900_playback_pps_begin(u32 session,u32 pts,u32 frame,u32 total){
 assert(pps_available&&session==7&&pts==9000&&frame==1&&total==12);return 2;
}
static void e900_playback_sample_skipped(u32 session,u32 frame,u32 reasons,u32 type){
 assert(session==7);(void)frame;(void)type;skip_reasons|=reasons;
}
static u32 e900_hdr_recovery_video_session(void){return 7;}
static void e900_playback_note(u32 source,u32 kind,u32 session,u32 batch,u32 handle,u32 reg,u32 value,u32 aux){
 (void)source;(void)kind;(void)session;(void)batch;(void)handle;(void)value;(void)aux;
 if(batch==2){
  static const u32 expected[]={0x1d01,0x1d02,0x1da6,0x1da5,0x1d19,0x1d13,0x1d08,0x1d1a,0x1d1b,0x1d1c,0x1d1d,0x1d26};
  assert(source==5&&kind==7&&session==7&&pps_reads<ARRAY_SIZE(expected));
  assert(reg==expected[pps_reads++]&&value==reg);
  return;
 }
 if(reg==0x3800)hdr_reads_recorded++;
 if(source==5&&kind==7){assert(batch==1);
  if(reg==0x1a6d)quiet_layout_mask|=1;
  if(reg==0x1aa7)quiet_layout_mask|=2;
  if(reg==0x1a63)quiet_layout_mask|=4;
  if(reg==0x1d5f)quiet_layout_mask|=8;
 }
}
/* GEN3 provenance itself executes in check-gen3-rmw-osd.py. */
static void e900_gen3_rmw(u32 reg,int handle,int mode,u32 start,u32 len,u32 hardware,u32 base,u32 result,int source,void*caller){(void)reg;(void)handle;(void)mode;(void)start;(void)len;(void)hardware;(void)base;(void)result;(void)source;(void)caller;}
static unsigned cpu=0x2a,live_reads,shadow_reads,log_lines,hw_writes;
static bool is_meson_gxlx2_cpu(void){return cpu==0x2a;}
static unsigned get_cpu_type(void){return cpu;}
static void e900_debug_output(u32 requested){(void)requested;}
static bool legacy_vpp=true,gxlx2_g12_mif;
struct hw_vd_reg_s {unsigned vd_if0_gen_reg,vd_if0_canvas0,viu_vd_fmt_ctrl,vd_if0_luma_x0,vd_if0_luma_y0,vd_if0_gen_reg2,vd_if0_gen_reg3,vd_if0_luma_fifo_size;};
struct vframe_s {unsigned index,pts,width,height,type,bitdepth,canvas0Addr,compWidth,compHeight,flag;};
struct frame_parameters {bool nocomp;};
struct video_layer_s {struct hw_vd_reg_s vd_mif_reg;struct vframe_s *dispbuf,*vf_ext;bool switch_vf,enabled,vd1_vd2_mux;unsigned disp_canvas[2][2],cur_canvas_id;bool global_output,force_black,disable_video;struct frame_parameters *cur_frame_par;};
static struct video_layer_s vd_layer[2];
static struct {unsigned vpp_off;} video_dev,*cur_dev=&video_dev;
struct chip_register_ops {void (*write)(unsigned,unsigned);int w_cnt,ext_offset;};
static struct chip_register_ops *amports_ops[BUS_MAX];
typedef struct {int value;} atomic_t;
static atomic_t e900_bus_write_drops[BUS_MAX];
static int atomic_read(atomic_t *a){return a->value;}
static void atomic_inc(atomic_t *a){a->value++;}
static bool codec_reg_bus_ready(u32 bus){return bus<BUS_MAX && amports_ops[bus];}
static void fake_write(unsigned reg,unsigned val){(void)reg;(void)val;hw_writes++;}
static unsigned live(unsigned r){assert((r>=0x1a50&&r<=0x1d5f)||r==0x1da5||r==0x1da6||((r==0x3800||r==0x3802||r==0x3804||r==0x3806||r==0x380e)&&playback_available));live_reads++;return r;}
static unsigned shadow(unsigned r){shadow_reads++;return r+1;}
#define READ_VCBUS_REG(r) live(r)
#define VSYNC_RD_MPEG_REG(r) shadow(r)
static void record(const char *fmt,...) __attribute__((format(printf,1,2)));
static void record(const char *fmt,...){char b[1024];va_list a;va_start(a,fmt);vsnprintf(b,sizeof b,fmt,a);va_end(a);assert(strstr(b,"e900-stage"));log_lines++;}
#define pr_info(...) record(__VA_ARGS__)
'''
 c+=function(ops,'codec_reg_bus_dropped_writes')+function(ops,'codec_reg_write')+hooks+r'''
int main(void){
 struct kernel_param p={&gxlx2_stage_samples};char b[32];
 struct chip_register_ops valid={fake_write,0,0};
 struct vframe_s vf={.index=1,.pts=9000,.width=1280,.height=720,.bitdepth=8,.canvas0Addr=0x123};
 struct video_layer_s *l=&vd_layer[0];
 l->dispbuf=&vf;l->enabled=true;
 l->vd_mif_reg=(struct hw_vd_reg_s){.vd_if0_gen_reg=0x1a50,.vd_if0_canvas0=0x1a51,.viu_vd_fmt_ctrl=0x1a68,.vd_if0_luma_x0=0x1a53,.vd_if0_luma_y0=0x1a55,.vd_if0_gen_reg2=0x1a6d,.vd_if0_gen_reg3=0x1aa7,.vd_if0_luma_fifo_size=0x1a63};
 assert(!gxlx2_stage_samples&&!e900_stage_input_left);
 e900_stage_output(0,false);e900_stage_input(0,&vf,l,true);assert(!live_reads&&!log_lines);
 /* New ring can wait across Stop without unbounded skipped logs or reads. */
 playback_available=true;l->enabled=false;
 for(unsigned i=0;i<100;i++)e900_stage_output(0,false);
 assert(!live_reads&&!log_lines&&!playback_taken);
 playback_available=false;l->enabled=true;
 assert(e900_stage_sample_ops.set("9",&p)==-ERANGE);
 assert(e900_stage_sample_ops.set("bad",&p)==-EINVAL);
 assert(!gxlx2_stage_samples);
 codec_reg_write(IO_VC_BUS,0x1d19,7);assert(codec_reg_bus_dropped_writes(IO_VC_BUS)==1&&!hw_writes);
 assert(!codec_reg_bus_dropped_writes(BUS_MAX));
 cpu=0x21;codec_reg_write(IO_VC_BUS,0x1d19,7);assert(!codec_reg_bus_dropped_writes(IO_VC_BUS));
 assert(!e900_stage_sample_ops.set("8",&p));e900_stage_input(0,&vf,l,true);e900_stage_output(0,false);assert(!live_reads&&!log_lines);
 cpu=0x2a;e900_stage_init("before");assert(log_lines==1&&!live_reads);
 /* Unpublished callback: never perform hardware readback. */
 e900_stage_output(0,false);assert(!live_reads);
 amports_ops[IO_VC_BUS]=&valid;
 codec_reg_write(IO_VC_BUS,0x1d19,7);assert(hw_writes==1&&valid.w_cnt==1&&codec_reg_bus_dropped_writes(IO_VC_BUS)==1);
 for(unsigned reason=0;reason<8;reason++){
  assert(!e900_stage_sample_ops.set("1",&p));
  legacy_vpp=reason!=0;gxlx2_g12_mif=reason==1;l->vd1_vd2_mux=reason==2;
  l->enabled=reason!=3;l->dispbuf=reason==4?NULL:&vf;vf.type=reason==5?VIDTYPE_COMPRESS:0;
  l->vd_mif_reg.vd_if0_gen_reg=reason==6?0x3200:0x1a50;cur_dev->vpp_off=reason==7?1:0;
  e900_stage_output(0,false);assert(!live_reads&&!gxlx2_stage_samples);
 }
 legacy_vpp=true;gxlx2_g12_mif=false;l->vd1_vd2_mux=false;l->enabled=true;l->dispbuf=&vf;vf.type=0;cur_dev->vpp_off=0;
 assert(!e900_stage_sample_ops.set("8",&p));
 for(unsigned i=0;i<12;i++){e900_stage_input(0,&vf,l,true);e900_stage_output(0x1234,false);}
 assert(!gxlx2_stage_samples&&!e900_stage_input_left);
 assert(live_reads==16*8 && shadow_reads==6*8 && hw_writes==1);
 assert(e900_stage_sample_ops.get(b,&p)>0&&!strcmp(b,"0"));
 assert(!e900_stage_sample_ops.set("8",&p));assert(!e900_stage_sample_ops.set("0",&p));
 e900_stage_output(0,false);e900_stage_input(0,&vf,l,true);assert(live_reads==16*8);
 assert(!hdr_reads_recorded&&!quiet_layout_mask);
 unsigned quiet_before=log_lines;playback_available=true;e900_stage_output(0,false);
 assert(log_lines==quiet_before);
 assert(playback_taken==1 && hdr_reads_recorded==1 && live_reads==16*8+27 && quiet_layout_mask==15);
 /* The quiet uncompressed window can be exhausted before compressed 4K. */
 struct frame_parameters parameters={0};
 playback_available=false;pps_available=true;
 l->cur_frame_par=&parameters;l->global_output=true;
 vf.type=VIDTYPE_COMPRESS;vf.compWidth=1920;vf.compHeight=1080;
 e900_stage_output(VPP_VD1_POSTBLEND,false);
 assert(!pps_reads&&live_reads==16*8+27);
 vf.compWidth=3840;vf.compHeight=2160;
 for(unsigned guard=0;guard<11;guard++){
  l->global_output=guard!=1;l->force_black=guard==2;l->disable_video=guard==3;
  l->cur_frame_par=guard==4?NULL:&parameters;parameters.nocomp=guard==5;
  vf.flag=guard==6?VFRAME_FLAG_FAKE_FRAME:0;
  amports_ops[IO_VC_BUS]=guard==8?NULL:&valid;
  cur_dev->vpp_off=guard==9?1:0;l->enabled=guard!=10;
  e900_stage_output(guard==7?0:VPP_VD1_POSTBLEND,guard==0);
  assert(!pps_reads&&live_reads==16*8+27);
 }
 assert(skip_reasons&E900_PB_SKIP_PPS_CONTEXT);
 l->enabled=true;
 e900_stage_output(VPP_VD1_POSTBLEND,false);
 assert(pps_reads==12&&live_reads==16*8+27+12&&log_lines==quiet_before);

 return 0;
}
'''
 source=root/'test.c';source.write_text(c)
 subprocess.run([shutil.which('clang') or 'cc','-std=gnu99','-Wall','-Wextra','-Werror',str(source),'-o',str(root/'test')],check=True)
 subprocess.run([str(root/'test')],check=True)
print('PASS: all patches apply; real stage hooks are default-off, bounded and read-only; absent buses/other CPUs/inactive or unsupported video cause no hardware reads')
print('PASS: lost-write accounting preserves dispatch and other CPUs; this is a host test, ARM build and hardware localization remain pending')
