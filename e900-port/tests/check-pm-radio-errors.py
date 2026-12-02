#!/usr/bin/env python3
"""Execute patched one-shot timer and CP wake error paths; no hardware PM."""
from pathlib import Path
import hashlib, json, os, re, shutil, subprocess, tempfile

P = Path(__file__).resolve().parents[1]
A = Path(os.environ.get('E900_AUDIT_ROOT', P.parent/'coreelec-audit'))


def function(text, name):
    m = re.search(r'^(?:static )?(?:int|void) '+name+r'\([^;]*?\)\s*\{', text, re.M)
    assert m, name
    a = text.index('{', m.start()); b = a+1; depth = 1
    while depth:
        depth += (text[b] == '{')-(text[b] == '}'); b += 1
    return text[m.start():b]+'\n'


with tempfile.TemporaryDirectory(prefix='e900-pm-radio-') as temporary:
    root = Path(temporary)
    files = ['drivers/amlogic/pm/gx_pm.c', 'BSP/sleep/slp_mgr.c', 'BSP/sdio/sdiohal_main.c']
    rows = json.loads((P/'tests/source-fixtures.json').read_text())
    for n in files:
        data = (A/'sources'/n.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == next(x['sha256'] for x in rows if x['path'] == n)
        f = root/n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data)
    for n in ['linux/0055-gxlx2-suspend-result.patch', 'linux/0057-gxlx2-pm-timeout-diagnostics.patch',
              'linux/0058-gxlx2-one-shot-wake-deadline.patch', 'wireless/0003-gxlx2-wcn-wake-error-state.patch']:
        subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches'/n)],check=True,stdout=subprocess.PIPE)
    pm = (root/files[0]).read_text(); slp = (root/files[1]).read_text(); main = (root/files[2]).read_text()
    timer = r'''
#include <assert.h>
#include <stdbool.h>
static int soc, sys_time_out, debug_value, debug_reg, resume_reason;
static int is_meson_gxlx2_cpu(void){return soc;}
static void writel_relaxed(int value,int reg){(void)reg;debug_value=value;}
static int get_resume_reason(void){return 10;}
static void set_resume_method(int value){resume_reason=value;}
''' + function(pm,'gx_pm_syscore_suspend') + function(pm,'gx_pm_syscore_resume') + r'''
int main(void){
 soc=1;sys_time_out=45;debug_value=99;gx_pm_syscore_suspend();assert(debug_value==45);
 gx_pm_syscore_resume();assert(sys_time_out==0&&debug_value==0&&resume_reason==10);
 debug_value=45;gx_pm_syscore_suspend();assert(debug_value==0);
 soc=0;sys_time_out=0;debug_value=77;gx_pm_syscore_suspend();assert(debug_value==77);
 gx_pm_syscore_resume();assert(debug_value==77);
 soc=0;sys_time_out=9;gx_pm_syscore_suspend();assert(debug_value==9);
 return 0;
}
'''
    wake = r'''
#include <assert.h>
#include <stdbool.h>
#include <errno.h>
typedef int ktime_t;
enum slp_subsys {SUBSYS_MAX=9};
#define STAY_SLPING 1
#define STAY_AWAKING 0
#define NSEC_PER_MSEC 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(4,9,269)
#define SLEEP_STATUS_FLAG 255
#define BTWF_IN_DEEPSLEEP 1
#define BTWF_IN_DEEPSLEEP_XLT_ON 2
#define REG_BTWF_SLP_STS 3
#define atomic_read(p) (*(p))
#define atomic_set(p,v) (*(p)=(v))
#define SLP_MGR_ERR(...) ((void)0)
#define SLP_MGR_INFO(...) ((void)0)
static struct {int cp2_state,wakeup_lock;} slp_mgr;
static int soc, send_error, read_error, status, tick, sends, reads, dumps;
static int is_meson_gxlx2_cpu(void){return soc;}
static void mutex_lock(int *p){assert(!*p);*p=1;}
static void mutex_unlock(int *p){assert(*p);*p=0;}
static int ap_wakeup_cp(void){sends++;return send_error;}
static int ktime_get(void){return tick++;}
static int ktime_add_ns(int a,int b){return a+b;}
static int ktime_after(int a,int b){return a>b;}
static void usleep_range(int a,int b){(void)a;(void)b;}
static int sprdwcn_bus_aon_readb(int reg,unsigned char *v){(void)reg;reads++;if(read_error)return read_error;*v=status;return 0;}
static void sdiohal_dump_aon_reg(void){dumps++;}
''' + function(slp,'slp_mgr_wakeup') + r'''
static void reset(void){soc=1;send_error=read_error=tick=sends=reads=dumps=0;status=0;slp_mgr.cp2_state=STAY_SLPING;slp_mgr.wakeup_lock=0;}
int main(void){
 reset();assert(slp_mgr_wakeup(SUBSYS_MAX)==0);assert(sends==1&&reads==1&&slp_mgr.cp2_state==STAY_AWAKING&&!slp_mgr.wakeup_lock);
 reset();send_error=-EIO;assert(slp_mgr_wakeup(SUBSYS_MAX)==-EIO);assert(!reads&&slp_mgr.cp2_state==STAY_SLPING&&!slp_mgr.wakeup_lock);
 send_error=0;assert(slp_mgr_wakeup(SUBSYS_MAX)==0&&sends==2);
 reset();status=BTWF_IN_DEEPSLEEP;assert(slp_mgr_wakeup(SUBSYS_MAX)==-1);assert(dumps==1&&slp_mgr.cp2_state==STAY_SLPING&&!slp_mgr.wakeup_lock);
 status=0;assert(slp_mgr_wakeup(SUBSYS_MAX)==0&&sends==2);
 reset();read_error=-EIO;assert(slp_mgr_wakeup(SUBSYS_MAX)==-1);assert(dumps==1&&slp_mgr.cp2_state==STAY_SLPING);
 reset();soc=0;status=BTWF_IN_DEEPSLEEP;assert(slp_mgr_wakeup(SUBSYS_MAX)==-1);assert(slp_mgr.cp2_state==STAY_AWAKING);
 reset();soc=0;send_error=-EIO;assert(slp_mgr_wakeup(SUBSYS_MAX)==0&&reads==1);
 reset();slp_mgr.cp2_state=STAY_AWAKING;assert(slp_mgr_wakeup(SUBSYS_MAX)==0&&!sends&&!reads);
 return 0;
}
'''
    # Actual wake/clock-restoration block from resume, tested independently of
    # the much larger peripheral mock. Failure must not skip clock restoration.
    start = main.index('#if (defined CONFIG_WCN_SLP)', main.index('static int sdiohal_resume('))
    end = main.index('\n#ifdef CONFIG_WCN_RESUME_KEEPPWR_RESETSDIO', start)
    block = main[start:end]
    full = function(main, 'sdiohal_resume')
    assert full.index('enable_irq(p_data->irq_num)') < full.index('if (e900_cp_wake_error < 0)') < full.index('power_notify(chn, true)')
    assert 'return ret;' not in block
    resume = r'''
#include <assert.h>
#define CONFIG_WCN_SLP 1
#define CONFIG_AML_BOARD 1
#define SUBSYS_MAX 9
#define atomic_read(p) (*(p))
#define sdiohal_info(...) ((void)0)
#define sdiohal_err(...) ((void)0)
static struct {int cp2_state;} manager;
static int soc, wake_ret, clocks[2], clock_count, continued;
static int is_meson_gxlx2_cpu(void){return soc;}
static int slp_mgr_wakeup(int s){assert(s==9);return wake_ret;}
static void udelay(int t){(void)t;}
static void sdio_clk_always_on(int on){assert(clock_count<2);clocks[clock_count++]=on;}
static int resume_block(void){int ret=0;int e900_cp_wake_error=0;
''' + block + r'''
continued++;return e900_cp_wake_error;
}
int main(void)
{
 int family, err;

 for (family = 0; family < 2; family++) {
  for (err = -1; err <= 0; err++) {
   soc = family;
   wake_ret = err;
   clock_count = continued = 0;
   assert(resume_block() == (family ? err : 0));
   assert(clock_count == 2 && clocks[0] == 1 && clocks[1] == 0);
   assert(continued == 1);
  }
 }
 return 0;
}
'''
    resume = resume.replace('static struct {int cp2_state;} manager;','')
    # Logging is compiled out by mocks above; no artificial unused manager.
    for label, code in [('timer',timer),('wake',wake),('resume',resume)]:
        c = root/(label+'.c'); c.write_text(code)
        for standard in ['gnu89','gnu99']:
            subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror','-Wno-unused-parameter',str(c),'-o',str(root/'test')],check=True)
            subprocess.run([str(root/'test')],check=True)
print('PASS: real one-shot timer, CP request/read/timeout retry state, legacy behavior and resume clock restoration')
print('PENDING: ARM compilation and actual Wi-Fi/BT ACK restoration; these error fixes do not prove controller recovery')
