#!/usr/bin/env python3
"""Compare actual RGB/YUV sysfs writers and auto-background, no hardware.
Usage: audit-background.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import gzip,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
for name in ['trace.txt.gz','model.json']:(out/name).unlink(missing_ok=True)
vp=root/'drivers/amlogic/media/video_sink/video.c';hp=root/'drivers/amlogic/media/video_sink/video_hw.c';video=vp.read_text();hw=hp.read_text()
def function(text,signature):
 start=text.index(signature);end=text.index('{',start)+1;depth=1
 while depth:
  depth+=(text[end]=='{')-(text[end]=='}');end+=1
 return text[start:end]
cpu=root/'include/linux/amlogic/cpu_version.h';defs='\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))
registers=[root/'include/linux/amlogic/media/registers/regs/vpp_regs.h',root/'include/linux/amlogic/media/registers/regs/viu_regs.h']
source='''#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdarg.h>
#include <sys/types.h>
typedef uint32_t u32;
struct class {int unused;};struct class_attribute {int unused;};
#define DEBUG_TMP 0
#define EINVAL 22
#define DEBUG_FLAG_BASIC_INFO 1
#define VIDEO_AUTO_POST_BLEND_DUMMY (1U<<24)
'''+defs+'\n'+'\n'.join('#include '+json.dumps(str(p)) for p in registers)+'\n'+'''
static int cpu_id,legacy_vpp,dolby_on,debug_flag;
static u32 test_screen,rgb_screen,dataconv,osd_cfg;
struct {int enabled;u32 video_en_bg_color,video_dis_bg_color;} vd_layer[2];
static u32 last_addr,last_value;static int writes,last_kind;
int get_cpu_type(void){return cpu_id;}
int cpu_after_eq(int id){return cpu_id>=id;}
int is_meson_gxm_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXM;}
int is_meson_gxtvbb_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXTVBB;}
int is_dolby_vision_enable(void){return dolby_on;}
int is_dolby_vision_stb_mode(void){return dolby_on;}
int kstrtoint(const char *s,int base,void *p){char *end;long v=strtol(s,&end,base);if(end==s||*end||v<0||v>0x7fffffff)return -EINVAL;*(u32*)p=v;return 0;}
void pr_info(const char *fmt,...){(void)fmt;}
u32 read_reg(u32 r){return r==0x1d94?dataconv:osd_cfg;}
void wr(int kind,u32 r,u32 v){last_addr=r;last_value=v;last_kind=kind;writes++;}
#define READ_VCBUS_REG(r) read_reg(r)
#define WRITE_VCBUS_REG(r,v) wr(1,r,v)
#define VSYNC_WR_MPEG_REG(r,v) wr(2,r,v)
void clear_writes(void){writes=0;last_addr=last_value=last_kind=0;}
'''
source+=video[video.index('#define SCALE '):video.index('static ssize_t video_test_screen_store(')]
source+='\n'+function(video,'static ssize_t video_test_screen_store(')+'\n'+function(video,'static ssize_t video_rgb_screen_store(')+'\n'+function(hw,'static void post_blend_dummy_data_update(')
source+='''
int main(void){int c,l,color,conv,stage;int cpus[]={0x20,0x21,0x22,0x23,0x24,0x28,0x2a};
u32 colors[]={0,0xffffff,0xff0000,0x00ff00,0x0000ff,0x808080,0x101010,0xebebeb};u32 conversions[]={0,0x800,0x2000};char buf[32];
for(c=0;c<7;c++)for(l=0;l<2;l++)for(color=0;color<8;color++)for(conv=0;conv<3;conv++){
u32 yuv=rgb2yuv(colors[color]);cpu_id=cpus[c];legacy_vpp=l;dataconv=conversions[conv];osd_cfg=0x80;dolby_on=0;
for(stage=0;stage<5;stage++){
clear_writes();
if(stage==0){snprintf(buf,sizeof(buf),"0x%x",yuv);video_test_screen_store(NULL,NULL,buf,1);}
else if(stage==1){snprintf(buf,sizeof(buf),"0x%x",colors[color]);video_rgb_screen_store(NULL,NULL,buf,1);}
else {vd_layer[0].enabled=stage!=4;vd_layer[0].video_en_bg_color=yuv|(stage==2?0:VIDEO_AUTO_POST_BLEND_DUMMY);vd_layer[0].video_dis_bg_color=0x108080|VIDEO_AUTO_POST_BLEND_DUMMY;post_blend_dummy_data_update();}
printf("%x %d %d %x %d %x %x %d %d %x %x\\n",cpu_id,l,color,dataconv,stage,colors[color],yuv,writes,last_kind,last_addr,last_value);
}}
return 0;}
'''
(out/'actual-background.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-background-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-background.c'),'-o',str(exe)],check=True)
 trace=subprocess.check_output([str(exe)],text=True)
rows={}
for line in trace.splitlines():
 p=line.split();key=(int(p[0],16),int(p[1]),int(p[2]),int(p[3],16),int(p[4]));rows[key]=[int(p[5],16),int(p[6],16),int(p[7]),int(p[8]),int(p[9],16),int(p[10],16)]
examples=[]
for color in range(8):
 for conv in [0,0x800,0x2000]:
  yuv=rows[(0x2a,1,color,conv,0)][1];expected=((yuv>>16)&255)<<20|((yuv>>8)&255)<<10|(yuv&255)
  test=rows[(0x2a,1,color,conv,0)];rgb=rows[(0x2a,1,color,conv,1)];off=rows[(0x2a,1,color,conv,2)];on=rows[(0x2a,1,color,conv,3)]
  assert test[2:]==[1,1,0x1d69,yuv] and rgb[2:]==[1,1,0x1d69,expected]
  assert off[2]==0 and on[2:]==[1,2,0x1d69,yuv]
  assert rows[(0x21,1,color,conv,1)][2]==0
  if conv==0:examples.append(dict(rgb=rgb[0],yuv=yuv,test_word=test[-1],rgb_word=rgb[-1],auto_word=on[-1]))
assert rows[(0x2a,1,0,0,1)][-1]==0x1020080
assert all(v[2]==0 for k,v in rows.items() if k[-1]==2)
(out/'trace.txt.gz').write_bytes(gzip.compress(trace.encode(),mtime=0))
(out/'model.json').write_text(json.dumps(dict(rows=len(rows),examples=examples,stages=['test_screen with RGB-derived YUV','rgb_screen with RGB','auto flag off','auto enabled/video enabled','auto enabled/video disabled black'],columns=['cpu_hex','legacy','color_index','dataconv_hex','stage','rgb_hex','yuv_hex','writes','write_kind','register_hex','value_hex'],files={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [vp,hp,cpu]+registers},boundary='Real converters/store/update; small positive integer parser mock, Dolby disabled, no VSYNC/RDMA execution or hardware pixel validation.'),indent=2)+'\n')
print('PASS:',len(rows),'software records; GXLX2 same-color test/auto and RGB words differ; flag-off auto writes nothing')
