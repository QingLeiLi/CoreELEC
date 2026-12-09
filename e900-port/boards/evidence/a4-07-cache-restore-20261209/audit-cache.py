#!/usr/bin/env python3
"""Actual DVLL restore function and LUT copies; candidates archived, not installed.
Usage: audit-cache.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import difflib,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'model.json').unlink(missing_ok=True)
p=root/'drivers/amlogic/media/enhancement/amvecm/amcsc.c';text=p.read_text()
def function(sig):
 masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:re.sub(r'[^\n]',' ',m[0]),text,flags=re.S)
 m=re.search(re.escape(sig)+r'[^;{]*\{',masked,re.S);assert m
 end=m.end();depth=1
 while depth:
  depth+=(masked[end]=='{')-(masked[end]=='}');end+=1
 return text[m.start():end]
old=function('int enable_rgb_to_yuv_matrix_for_dvll(');needle='vd1_mtx_backup, cur_vd1_on);';assert old.count(needle)==1;new=old.replace(needle,'vd1_mtx_backup, vd1_on_backup);')
def patch(name,newtext):
 (out/name).write_text(''.join(difflib.unified_diff(text.splitlines(True),newtext.splitlines(True),fromfile='a/drivers/amlogic/media/enhancement/amvecm/amcsc.c',tofile='b/drivers/amlogic/media/enhancement/amvecm/amcsc.c')))
patch('candidate-dvll.diff',text.replace(old,new))
lut=function('void set_vpp_lut(')
blue=re.compile(r'if \(r && r_map\)(\s+for \(i = 0; i < (\w+); i\+\+\)\s+b_map\[i\] = b\[i\];)')
assert len(list(blue.finditer(lut)))==4
fixedlut=blue.sub(r'if (b && b_map)\1',lut);patch('candidate-lut.diff',text.replace(lut,fixedlut))
copy_pattern=re.compile(r'if \(r && r_map\)\s+for \(i = 0; i < (\w+); i\+\+\)\s+r_map\[i\] = r\[i\];\s+if \(g && g_map\)\s+for \(i = 0; i < \w+; i\+\+\)\s+g_map\[i\] = g\[i\];\s+if \(r && r_map\)\s+for \(i = 0; i < \w+; i\+\+\)\s+b_map\[i\] = b\[i\];')
fragments=list(copy_pattern.finditer(lut));assert len(fragments)==4
source='''#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CSC_ON 1
#define CSC_OFF 0
#define VPP_MATRIX_OSD 0
#define VPP_MATRIX_POST 3
#define VPP_MATRIX_VD1 1
#define VPP_MATRIX_CTRL 0
static int32_t initial_post[24],initial_vd1[24],dvll_RGB_to_YUV709l_coeff[24];
static int32_t *post_mtx_backup,*vd1_mtx_backup,*cur_post_mtx,*cur_vd1_mtx,*cur_osd_mtx;
static int32_t post_on_backup,vd1_on_backup,cur_post_on,cur_vd1_on;
static bool restore_post_table;
void vpp_set_mtx_en_read(void){} void vpp_set_mtx_en_write(void){}
#define VSYNC_WRITE_VPP_REG(r,v) ((void)0)
void set_vpp_matrix(int sel,int *s,int on){if(sel==VPP_MATRIX_POST){cur_post_mtx=s;cur_post_on=on;}else if(sel==VPP_MATRIX_VD1){cur_vd1_mtx=s;cur_vd1_on=on;}else cur_osd_mtx=s;}
'''+old+'\n'+new.replace('enable_rgb_to_yuv_matrix_for_dvll(','candidate_dvll(',1)+'\n'
# Constants copied from their actual header/source definition.
header=root/'drivers/amlogic/media/enhancement/amvecm/amcsc.h'
for name in sorted({m[1] for m in fragments}):
 matches=re.findall(r'^#define '+name+r'\s+[^\n]+',header.read_text()+'\n'+(root/'include/linux/amlogic/media/amvecm/ve.h').read_text()+'\n'+text,re.M);assert matches,name;source+=matches[0]+'\n'
for i,m in enumerate(fragments):
 for variant in [0,1]:
  body=m[0] if not variant else blue.sub(r'if (b && b_map)\1',m[0])
  source+=f'void copy_{i}_{variant}(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){{int i;'+body+'}\n'
source+='''
int main(int argc,char **argv){int a,b,bits,variant;
if(argc==1){for(a=0;a<2;a++)for(b=0;b<2;b++)for(bits=10;bits<=12;bits++)for(variant=0;variant<2;variant++){
uint32_t coeff[8]={1024U<<16,0,1024U<<16,0,(12U<<16)|1024U,0,0,0};cur_post_mtx=initial_post;cur_vd1_mtx=initial_vd1;cur_post_on=b;cur_vd1_on=a;restore_post_table=false;
if(variant){candidate_dvll(1,coeff,bits);candidate_dvll(0,NULL,bits);}else{enable_rgb_to_yuv_matrix_for_dvll(1,coeff,bits);enable_rgb_to_yuv_matrix_for_dvll(0,NULL,bits);}
printf("D %d %d %d %d %d %d %d %d\\n",a,b,bits,variant,cur_vd1_on,cur_post_on,cur_vd1_mtx==initial_vd1,cur_post_mtx==initial_post);}
return 0;}
{unsigned r[512],g[512],bmap[512],rm[512],gm[512],bm[512];int branch=atoi(argv[1]),impl=atoi(argv[2]),mask=atoi(argv[3]),i;
for(i=0;i<512;i++){r[i]=1+i;g[i]=100+i;bmap[i]=200+i;rm[i]=1000+i;gm[i]=2000+i;bm[i]=3000+i;}
#define CALL(n) if(impl)copy_##n##_1(mask&1?r:NULL,mask&2?g:NULL,mask&4?bmap:NULL,rm,gm,bm);else copy_##n##_0(mask&1?r:NULL,mask&2?g:NULL,mask&4?bmap:NULL,rm,gm,bm)
switch(branch){case 0:CALL(0);break;case 1:CALL(1);break;case 2:CALL(2);break;case 3:CALL(3);break;}
printf("L %d %d %d %u %u %u\\n",branch,impl,mask,rm[0],gm[0],bm[0]);}
return 0;}
'''
(out/'actual-cache.c').write_text(source)
results=[];diags=[]
with tempfile.TemporaryDirectory(prefix='e900-cache-') as d:
 exe=pathlib.Path(d)/'test';subprocess.run([shutil.which('clang') or 'cc','-std=c99','-fno-strict-overflow','-Wall','-Werror','-Wno-unused-but-set-variable','-fsanitize=address',str(out/'actual-cache.c'),'-o',str(exe)],check=True)
 trace=subprocess.check_output([str(exe)],text=True)
 for line in trace.splitlines():
  x=list(map(int,line.split()[1:]));a,b,bits,variant,after_a,after_b,ptr_a,ptr_b=x
  assert after_b==b and ptr_a==ptr_b==1
  assert after_a==(a if variant else 0)
 for branch in range(4):
  for impl in [0,1]:
   for mask in range(8):
    r=subprocess.run([str(exe),str(branch),str(impl),str(mask)],capture_output=True,text=True)
    expected_bad=not impl and bool(mask&1) and not bool(mask&4)
    if expected_bad:
     assert r.returncode!=0 and 'AddressSanitizer' in r.stderr
     diags.append(dict(branch=branch,impl=impl,mask=mask,exit=r.returncode,diagnostic=r.stderr[:1400]))
    else:
     assert r.returncode==0,r.stderr
     x=list(map(int,r.stdout.split()[1:]));_,_,_,red,green,blue_value=x
     assert red==(1 if mask&1 else 1000) and green==(100 if mask&2 else 2000)
     assert blue_value==(200 if (mask&4 and (impl or mask&1)) else 3000)
    results.append(dict(branch=branch,impl=impl,mask=mask,exit=r.returncode,output=r.stdout))
(out/'dvll-trace.txt').write_text(trace)
(out/'lut-results.json').write_text(json.dumps(dict(cases=results,expected_baseline_asan_failures=diags),indent=2)+'\n')
(out/'model.json').write_text(json.dumps(dict(dvll_cases=24,lut_cases=len(results),baseline_null_failures=len(diags),files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest(),str(header.relative_to(root)):hashlib.sha256(header.read_bytes()).hexdigest()},candidates='Two .diff files are evidence only, NOT selected',boundary='DVLL actual function with matrix state setters mocked; LUT actual copy fragments only, no RAM-port/OSD delivery/RDMA/pixels. Partial channel null tests are API edge cases, not evidence of live callers.'),indent=2)+'\n')
print('PASS: 24 DVLL sequences reproduce lost enable; candidate restores saved state; 64 LUT channel cases,',len(diags),'expected baseline ASan failures, candidate all pass')
