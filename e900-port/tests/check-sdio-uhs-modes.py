#!/usr/bin/env python3
"""Real SDIO speed selector with pinned constants; model CCCR accesses/clock.

No claim about electrical voltage, tuning, firmware or physical UHS success.
"""
import hashlib,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
PORT=Path(__file__).resolve().parents[1]
AUDIT=Path(os.environ.get('E900_AUDIT_ROOT',PORT.parent/'coreelec-audit'))
NAME='drivers/mmc/core/sdio.c'
def function(s,n):
 m=re.search(r'^static (?:int|unsigned int) '+n+r'\([^;]*?\)\s*\{',s,re.M);assert m,n
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]+'\n'
def fixture(n):
 row=next(r for r in json.loads((PORT/'tests/source-fixtures.json').read_text()) if r['repo']=='CoreELEC/linux-amlogic' and r['path']==n)
 data=(AUDIT/'sources'/n.replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256'];return data.decode()
with tempfile.TemporaryDirectory(prefix='e900-sdio-modes-') as t:
 root=Path(t);original=fixture(NAME);p=root/NAME;p.parent.mkdir(parents=True);p.write_text(original)
 subprocess.run(['git','apply',str(PORT/'patches/linux/0054-gxlx2-sdio-lower-uhs-modes.patch')],cwd=root,check=True);after=p.read_text()
 assert after.index('gxlx2_sdio_lower_uhs_modes(data)')>after.index('if (mmc_host_uhs(card->host))')
 definitions=[]
 for n in ['include/linux/mmc/host.h','include/linux/mmc/card.h','include/linux/mmc/sdio.h']:
  for line in fixture(n).splitlines():
   if re.match(r'^#define\s+(?:MMC_CAP_UHS_|MMC_TIMING_UHS_|UHS_|SD_MODE_UHS_|SDIO_UHS_|SDIO_SPEED_|SDIO_CCCR_SPEED\b)',line):
    definitions.append(line)
 prelude=r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <errno.h>
typedef unsigned char u8;
#define CONFIG_AMLOGIC_MMC 1
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define MMC_CHIP_G12A 1
#define MMC_CHIP_SM1 2
#define MMC_CHIP_SC2 3
static int family,io_error,io_calls;
static unsigned char speed_reg;
static int is_meson_gxlx2_cpu(void){return family;}
struct chip {int chip_type;};
struct amlsd_host {struct chip *data;};
struct amlsd_platform {struct amlsd_host *host;};
struct mmc_host {unsigned caps,timing,clock;struct amlsd_platform pdata;};
struct mmc_card {struct mmc_host *host;struct {unsigned sd3_bus_mode,uhs_max_dtr;} sw_caps;struct {unsigned vendor;}cis;unsigned sd_bus_speed;};
static struct {int m_use_flag;unsigned m_uhs_max_dtr;} aWifi_clk[]={{0,0}};
static void *mmc_priv(struct mmc_host *h){return &h->pdata;}
static int mmc_io_rw_direct(struct mmc_card *c,int w,int f,unsigned a,unsigned char v,unsigned char *out){
 (void)c;(void)f;(void)a;io_calls++;if(io_error==io_calls)return -EIO;
 if(w)speed_reg=v;else *out=speed_reg;return 0;
}
static void mmc_set_timing(struct mmc_host *h,unsigned t){h->timing=t;}
static void mmc_set_clock(struct mmc_host *h,unsigned v){h->clock=v>50000000?50000000:v;}
'''+ '\n'.join(definitions)+r'''
static int mmc_host_uhs(struct mmc_host *h){return h->caps&(MMC_CAP_UHS_SDR12|MMC_CAP_UHS_SDR25|MMC_CAP_UHS_SDR50|MMC_CAP_UHS_SDR104|MMC_CAP_UHS_DDR50);}
'''
 code=prelude+function(after,'gxlx2_sdio_lower_uhs_modes')+function(original,'sdio_set_bus_speed_mode').replace('sdio_set_bus_speed_mode(','select_before(',1)+function(after,'sdio_set_bus_speed_mode').replace('sdio_set_bus_speed_mode(','select_after(',1)+r'''
struct result {int rc;unsigned timing,clock,dtr,bus,reg,calls;};
static struct result execute(int patched,unsigned modes,unsigned caps){
 struct chip chip={0};struct amlsd_host ah={&chip};struct mmc_host h={caps,0,400000,{&ah}};
 struct mmc_card c={&h,{modes,0},{0},0};struct result r;
 memset(&r,0,sizeof(r));speed_reg=0;io_calls=0;r.rc=patched?select_after(&c):select_before(&c);
 r.timing=h.timing;r.clock=h.clock;r.dtr=c.sw_caps.uhs_max_dtr;r.bus=c.sd_bus_speed;r.reg=speed_reg;r.calls=io_calls;return r;
}
int main(void){
 unsigned ad,caps,i;unsigned cap_bits[]={MMC_CAP_UHS_SDR12,MMC_CAP_UHS_SDR25,MMC_CAP_UHS_SDR50,MMC_CAP_UHS_SDR104,MMC_CAP_UHS_DDR50};
 struct result a,b;unsigned modes;
 /* Every other CPU's selector and all observed bus/clock effects stay equal. */
 family=0;io_error=0;
 for(ad=0;ad<32;ad++)for(i=0;i<32;i++){
  unsigned j;caps=0;for(j=0;j<5;j++)if(i&(1u<<j))caps|=cap_bits[j];
  assert(gxlx2_sdio_lower_uhs_modes(ad)==0);a=execute(0,ad,caps);b=execute(1,ad,caps);assert(!memcmp(&a,&b,sizeof(a)));
 }
 family=1;
 assert(gxlx2_sdio_lower_uhs_modes(0)==0);
 assert(gxlx2_sdio_lower_uhs_modes(SDIO_UHS_SDR50)==(SD_MODE_UHS_SDR12|SD_MODE_UHS_SDR25));
 assert(gxlx2_sdio_lower_uhs_modes(SDIO_UHS_SDR104)==(SD_MODE_UHS_SDR12|SD_MODE_UHS_SDR25|SD_MODE_UHS_SDR50));
 assert(gxlx2_sdio_lower_uhs_modes(SDIO_UHS_DDR50)==(SD_MODE_UHS_SDR12|SD_MODE_UHS_SDR25|SD_MODE_UHS_SDR50));
 modes=SD_MODE_UHS_SDR104;
 a=execute(0,modes,MMC_CAP_UHS_SDR25);assert(a.clock==400000 && a.timing==0);
 modes|=gxlx2_sdio_lower_uhs_modes(SDIO_UHS_SDR104);
 b=execute(1,modes,MMC_CAP_UHS_SDR25);assert(!b.rc && b.timing==MMC_TIMING_UHS_SDR25 && b.clock==50000000);
 a=execute(0,modes,MMC_CAP_UHS_SDR12);assert(a.clock==400000);
 b=execute(1,modes,MMC_CAP_UHS_SDR12);assert(!b.rc && b.timing==MMC_TIMING_UHS_SDR12 && b.clock==25000000);
 for(i=1;i<=2;i++){io_error=i;b=execute(1,modes,MMC_CAP_UHS_SDR25);assert(b.rc==-EIO && b.clock==400000);}
 io_error=0;b=execute(1,0,0);assert(b.clock==400000 && b.calls==0);
 return 0;
}
'''
 c=root/'test.c';c.write_text(code)
 subprocess.run([shutil.which('clang') or 'cc','-std=gnu99','-Wall','-Wextra','-Werror','-Wno-sign-compare',str(c),'-o',str(root/'test')],check=True)
 subprocess.run([str(root/'test')],check=True)
 print('PASS: real SDIO selector reproduces 400kHz fallback; patched SDR25/12 commits valid host clocks with pinned constants')
 print('PASS: 1024 other-family cases unchanged; CCCR access errors propagate and no-UHS path is untouched')
 print('PENDING: full ARM build and physical SDR25/12 voltage/timing/network validation')
