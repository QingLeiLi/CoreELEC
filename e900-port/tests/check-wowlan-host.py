#!/usr/bin/env python3
"""Compile actual P291 opt-in and WoWLAN callbacks. No physical wake claim."""
from pathlib import Path
import os,json,hashlib,re,subprocess,tempfile,shutil
P=Path(__file__).resolve().parents[1];A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
def function(s,name):
 m=re.search(r'^static (?:bool|void) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]
with tempfile.TemporaryDirectory(prefix='e900-wowlan-host-') as tmp:
 root=Path(tmp)
 for name in ['BSP/platform/wcn_boot.c','WIFI/cfg80211.c']:
  row=next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path']==name)
  data=(A/'sources'/name.replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
  f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
 subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches/wireless/0007-p291-wowlan-opt-in.patch')],check=True,stdout=subprocess.PIPE)
 bsp=(root/'BSP/platform/wcn_boot.c').read_text();wifi=(root/'WIFI/cfg80211.c').read_text()
 assert 'module_param(e900_wowlan_host_wake, bool, 0444);' in bsp
 assert '#if defined(CONFIG_AML_BOARD) && !defined(CONFIG_WCN_PARSE_DTS)' in bsp
 # Extract actual selection and bit configuration, not a rewritten policy.
 a=bsp.index('\tif (e900_wowlan_requested())');b=bsp.index('\n#endif',a);select=bsp[a:b]
 a=bsp.index('\tif (marlin_get_bt_wl_wake_host_en() & BIT(WL_WAKE_HOST)) {',b)
 b=bsp.index('\n\t/*',a);config=bsp[a:b]
 union=bsp[bsp.index('union wcn_sdiohal_config {'):bsp.index('union wcn_sdiohal_config {')+3000];union=union[:union.index('\n};')+3]
 program=r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <errno.h>
#define BIT(n) (1U<<(n))
#define CONFIG_AML_BOARD 1
#define CONFIG_WL_TEST 1
#define LINUX_VERSION_CODE 0x40900
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define GPIO_IRQ_LOW 0
#define WCN_INFO(...) ((void)0)
#define WCN_DEBUG(...) ((void)0)
#define WCN_ERR(...) ((void)0)
#define wl_debug(...) ((void)0)
#define pr_info(...) ((void)0)
#define WL_WAKE_HOST 1
#define SPRDWL_WOWLAN_ANY 0
#define SPRDWL_WOWLAN_MAGIC_PKT 1
#define SPRDWL_WOWLAN_DISCONNECT 2
static bool e900_wowlan_host_wake;
static int family,board,irq_level;
static int is_meson_gxlx2_cpu(void){return family;}
static int of_machine_is_compatible(const char *s){assert(!strcmp(s,"skyworth,e900v21c"));return board;}
static int wifi_irq_trigger_level(void){return irq_level;}
struct marlin_dev {unsigned bt_wl_wake_host_en;};
static struct marlin_dev dev,*marlin_dev=&dev;
static unsigned marlin_get_bt_wl_wake_host_en(void){return dev.bt_wl_wake_host_en;}
''' + union+'\n'+function(bsp,'e900_wowlan_requested')+'\nstatic unsigned apply(void){\nunion wcn_sdiohal_config sdio_cfg;sdio_cfg.val=0x8c7931;\n'+select+'\n'+config+'\nreturn sdio_cfg.val;}\n'+r'''
struct sprdwl_priv {int unused;};
struct cfg80211_wowlan {bool any,magic_pkt,disconnect;};
struct wiphy {struct cfg80211_wowlan *wowlan_config;};
static struct sprdwl_priv priv;
static struct sprdwl_priv *wiphy_priv(struct wiphy *w){(void)w;return &priv;}
static int transport_result,calls,last_subcmd;
static int sprdwl_set_wowlan(struct sprdwl_priv *p,int subcmd,void *pad,int len){assert(p==&priv&&pad==NULL&&len==0);calls++;last_subcmd=subcmd;return transport_result;}
static int e900_wowlan_last_result=-ENODATA,e900_wowlan_last_subcmd=-1;
''' + function(wifi,'e900_wowlan_record')+'\n'+function(wifi,'sprdwl_set_wakeup')+r'''
int main(void){
 int f,b,r;struct cfg80211_wowlan cfg={0};struct wiphy w={&cfg};unsigned value;
 assert(!e900_wowlan_host_wake && e900_wowlan_last_result==-ENODATA);
 for(f=0;f<2;f++)for(b=0;b<2;b++)for(r=0;r<2;r++){
  family=f;board=b;e900_wowlan_host_wake=r;irq_level=1;dev.bt_wl_wake_host_en=1;
  assert(e900_wowlan_requested()==(bool)(f&&b&&r));value=apply();
  assert(value==((f&&b&&r)?0x8ff931U:0x8c7931U));assert(dev.bt_wl_wake_host_en==((f&&b&&r)?3U:1U));
 }
 family=board=e900_wowlan_host_wake=1;irq_level=0;dev.bt_wl_wake_host_en=1;
 assert(apply()==0x8cf931U);
 transport_result=-110;cfg.magic_pkt=true;sprdwl_set_wakeup(&w,true);
 assert(calls==1 && last_subcmd==1 && e900_wowlan_last_result==-110 && e900_wowlan_last_subcmd==1);
 transport_result=0;cfg.magic_pkt=false;cfg.disconnect=true;sprdwl_set_wakeup(&w,true);
 assert(calls==2 && last_subcmd==2 && e900_wowlan_last_result==0);
 cfg.disconnect=false;cfg.any=true;sprdwl_set_wakeup(&w,true);assert(calls==3&&last_subcmd==0);
 sprdwl_set_wakeup(&w,false);assert(calls==4&&last_subcmd==0);
 w.wowlan_config=NULL;sprdwl_set_wakeup(&w,true);assert(calls==4&&e900_wowlan_last_result==-EINVAL);
 return 0;
}
'''
 c=root/'test.c';c.write_text(program)
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',str(c),'-o',str(root/'test')],check=True)
  subprocess.run([str(root/'test')],check=True)
print('PASS: real opt-in rejects other boards/CPUs, preserves disabled baseline, generates high/low CP config; actual filter callback retains errno/null guard')
print('PENDING: ARM modules, CP filter ACK and physical GPIO/M3 WoWLAN')
