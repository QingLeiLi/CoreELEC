#!/usr/bin/env python3
"""Run actual video config and shared watchdog with simulated healthy OSD IRQs."""
from pathlib import Path
import json,os,re,subprocess,shutil,tempfile
P=Path(__file__).resolve().parents[1];A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
def fn(s,name):
 m=re.search(r'^(?:static )?(?:void|int|bool) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;n=1
 while n:n+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]+'\n'
with tempfile.TemporaryDirectory(prefix='e900-rdma-stall-') as td:
 r=Path(td)
 for row in json.loads((P/'tests/source-fixtures.json').read_text()):
  if row['repo']=='CoreELEC/linux-amlogic':
   f=r/row['path'];f.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(A/'sources'/row['path'].replace('/','__'),f)
 name='drivers/amlogic/media/common/rdma/rdma.c';old=(r/name).read_text()
 for p in sorted((P/'patches/linux').glob('*.patch')):subprocess.run(['git','apply',str(p)],cwd=r,check=True)
 new=(r/name).read_text();manager=(r/'drivers/amlogic/media/common/rdma/rdma_mgr.c').read_text()
 c=r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#define READ_ONCE(x) (x)
#define VSYNC_RDMA 0
#define LINE_N_INT_RDMA 1
#define RDMA_TRIGGER_VSYNC_INPUT 1
#define RDMA_TRIGGER_LINE_INPUT 64
#define RDMA_TRIGGER_MANUAL 256
#define RDMA_TRIGGER_DEBUG1 257
#define RDMA_TRIGGER_DEBUG2 258
#define pr_info(...) ((void)0)
static unsigned cpu,gxlx2_stall_frames,gxlx2_stall_count,gxlx2_stall_rearms;
static int cur_enable[2],enable[2],pre_enable_[2],vsync_rdma_handle[2],irq_count[2],vsync_cfg_count[2];
static bool first_config[2],rdma_done[2];static unsigned force_rdma_config[2];
static unsigned debug_flag;static int rdma_watchdog=20,rdma_watchdog_count,rdma_force_reset,rdma_reset_tigger_flag;
static unsigned resets,configs,clears,line_sets;static int config_result=1;
static unsigned calls[1024],ncall;
static void call(unsigned n){assert(ncall<1024);calls[ncall++]=n;}
static bool is_meson_gxlx2_cpu(void){return cpu==0x2a;}
static void e900_debug_event(const char*s,unsigned a,unsigned b,unsigned c,unsigned d){(void)s;(void)a;(void)b;(void)c;(void)d;}
static void rdma_reset(unsigned n){assert(n==1);resets++;call(1000);}
static void rdma_clear(int h){clears++;call(100+h);}
static int rdma_config(int h,int type){configs++;call(10000+h*1000+type);return config_result;}
static void set_rdma_trigger_line(void){line_sets++;call(200);}
'''+fn(manager,'rdma_watchdog_setting')+fn(old,'_vsync_rdma_config').replace('void _vsync_rdma_config(', 'void baseline(')+fn(new,'e900_rdma_stall_rearm')+fn(new,'_vsync_rdma_config')+r'''
static void reset(void){
 memset(cur_enable,0,sizeof(cur_enable));memset(enable,0,sizeof(enable));memset(pre_enable_,0,sizeof(pre_enable_));memset(first_config,0,sizeof(first_config));memset(rdma_done,0,sizeof(rdma_done));memset(force_rdma_config,0,sizeof(force_rdma_config));memset(irq_count,0,sizeof(irq_count));memset(vsync_cfg_count,0,sizeof(vsync_cfg_count));
 vsync_rdma_handle[0]=1;vsync_rdma_handle[1]=2;resets=configs=clears=line_sets=ncall=0;rdma_watchdog_count=0;rdma_force_reset=0;rdma_reset_tigger_flag=0;debug_flag=0;gxlx2_stall_frames=20;gxlx2_stall_count=gxlx2_stall_rearms=0;config_result=1;
}
static void setup(unsigned type,unsigned mode){first_config[type]=true;cur_enable[type]=pre_enable_[type]=enable[type]=mode;}
static void run(void(*f)(int),unsigned type,bool healthy){unsigned i;for(i=0;i<45;i++){rdma_watchdog_setting(0);rdma_done[type]=healthy;f(type);}}
int main(void){
 unsigned chips[]={0x21,0x26,0x28,0x29,0x2a,0x2b,0x2e};unsigned c,m,t,n,expected[1024];
 for(c=0;c<7;c++)for(m=0;m<7;m++)for(t=0;t<2;t++){
  cpu=chips[c];reset();setup(t,m);run(baseline,t,true);n=ncall;memcpy(expected,calls,n*sizeof(unsigned));
  reset();setup(t,m);run(_vsync_rdma_config,t,true);assert(ncall==n&&!memcmp(expected,calls,n*sizeof(unsigned))&&!gxlx2_stall_rearms);
  if(cpu!=0x2a||m!=1||t!=0){
   reset();setup(t,m);run(baseline,t,false);n=ncall;memcpy(expected,calls,n*sizeof(unsigned));
   reset();setup(t,m);run(_vsync_rdma_config,t,false);assert(ncall==n&&!memcmp(expected,calls,n*sizeof(unsigned))&&!gxlx2_stall_rearms);
  }
 }
 cpu=0x2a;reset();setup(0,1);run(baseline,0,false);assert(!configs&&!resets);/* healthy OSD hides stalled video forever */
 reset();setup(0,1);run(_vsync_rdma_config,0,false);assert(configs==2&&gxlx2_stall_rearms==2&&!resets&&vsync_cfg_count[0]==2);
 reset();setup(0,1);gxlx2_stall_frames=0;run(_vsync_rdma_config,0,false);assert(!configs&&!gxlx2_stall_rearms);
 reset();setup(0,1);for(c=0;c<19;c++){rdma_watchdog_setting(0);_vsync_rdma_config(0);}assert(gxlx2_stall_count==19&&!configs);
 rdma_done[0]=true;_vsync_rdma_config(0);assert(!gxlx2_stall_count&&!configs);
 reset();setup(0,1);gxlx2_stall_frames=3;for(c=0;c<3;c++){rdma_watchdog_setting(0);_vsync_rdma_config(0);}assert(configs==1&&gxlx2_stall_rearms==1);
 reset();setup(0,1);gxlx2_stall_count=19;force_rdma_config[0]=1;_vsync_rdma_config(0);assert(configs==1&&!gxlx2_stall_rearms&&!gxlx2_stall_count);
 return 0;
}
'''
 (r/'test.c').write_text(c)
 for std in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+std,'-Wall','-Wextra','-Werror',str(r/'test.c'),'-o',str(r/'test')],check=True);subprocess.run([str(r/'test')],check=True)
 c = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
typedef unsigned u32;
#define RDMA_NUM 8
#define MAX_CONFLICT 32
#define pr_info(...) ((void)0)
struct rdma_instance_s {
    int rdma_table_size;
    int rdma_item_count;
    u32 scope_epoch;
    int rdma_write_count;
    u32 *reg_buf;
    const void *op;
    struct rdma_regs { int trigger_mask_reg, trigger_mask_reg_bitpos; } *rdma_regadr;
};
static struct rdma_device_info {
    struct rdma_instance_s rdma_ins[RDMA_NUM];
    struct {u32 adr[MAX_CONFLICT], val[MAX_CONFLICT];} rdma_reg;
} rdma_info;
static struct {int trigger_mask_len;} rdma_meson_dev;
static int rdma_lock, rdma_trace_num, clear_writes;
static u32 rdma_trace_reg[4], debug_flag;
#define spin_lock_irqsave(lock, flags) ((void)(lock), (flags) = 0)
#define spin_unlock_irqrestore(lock, flags) ((void)(lock), (void)(flags))
#define WRITE_VCBUS_REG_BITS(reg, val, p, len) ((void)(reg), (void)(p), (void)(len), assert(!(val)), ++clear_writes)
static void e900_submit_end(int handle, int kind, int reason)
{
    assert(handle == 2 && kind == 1 && reason == 3);
}
''' + fn(manager, 'rdma_check_conflict') + fn(manager, 'rdma_clear') + r'''
int main(void)
{
    u32 staged[] = {0x1d26, 42}, value = 0;
    struct rdma_instance_s *other = &rdma_info.rdma_ins[2];
    int slot;

    other->rdma_table_size = sizeof(staged);
    other->rdma_item_count = 1;
    other->reg_buf = staged;

    /* Channel index 2 is empty while the first cache slot is occupied. */
    rdma_info.rdma_reg.adr[0] = 0x1d25;
    rdma_info.rdma_reg.val[0] = 17;
    assert(rdma_check_conflict(1, staged[0], &value) && value == 42);
    assert(rdma_info.rdma_reg.adr[0] == 0x1d25 && rdma_info.rdma_reg.val[0] == 17);
    assert(rdma_info.rdma_reg.adr[1] == staged[0]);
    assert(rdma_check_conflict(1, 0x1d25, &value) && value == 17);

    /* A free slot is valid even when the channel-indexed slot is occupied. */
    memset(&rdma_info.rdma_reg, 0, sizeof(rdma_info.rdma_reg));
    rdma_info.rdma_reg.adr[2] = 0x1d25;
    assert(rdma_check_conflict(1, staged[0], &value) && value == 42);
    assert(rdma_info.rdma_reg.adr[0] == staged[0]);

    for (slot = 0; slot < MAX_CONFLICT; slot++)
        rdma_info.rdma_reg.adr[slot] = slot + 1;
    assert(!rdma_check_conflict(1, staged[0], NULL));
    for (slot = 0; slot < MAX_CONFLICT; slot++)
        assert(rdma_info.rdma_reg.adr[slot] == (u32)slot + 1);
    assert(rdma_clear(2) == -1 && !clear_writes && other->rdma_item_count == 1);
    {
        struct rdma_regs regs = {0, 0};
        other->op = &regs;
        other->rdma_regadr = &regs;
        other->rdma_write_count = 1;
        assert(rdma_clear(2) == 0 && clear_writes == 1);
        assert(other->rdma_item_count == 0 && other->rdma_write_count == 0);
        assert(!rdma_check_conflict(1, staged[0], NULL));
    }
    return 0;
}
'''
 (r/'test.c').write_text(c)
 for std in ['gnu89', 'gnu99']:
  subprocess.run([shutil.which('clang') or 'cc', '-std='+std, '-Wall', '-Wextra', '-Werror', str(r/'test.c'), '-o', str(r/'test')], check=True)
  subprocess.run([str(r/'test')], check=True)
print('PASS: RDMA uses a free conflict slot, preserves existing entries and discards staged writes on clear')
print('PASS: actual shared-watchdog starvation reproduced; independent video retry, healthy IRQ/mode/other-CPU traces unchanged, no hardware reset; ARM pending')
