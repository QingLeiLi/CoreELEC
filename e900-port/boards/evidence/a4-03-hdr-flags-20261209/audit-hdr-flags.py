#!/usr/bin/env python3
"""Run actual primary-selection and HDR/HLG adjustment fragments; no hardware.
Usage: audit-hdr-flags.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'model.json').unlink(missing_ok=True)
p=root/'drivers/amlogic/media/enhancement/amvecm/amcsc.c';s=p.read_text()
def function(signature):
 start=s.index(signature);end=s.index('{',start)+1;depth=1
 while depth:
  depth+=(s[end]=='{')-(s[end]=='}');end+=1
 return s[start:end]
constants=[re.search(r'^#define INORM[^\n]+',s,re.M)[0]]
for name in ['bt709_primaries','bt2020_primaries','bt709_white_point','bt2020_white_point']:
 m=re.search(r'static u32 '+name+r'\[[^;]+?;',s,re.S);assert m;constants.append(m[0])
blocks=[]
for name in ['hdr_process','hlg_process']:
 body=function('static int '+name+'(');a=body.index('\t\tneed_adjust_contrast_saturation = 0;');b=body.index('\t\t/* eotf matrix',a);blocks.append(body[a:b])
assert re.sub(r'\s+','',blocks[0])==re.sub(r'\s+','',blocks[1])
source='''#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;typedef unsigned int uint;
#define VMODE_LCD 1
struct master_display_info_s {uint present_flag,primaries[3][2],white_point[2];};
struct vinfo_s {struct master_display_info_s master_display_info;int mode;struct {uint lumi_max;} hdr_info;};
struct vframe_master_display_colour_s {uint present_flag,luminance[2];};
uint hdr_flag;int curve_calls;
void cal_out_curve(uint n){curve_calls++;}
'''+ '\n'.join(constants)+'\n'+function('static int check_primaries(')+'\n'
for i,block in enumerate(blocks):
 source+='int adjust'+str(i)+'(struct vframe_master_display_colour_s *master_info,int *sat){int need_adjust_contrast_saturation=0,max_lumin=10000,saturation_offset=0;int extra_sat_lut[]={16,32};'+block+'*sat=saturation_offset;return need_adjust_contrast_saturation;}\n'
source+='''
int main(void){int source_case,display,lcd,white,flag,i,j,ret;uint prim[3][2],wp[2];int64_t si[4][2],di[4][2];struct vinfo_s v={0};
for(source_case=0;source_case<3;source_case++)for(display=0;display<2;display++)for(lcd=0;lcd<2;lcd++)for(white=0;white<2;white++)for(flag=0;flag<2;flag++){
memcpy(prim,bt2020_primaries,sizeof(prim));if(source_case==1){for(i=0;i<3;i++)for(j=0;j<2;j++)prim[i][j]=bt2020_primaries[(i+2)%3][j];}else if(source_case==2)memset(prim,0,sizeof(prim));
memcpy(wp,bt2020_white_point,sizeof(wp));if(white)memset(wp,0,sizeof(wp));
memcpy(v.master_display_info.primaries,bt709_primaries,sizeof(bt709_primaries));memcpy(v.master_display_info.white_point,bt709_white_point,sizeof(bt709_white_point));v.master_display_info.present_flag=display;v.mode=lcd;v.hdr_info.lumi_max=1000;
memset(si,0,sizeof(si));memset(di,0,sizeof(di));curve_calls=0;hdr_flag=flag?0x13:0xf;
ret=check_primaries(&prim,&wp,&v,&si,&di);printf("P %d %d %d %d %x %d %d",source_case,display,lcd,white,hdr_flag,ret,curve_calls);
for(i=0;i<4;i++)for(j=0;j<2;j++)printf(" %lld %lld",(long long)si[i][j],(long long)di[i][j]);puts("");}
{int helper,present,lumin,sat,flags[]={0xf,0x13,0x1f};int lumins[]={0,1,100,1200,1201,10000};struct vframe_master_display_colour_s m={0};
for(helper=0;helper<2;helper++)for(present=0;present<2;present++)for(lumin=0;lumin<6;lumin++)for(flag=0;flag<3;flag++){
hdr_flag=flags[flag];m.present_flag=present;m.luminance[0]=lumins[lumin]*10000;
ret=helper?adjust1(&m,&sat):adjust0(&m,&sat);printf("A %d %d %d %x %d %d\\n",helper,present,lumins[lumin],hdr_flag,ret,sat);}}
return 0;}
'''
(out/'actual-hdr-flags.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-hdr-flags-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-hdr-flags.c'),'-o',str(exe)],check=True);trace=subprocess.check_output([str(exe)],text=True)
prim={};adjust={}
for line in trace.splitlines():
 v=line.split()
 if v[0]=='P':prim[tuple(map(int,v[1:5]))+(int(v[5],16),)]=list(map(int,v[6:]))
 else:adjust[tuple(map(int,v[1:4]))+(int(v[4],16),)]=list(map(int,v[5:]))
for k,v in prim.items():
 if k[-1]==0xf:assert v==prim[k[:-1]+(0x13,)]
for k,v in adjust.items():
 if k[-1]==0x13:assert v==[0,0]
 if k[-1]==0xf:assert v==adjust[k[:-1]+(0x1f,)]
(out/'trace.txt').write_text(trace)
(out/'model.json').write_text(json.dumps(dict(primary_cases=len(prim),adjustment_cases=len(adjust),same_primary_pairs=len(prim)//2,adjustment_fragments_identical=True,files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()},boundary='Actual primary function and adjustment fragments only. Not full HDR/HLG processing or MMIO. Fragments execute only after caller/csc_en/CPU gates; no claim on early-return paths or actual colors.'),indent=2)+'\n')
print('PASS:',len(prim),'primary cases,',len(adjust),'adjustment cases; 0xf/0x13 primary selection identical; default 0x13 skips optional adjustment fragment')
