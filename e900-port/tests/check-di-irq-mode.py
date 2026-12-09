#!/usr/bin/env python3
"""Execute final DI initializer/IRQ handlers with W1C MMIO, not hardware."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

P = Path(__file__).resolve().parents[1]
A = Path(os.environ.get('E900_AUDIT_ROOT', P.parent/'coreelec-audit'))
PATCH = P/'patches/linux/0067-gxlx2-di-irq-aggregation.patch'
DI = 'drivers/amlogic/media/deinterlace/'


def function(text, name):
    match = re.search(r'^(?:static )?(?:void|irqreturn_t) '+name+r'\([^;]*?\)\s*\{', text, re.M)
    assert match, name
    start = text.index('{', match.start())
    end, depth = start+1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[match.start():end]


with tempfile.TemporaryDirectory(prefix='e900-di-irq-mode-') as tmp:
    root = Path(tmp)
    for row in json.loads((P/'tests/source-fixtures.json').read_text()):
        if row['repo'] != 'CoreELEC/linux-amlogic' or row['path'] == 'firmware/video_ucode.bin':
            continue
        data = (A/'sources'/row['path'].replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        target = root/row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for patch in sorted((P/'patches/linux').glob('*.patch')):
        if patch.name >= PATCH.name:
            break
        if patch.name == '0003-e900v21c-usb-board.patch':
            spec = importlib.util.spec_from_file_location('irq_board_generator', P/'scripts/generate-board-patch.py')
            g = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(g)
            patch = root/'generated-board.patch'
            patch.write_bytes(g.render(P))
        subprocess.run(['git', 'apply', str(patch)], cwd=root, check=True, capture_output=True)
    old = {name:(root/DI/name).read_text() for name in ['deinterlace.c', 'deinterlace_hw.c']}
    subprocess.run(['git', 'apply', '--check', str(PATCH)], cwd=root, check=True)
    subprocess.run(['git', 'apply', str(PATCH)], cwd=root, check=True)
    new = {name:(root/DI/name).read_text() for name in old}
    # No hidden changes in handler processing, status masks, MIF or NR setup.
    assert function(new['deinterlace.c'], 'post_irq').replace('((unsigned int)intr_mode << 30)', '(intr_mode<<30)') == function(old['deinterlace.c'], 'post_irq')
    assert function(new['deinterlace.c'], 'de_irq').replace('e900_di_preserve_irq_mode(data32)', 'data32').replace('((unsigned int)intr_mode << 30)', '(intr_mode<<30)') == function(old['deinterlace.c'], 'de_irq')
    before = function(old['deinterlace.c'], 'set_di_flag')
    after = function(new['deinterlace.c'], 'set_di_flag')
    original_selector = '\tif (e900_di_cpu_after_eq(MESON_CPU_MAJOR_ID_G12A))\n\t\tintr_mode = 3;'
    new_selector = '\t/* Setup and every full-register ACK must retain IRQ aggregation. */\n\tintr_mode = e900_di_irq_mode();'
    assert before.count(original_selector) == 1 and after.count(new_selector) == 1
    assert after.replace(new_selector, original_selector) == before
    # Both optional DET3D full-register ACK sites use the same preservation helper.
    det_acks = re.findall(r'DI_Wr\(DI_INTR_CTRL, (e900_di_preserve_irq_mode\(data32\))\);', new['deinterlace.c'])
    assert len(det_acks) == 2

    mock = root/'mock'
    (mock/'linux/amlogic').mkdir(parents=True)
    (mock/'linux/types.h').write_text('#include <stdbool.h>\n')
    (mock/'linux/amlogic/cpu_version.h').write_text('''#ifndef MOCK_IRQ_CPU
#define MOCK_IRQ_CPU
#define MESON_CPU_MAJOR_ID_GXL 0x21
#define MESON_CPU_MAJOR_ID_GXM 0x22
#define MESON_CPU_MAJOR_ID_G12A 0x28
static unsigned cpu;
static unsigned get_cpu_type(void){return cpu;}
static bool cpu_after_eq(unsigned id){return cpu>=id;}
static bool is_meson_gxlx2_cpu(void){return cpu==0x2a;}
static bool is_meson_gxl_cpu(void){return cpu==0x21;}
static bool is_meson_gxlx_cpu(void){return cpu==0x26;}
static bool is_meson_txhd_cpu(void){return cpu==0x27;}
#endif
''')
    code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "e900_di_cpu.h"
bool e900_di_legacy;
typedef int irqreturn_t;
#define IRQ_HANDLED 1
#define DI_INTR_CTRL 0x1730
#define DI_POST_CTRL 0x1701
static unsigned regs[0x4000], writes, triggers;
static unsigned char intr_mode;
static unsigned di_dbg_mask, mcpre_en, init_flag=1, post_wr_en=1, post_wr_support=1;
static struct {unsigned pre_de_busy,pre_de_process_done,in_seq,field_count_for_cont,cur_height;unsigned irq_time[2];} di_pre_stru;
static struct {unsigned de_post_process_done,post_de_busy,irq_time,post_wr_cnt;} di_post_stru;
static struct {unsigned nrds_enable;} device;
#define de_devp (&device)
static void trace_cb(unsigned a,unsigned b){(void)a;(void)b;}
static struct {void (*pre)(unsigned,unsigned);void (*post)(unsigned,unsigned);} di_tr_ops={trace_cb,trace_cb};
static unsigned Rd(unsigned reg){assert(reg<0x4000);return regs[reg];}
static void DI_Wr(unsigned reg,unsigned value){
 assert(reg<0x4000);writes++;
 if(reg==DI_INTR_CTRL)regs[reg]=(value&0xffff0000U)|((regs[reg]&0xffffU)&~(value&0xffffU));
 else regs[reg]=value;
}
static void DI_Wr_reg_bits(unsigned reg,unsigned value,unsigned start,unsigned len){
 unsigned mask;assert(len&&len<=32&&start+len<=32);mask=(0xffffffffU>>(32-len))<<start;
 DI_Wr(reg,(Rd(reg)&~mask)|((value<<start)&mask));
}
#define RDMA_WR_BITS DI_Wr_reg_bits
#define pr_info(...) ((void)0)
#define pr_err(...) ((void)0)
#define di_print(...) ((void)0)
#define e900_di_snapshot(...) ((void)0)
#define ddbg_mod_save(...) ((void)0)
#define di_hpre_gl_sw(...) ((void)0)
#define di_arb_sw(...) ((void)0)
#define get_mcinfo_from_reg_in_irq(...) ((void)0)
#define mc_pre_mv_irq(...) ((void)0)
#define calc_lmv_base_mcinfo(...) ((void)0)
#define nr_process_in_irq(...) ((void)0)
#define nr_ds_irq(...) ((void)0)
#define enable_di_pre_mif(...) ((void)0)
#define trigger_pre_di_process(...) (triggers++)
#define cur_to_msecs() 100U
'''
    for prefix, version in [('orig', old), ('fixed', new)]:
        code += function(version['deinterlace_hw.c'], 'di_interrupt_ctrl').replace('di_interrupt_ctrl(', prefix+'_init(')+'\n'
    code += 'static void orig_select(void){intr_mode=0;\n'+original_selector+'\n}\n'
    code += 'static void fixed_select(void){\n'+new_selector+'\n}\n'
    # Kernel callback ABI deliberately has unused irq/dev_instance parameters.
    code += '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wunused-parameter"\n'
    code += function(new['deinterlace.c'], 'de_irq')+'\n'+function(new['deinterlace.c'], 'post_irq')+'\n'
    code += '#pragma GCC diagnostic pop\n'
    code += r'''
int main(void){
 unsigned actual,legacy,input,status,i,reference,original,expected,setup,word;
 for(actual=0;actual<256;actual++)for(legacy=0;legacy<2;legacy++){
  cpu=actual;e900_di_legacy=legacy;
  reference=(actual==0x2a&&legacy)?0x21:actual;
  expected=(actual==0x2a&&legacy)?2:(actual>=0x28?3:0);
  assert(e900_di_cpu_type()==reference);
  orig_select();original=intr_mode;fixed_select();
  assert(intr_mode==expected&&e900_di_irq_mode()==expected);
  if(actual!=0x2a||!legacy)assert(original==intr_mode);
  for(input=0;input<32;input++){
   regs[DI_INTR_CTRL]=0;
   orig_init(input&1,input&2,input&4,input&8,input&16);setup=Rd(DI_INTR_CTRL);
   regs[DI_INTR_CTRL]=0;
   fixed_init(input&1,input&2,input&4,input&8,input&16);word=Rd(DI_INTR_CTRL);
   assert((word&0x3fffffffU)==(setup&0x3fffffffU));
   assert(word>>30==expected);
   if(actual!=0x2a||!legacy)assert(word==setup);
  }
  /* Run REAL normal pre/post handlers repeatedly; setup-only changes fail. */
  for(status=0;status<4;status++)for(i=0;i<12;i++){
   di_pre_stru.pre_de_busy=1;di_pre_stru.pre_de_process_done=0;
   regs[DI_INTR_CTRL]=(expected<<30)|0x012c0000U|status;
   triggers=0;writes=0;assert(de_irq(42,0)==IRQ_HANDLED);
   if(status){
    assert(writes==1&&triggers==1);
    assert(!di_pre_stru.pre_de_busy&&di_pre_stru.pre_de_process_done);
    assert(Rd(DI_INTR_CTRL)>>30==expected&&!(Rd(DI_INTR_CTRL)&3));
   }else assert(writes==0&&di_pre_stru.pre_de_busy&&!di_pre_stru.pre_de_process_done);
  }
  di_pre_stru.pre_de_busy=1;di_pre_stru.pre_de_process_done=0;
  regs[DI_INTR_CTRL]=(expected<<30)|0x012f0003U;writes=0;
  de_irq(42,0);assert(writes==0&&di_pre_stru.pre_de_busy&&!di_pre_stru.pre_de_process_done);
  for(status=0;status<8;status++){
   di_post_stru.post_de_busy=1;di_post_stru.de_post_process_done=0;
   regs[DI_INTR_CTRL]=(expected<<30)|0x012c0000U|status;
   regs[DI_POST_CTRL]=0x80;writes=0;post_irq(6,0);
   if(status&4){
    assert(!di_post_stru.post_de_busy&&di_post_stru.de_post_process_done);
    assert(Rd(DI_INTR_CTRL)>>30==expected);
    assert((Rd(DI_INTR_CTRL)&7)==(status&3));
    assert(!(Rd(DI_POST_CTRL)&0x80));
   }else assert(writes==0&&di_post_stru.post_de_busy);
  }
  /* Actual optional ACK expressions: keep original low30/W1C intent. */
  for(input=0;input<512;input++){
   word=0x01fe0000U|input;
   setup=e900_di_preserve_irq_mode(word);
   assert((setup&0x3fffffffU)==word);
   assert(setup==((actual==0x2a&&legacy)?(word|0x80000000U):word));
  }
 }
 puts("PASS: actual DI setup and repeated pre/post W1C ACK retain independent mode; invalid/masked IRQs do not complete; CPU0..255/rollback/data path/bit30 and optional ACKs checked");
 return 0;
}
'''
    source = root/'test.c'
    source.write_text(code)
    for standard in ['gnu89', 'gnu99']:
        executable = root/('test-'+standard)
        subprocess.run([shutil.which('clang') or 'cc', '-std='+standard, '-Wall', '-Wextra', '-Werror',
                        '-I'+str(mock), '-I'+str(root/'include'), '-I'+str(root/DI),
                        str(source), '-o', str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
print('PENDING: ARM build, initial-frame IRQ before timeout, sustained default-DI playback and stop/replay/quality; single bit31 pulse is not a full repair acceptance')
