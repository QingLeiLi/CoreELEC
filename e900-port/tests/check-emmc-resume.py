#!/usr/bin/env python3
"""Compile real MMC resume functions; errno/state and safe snapshot boundaries."""
from pathlib import Path
import tempfile,subprocess,shutil,re,os,hashlib,json
P=Path(__file__).resolve().parents[1];A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
def function(s,name):
 m=re.search(r'^static (?:int|void) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;depth=1
 while depth:
  depth+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]+'\n'
with tempfile.TemporaryDirectory(prefix='e900-emmc-resume-') as tmp:
 root=Path(tmp);row=next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path']=='drivers/mmc/core/mmc.c');data=(A/'sources/drivers__mmc__core__mmc.c').read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
 f=root/row['path'];f.parent.mkdir(parents=True);f.write_bytes(data)
 g=root/'drivers/amlogic/mmc/aml_sd_emmc.c';g.parent.mkdir(parents=True,exist_ok=True);g.write_bytes((A/'sources/drivers__amlogic__mmc__aml_sd_emmc.c').read_bytes())
 subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches/linux/0060-gxlx2-emmc-resume-result.patch')],check=True,stdout=subprocess.PIPE)
 v3=root/'drivers/amlogic/mmc/aml_sd_emmc_v3.c';v3.write_bytes((A/'sources/drivers__amlogic__mmc__aml_sd_emmc_v3.c').read_bytes())
 subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches/linux/0063-gxlx2-emmc-v3-contract.patch')],check=True,stdout=subprocess.PIPE)
 first=g.read_text();index=first.index('e900-emmc: first-error');assert first.rfind('if ((host->error_flag == 0)',0,index)>0
 assert index<first.index('rx_phase = clkc->rx_phase;',index)
 s=f.read_text();body=function(s,'_mmc_resume');caller=function(s,'mmc_resume');helper=function(s,'e900_emmc_resume_state')
 assert body.index('mmc_power_up(')<body.index('e900_emmc_resume_state(')<body.index('mmc_hw_reset(')
 prefix=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdarg.h>
#include <stddef.h>
#define BUG_ON(x) assert(!(x))
#define MMC_CAP_RUNTIME_RESUME 4
#define SD_EMMC_CLOCK 0
#define SD_EMMC_DELAY 4
#define SD_EMMC_ADJUST 8
#define SD_EMMC_CFG 68
struct amlsd_host {int ctrl_ver;char *base;};
struct amlsd_platform {struct amlsd_host *host;unsigned clkc;int bus_width;};
struct mmc_card {unsigned ocr;bool suspended;int dev;};
struct mmc_host {struct mmc_card *card;struct amlsd_platform pdata;unsigned actual_clock,caps;struct {unsigned clock,bus_width,timing;} ios;};
static int family,reset_error,claimed,powered,reset_calls,active_calls,busy_calls,enable_calls,reads,logs;
static int is_meson_gxlx2_cpu(void){return family;}
static struct amlsd_platform *mmc_priv(struct mmc_host *h){return &h->pdata;}
static int mmc_card_suspended(struct mmc_card *c){return c->suspended;}
static void mmc_card_clr_suspended(struct mmc_card *c){c->suspended=false;}
static void mmc_claim_host(struct mmc_host *h){(void)h;claimed++;}
static void mmc_release_host(struct mmc_host *h){(void)h;claimed--;}
static void mmc_power_up(struct mmc_host *h,unsigned ocr){(void)h;(void)ocr;assert(claimed);powered++;}
static int mmc_hw_reset(struct mmc_host *h){(void)h;assert(powered);reset_calls++;return reset_error;}
static int mmc_init_card(struct mmc_host *h,unsigned ocr,struct mmc_card *c){(void)ocr;(void)c;return mmc_hw_reset(h);}
static void pm_runtime_set_active(int *d){(void)d;active_calls++;}
static void pm_runtime_mark_last_busy(int *d){(void)d;busy_calls++;}
static void pm_runtime_enable(int *d){(void)d;enable_calls++;}
static unsigned readl(const void *p){(void)p;assert(claimed&&powered);reads++;return 0;}
static void pr_info(const char *fmt,...) __attribute__((format(printf,1,2)));
static void pr_info(const char *fmt,...){(void)fmt;logs++;}
'''
 program=prefix+'\n#ifdef CONFIG_AMLOGIC_MMC\n'+helper+'#endif\n'+body+caller+r'''
int main(void){
 struct mmc_card card;struct mmc_host h;struct amlsd_host ctl;char regs[72];int f,e,v,susp;
 ctl.base=regs;h.card=&card;h.pdata.host=&ctl;h.pdata.clkc=0x1001254;h.pdata.bus_width=1;h.actual_clock=49800000;h.ios.clock=50000000;h.ios.bus_width=2;h.ios.timing=1;h.caps=0;card.ocr=1;
 for(f=0;f<2;f++)for(e=-5;e<=0;e+=5)for(v=2;v<=3;v++)for(susp=0;susp<2;susp++){
  family=f;reset_error=e;ctl.ctrl_ver=v;card.suspended=susp;claimed=powered=reset_calls=active_calls=busy_calls=enable_calls=reads=logs=0;
  #ifdef CONFIG_AMLOGIC_MMC
  assert(mmc_resume(&h)==((f&&susp)?e:0));
  assert(reset_calls==susp&&claimed==0&&enable_calls==1);
  assert(card.suspended==(bool)(f&&susp&&e));
  assert(active_calls==!(f&&susp&&e)&&busy_calls==active_calls);
  assert(reads==((f&&susp)?((v==2?4:5)*(e?1:2)):0));
  #else
  assert(_mmc_resume(&h)==(susp?e:0));assert(!card.suspended&&claimed==0);
  assert(mmc_resume(&h)==0&&enable_calls==1);
  #endif
 }
 #ifdef CONFIG_AMLOGIC_MMC
 h.caps=MMC_CAP_RUNTIME_RESUME;card.suspended=true;reset_calls=active_calls=busy_calls=enable_calls=0;
 assert(mmc_resume(&h)==0);assert(reset_calls==0&&active_calls==0&&busy_calls==0&&enable_calls==1&&card.suspended);
 #endif
 return 0;
}
'''
 # In non-Amlogic builds the snapshot-only stubs are deliberately unused.
 c=root/'test.c';c.write_text(program)
 for standard in ['gnu89','gnu99']:
  for config in [[],['-DCONFIG_AMLOGIC_MMC=1']]:
   subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror','-Wno-unused-function']+config+[str(c),'-o',str(root/'test')],check=True)
   subprocess.run([str(root/'test')],check=True)
 print('PASS: actual MMC resume preserves failure/suspended/runtime state, snapshots only powered host with V2/V3-specific layouts; other family/config paths preserved')
 print('PENDING: ARM compilation and physical eMMC resume/CRC cause verification')
