#!/usr/bin/env python3
"""Central capability equivalence and real video-side DI consumer regression."""
from pathlib import Path
import os,json,re,hashlib,subprocess,tempfile,shutil
P=Path(__file__).resolve().parents[1];A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
PATCH=P/'patches/linux/0066-gxlx2-central-media-capabilities.patch'
RULES=[(r'cpu_after_eq\(MESON_CPU_MAJOR_ID_G12A\)\s*&&\s*!is_meson_gxlx2_cpu\(\)',False),(r'get_cpu_type\(\)\s*>=\s*MESON_CPU_MAJOR_ID_G12A\s*&&\s*!is_meson_gxlx2_cpu\(\)',False),(r'!cpu_after_eq\(MESON_CPU_MAJOR_ID_G12A\)\s*\|\|\s*is_meson_gxlx2_cpu\(\)',True)]
def fn(s,name):
 m=re.search(r'^(?:static )?(?:unsigned int|void|int) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]
def consumer(s):
 a=s.index('\tif (is_di_post_mode(vf)) {');b=s.index('\n\t}',a)+3;return s[a:b]
with tempfile.TemporaryDirectory(prefix='e900-media-caps-') as td:
 root=Path(td);old={}
 for r in json.loads((P/'tests/source-fixtures.json').read_text()):
  if r['repo']!='CoreELEC/linux-amlogic' or r['path']=='firmware/video_ucode.bin':continue
  data=(A/'sources'/r['path'].replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==r['sha256']
  p=root/r['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 for patch in sorted((P/'patches/linux').glob('*.patch')):
  if patch.name>=PATCH.name:break
  if patch.name=='0003-e900v21c-usb-board.patch':
   import importlib.util
   spec=importlib.util.spec_from_file_location('g',P/'scripts/generate-board-patch.py');g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
   temp=root/'generated.patch';temp.write_bytes(g.render(P));patch=temp
  subprocess.run(['git','apply',str(patch)],cwd=root,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 files=re.findall(r'^\+\+\+ b/(.+)$',PATCH.read_text(),re.M)
 old={f:(root/f).read_text() for f in files if (root/f).exists()}
 subprocess.run(['git','apply','--check',str(PATCH)],cwd=root,check=True)
 subprocess.run(['git','apply',str(PATCH)],cwd=root,check=True)
 predicates=[];count=0
 for f,s in old.items():
  new=(root/f).read_text()
  if 'meson_vpp_has_g12a_layout()' in new:
   # A textual include can be inside a comment: this caused the amcm ARM failure.
   active=re.sub(r'/\*.*?\*/|//[^\n]*', '', new, flags=re.S)
   include='#include <linux/amlogic/media/utils/meson_compat.h>'
   assert re.search(r'^\s*'+re.escape(include)+r'\s*$',active,re.M),f+' has no active capability include'
   prefix=active[:active.index(include)]
   assert not re.search(r'^\s*#\s*(?:if|ifdef|ifndef)\b',prefix,re.M),f+' capability include is conditional'

  if f.endswith(('/amcm.c','/amcsc.c','/amve.c','/amvecm.c','/video_hw.c')):
   expected=s
   for regex,neg in RULES:
    for m in re.finditer(regex,s):
     if neg:assert s[m.start()-1]=='(' and s[m.end()]==')',f
     predicates.append(('!meson_vpp_has_g12a_layout()' if neg else 'meson_vpp_has_g12a_layout()',m[0]))
    expected,n=re.subn(regex,'!meson_vpp_has_g12a_layout()' if neg else 'meson_vpp_has_g12a_layout()',expected);count+=n
   if f.endswith('/video_hw.c'):
    block=consumer(expected);assert block.count('cpu_after_eq(')==2
    updated=block.replace('cpu_after_eq(MESON_CPU_MAJOR_ID_TXLX)','(di_get_capability_id() >= MESON_CPU_MAJOR_ID_TXLX)').replace('cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)','(di_get_capability_id() >= MESON_CPU_MAJOR_ID_G12A)')
    expected=expected.replace(block,updated,1)
   new=new.replace('#include <linux/amlogic/media/utils/meson_compat.h>\n','',1)
   assert new==expected, f
 assert count==55,count
 diag=(root/'drivers/amlogic/media/deinterlace/deinterlace.c').read_text()
 assert 'EXPORT_SYMBOL_GPL(di_get_capability_id);' in diag
 assert 'return meson_di_capability_id(e900_di_legacy);' in fn(diag,'di_get_capability_id')
 public=(root/'include/linux/amlogic/media/video_sink/video.h').read_text();assert 'unsigned int di_get_capability_id(void);' in public
 # Stub only CPU discovery, not the capability policy or consumer.
 mock=root/'mock';(mock/'linux/amlogic').mkdir(parents=True)
 (mock/'linux/types.h').write_text('#include <stdbool.h>\n')
 (mock/'linux/amlogic/cpu_version.h').write_text('''#ifndef MOCK_CPU
#define MOCK_CPU
#define MESON_CPU_MAJOR_ID_GXL 0x21
#define MESON_CPU_MAJOR_ID_TXL 0x23
#define MESON_CPU_MAJOR_ID_TXLX 0x24
#define MESON_CPU_MAJOR_ID_G12A 0x28
static unsigned cpu;
static unsigned get_cpu_type(void){return cpu;}
static inline bool is_meson_gxl_cpu(void){return cpu==MESON_CPU_MAJOR_ID_GXL;}
static bool is_meson_gxlx2_cpu(void){return cpu==0x2a;}
static bool cpu_after_eq(unsigned id){return cpu>=id;}
#endif
''')
 checks='\n'.join('assert(!!('+oldexpr+')==!!('+newexpr+'));' for newexpr,oldexpr in predicates)
 path='drivers/amlogic/media/video_sink/video_hw.c'
 old_block=consumer(old[path]);new_block=consumer((root/path).read_text())
 code='''#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <linux/amlogic/media/utils/meson_compat.h>
bool e900_di_legacy=true;
'''+fn(diag,'di_get_capability_id')+'''
struct vframe_s {bool post;};
static bool is_di_post_mode(struct vframe_s *vf){return vf->post;}
static unsigned writes[4],n;
#define DI_IF1_GEN_REG3 1
#define DI_IF2_GEN_REG3 2
#define DI_IF0_GEN_REG3 3
static void DI_POST_WR_REG_BITS(unsigned r,unsigned value,unsigned start,unsigned len){assert(value<4&&start==8&&len==2);writes[n++]=r;}
static void orig(struct vframe_s *vf,unsigned bit_mode){
'''+old_block+'''\n}
static void fixed(struct vframe_s *vf,unsigned bit_mode){
'''+new_block+'''\n}
int main(void){unsigned actual,mode,bits,post,i,expected[4],before,reference;struct vframe_s vf;
 for(actual=0;actual<256;actual++){
  cpu=actual;
'''+checks+'''
  for(mode=0;mode<2;mode++)for(bits=0;bits<4;bits++)for(post=0;post<2;post++){
   e900_di_legacy=mode;reference=(actual==0x2a&&mode)?0x21:actual;
   assert(di_get_capability_id()==reference);assert(get_cpu_type()==actual);
   vf.post=post;cpu=reference;n=0;orig(&vf,bits);before=n;for(i=0;i<n;i++)expected[i]=writes[i];
   cpu=actual;n=0;fixed(&vf,bits);assert(n==before);for(i=0;i<n;i++)assert(expected[i]==writes[i]);
   if(actual==0x2a&&mode&&post)assert(n==1&&writes[0]==DI_IF1_GEN_REG3);
   if(actual==0x2a&&!mode&&post)assert(n==3);
  }
 }
 puts("PASS: 55 real predicates unchanged over CPU0..255; video-side DI writes share policy (4096 cases), opt-out and global identity preserved");return 0;
}
'''
 src=root/'test.c';src.write_text(code)
 for std in ['gnu89','gnu99']:
  exe=root/std;subprocess.run([shutil.which('clang') or 'cc','-std='+std,'-Wall','-Wextra','-Werror','-I'+str(mock),'-I'+str(root/'include'),str(src),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)

 # Replay the IF2 lifecycle change on top of the actual 0066/0067 stack.
 for name in ('0067-gxlx2-di-irq-aggregation.patch',
              '0078-gxlx2-di-post-if2-capability.patch'):
  subprocess.run(['git', 'apply', str(P / 'patches/linux' / name)], cwd=root, check=True)
 hardware=(root/'drivers/amlogic/media/deinterlace/deinterlace_hw.c').read_text()
 lifecycle={
  'di_post_switch_buffer': ('DI_VSYNC_WR_MPEG_REG(DI_IF2_CANVAS0,',),
  'enable_di_post_2': ('set_di_if2_mif(di_buf2_mif,',),
  'disable_post_deinterlace_2': ('DI_VSYNC_WR_MPEG_REG(DI_IF2_GEN_REG,',),
  'di_hw_disable': ('DI_Wr_reg_bits(DI_IF2_GEN_REG,',),
  'di_post_read_reverse_irq': ('DI_VSYNC_WR_MPEG_REG_BITS(DI_IF2_GEN_REG2,  3,',
                               'DI_VSYNC_WR_MPEG_REG_BITS(DI_IF2_GEN_REG2, 0,'),
 }
 for name, operations in lifecycle.items():
  actual=fn(hardware,name)
  for operation in operations:
   assert re.search(r'if \(e900_di_has_post_if2\(\)\)\s*'+re.escape(operation),actual), (name,operation)
 updated_block=consumer((root/path).read_text())
 if2_code=(code[:code.index('static void orig(')] +
           code[code.index('static void fixed('):code.index('int main(void){')])+'''
#include "e900_di_cpu.h"
static void post_if2(struct vframe_s *vf,unsigned bit_mode){
'''+updated_block+'''
}
int main(void) {
 unsigned actual,legacy,bits,active,i,j,expected[4],before,has_if2;
 struct vframe_s vf;
 for(actual=0;actual<256;actual++)for(legacy=0;legacy<2;legacy++){
  cpu=actual;e900_di_legacy=legacy;
  assert(e900_di_has_post_if2() == (actual >= MESON_CPU_MAJOR_ID_TXL));
  for(bits=0;bits<4;bits++)for(active=0;active<2;active++){
   vf.post=active;n=0;fixed(&vf,bits);before=n;
   for(i=0;i<n;i++)expected[i]=writes[i];
   has_if2=(actual==0x2a && legacy && active);
   n=0;post_if2(&vf,bits);
   assert(n==before+has_if2);
   for(i=0,j=0;i<n;i++){
    if(has_if2 && i==1)assert(writes[i]==DI_IF2_GEN_REG3);
    else assert(writes[i]==expected[j++]);
   }
  }
 }
 puts("PASS: IF2 lifecycle guards; only legacy GXLX2 additionally writes IF2 bit depth across 4096 cases");
 return 0;
}
'''
 src.write_text(if2_code)
 for std in ['gnu89','gnu99']:
  exe=root/std
  subprocess.run([shutil.which('clang') or 'cc','-std='+std,'-Wall','-Wextra','-Werror',
                  '-I'+str(mock),'-I'+str(root/'include'),
                  '-I'+str(root/'drivers/amlogic/media/deinterlace'),str(src),'-o',str(exe)],check=True)
  subprocess.run([str(exe)],check=True)
 print('PENDING: full ARM linkage and physical default-DI interlaced playback')

 # Check the actual trial guard and masked write after 0078.
 trial_patch=P/'patches/linux/0079-gxlx2-di-kdeint-trial.patch'
 subprocess.run(['git','apply',str(trial_patch)],cwd=root,check=True)
 trial_hardware=(root/'drivers/amlogic/media/deinterlace/deinterlace_hw.c').read_text()
 trial_switch=fn(trial_hardware,'di_post_switch_buffer')
 base_switch=fn(hardware,'di_post_switch_buffer')
 start=trial_switch.index('\n\n\t/*\n\t * Vendor v3.14 normal field switch')
 end=trial_switch.index('\n\n\tif (mc_enable)',start)
 assert trial_switch[:start]+trial_switch[end:]==base_switch
 assert fn(trial_hardware,'enable_di_post_2')==fn(hardware,'enable_di_post_2')
 assert 'module_param_named(e900_di_kdeint_trial, e900_di_kdeint_trial, bool, 0444);' in trial_hardware
 guard=trial_switch[start:end]
 src.write_text('''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#define DI_BLEND_CTRL 0x170d
static bool e900_di_kdeint_trial, e900_di_legacy, gxlx2;
static uint32_t blend_ctrl;
static unsigned count;
static bool is_meson_gxlx2_cpu(void) { return gxlx2; }
static void DI_VSYNC_WR_MPEG_REG_BITS(unsigned reg, unsigned val,
                                      unsigned shift, unsigned width)
{
 unsigned mask;
 assert(reg == DI_BLEND_CTRL && val == 31 && shift == 0 && width == 5);
 mask = ((1u << width) - 1) << shift;
 blend_ctrl = (blend_ctrl & ~mask) | (val << shift);
 count++;
}
static void switch_coefficient(bool di_vpp_en, bool di_ddr_en,
                               bool blend_en, bool blend_mtn_en,
                               int blend_mode, bool pd_enable, bool mc_enable)
{
'''+guard+'''
}
int main(void)
{
 unsigned flags, mode;
 for (flags = 0; flags < 512; flags++) {
  e900_di_kdeint_trial = flags & 1;
  e900_di_legacy = flags & 2;
  gxlx2 = flags & 4;
  for (mode = 0; mode < 4; mode++) {
   bool expected = flags == 0x6f && mode == 3;
   blend_ctrl = 0x81f000a4;
   count = 0;
   switch_coefficient(flags & 8, flags & 16, flags & 32, flags & 64,
                      mode, flags & 128, flags & 256);
   assert(count == expected);
   assert(blend_ctrl == (expected ? 0x81f000bf : 0x81f000a4));
  }
 }
 return 0;
}
''')
 exe=root/'kdeint-trial'
 subprocess.run([shutil.which('clang') or 'cc','-std=gnu89','-Wall','-Wextra','-Werror',
                 str(src),'-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True)
 print('PASS: 2048 combinations restrict the kdeint trial to the verified GXLX2 path')

 motion_patch=P/'patches/linux/0089-di-inline-motion-gate-trial.patch'
 subprocess.run(['git','apply',str(motion_patch)],cwd=root,check=True)
 changed=(root/'drivers/amlogic/media/deinterlace/deinterlace_hw.c').read_text()
 for name in ('enable_di_post_2','di_post_switch_buffer'):
  original=fn(trial_hardware,name)
  actual=fn(changed,name)
  gates=r'e900_di_motion_control\(blend_mtn_en, blend_mode, di_vpp_en,\s+di_ddr_en\) \|'
  old_gates=re.search(r'\(blend_mtn_en << 3\) \|[^\n]+\n\s*\(blend_mtn_en\s+<< 4\) \|[^\n]+',original)[0]
  actual,count=re.subn(gates,old_gates,actual)
  assert count==1 and ''.join(actual.split())==''.join(original.split()),name
 motion=fn(changed,'e900_di_motion_control')
 src.write_text('''
#include <assert.h>
#include <stdbool.h>
#define READ_ONCE(x) (x)
static bool e900_di_motion_read_trial, e900_di_legacy, gxlx2;
static bool is_meson_gxlx2_cpu(void) { return gxlx2; }
'''+motion+'''
int main(void)
{
 unsigned flags, mode, motion;
 for (flags = 0; flags < 32; flags++) {
  e900_di_motion_read_trial = flags & 1;
  e900_di_legacy = flags & 2;
  gxlx2 = flags & 4;
  for (mode = 0; mode < 4; mode++)
   for (motion = 0; motion < 2; motion++)
    assert(e900_di_motion_control(motion, mode, flags & 8, flags & 16) ==
           ((flags == 15 && (mode == 0 || mode == 3)) ? 0 : motion * 24));
 }
 return 0;
}
''')
 exe=root/'motion-trial'
 subprocess.run([shutil.which('clang') or 'cc','-std=gnu89','-Wall','-Wextra','-Werror',
                 str(src),'-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True)
 print('PASS: inline motion trial changes only the paired gates in full and steady post writes')
