#!/usr/bin/env python3
"""Compile real opt-in shutdown and baseline; no device or power transition."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,tempfile
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
path='drivers/net/ethernet/stmicro/stmmac/dwmac-meson.c'
def fixture(path):
 b=(A/'sources'/path.replace('/','__')).read_bytes()
 row=next(r for r in json.loads((P/'tests/source-fixtures.json').read_text()) if r['path']==path)
 assert hashlib.sha256(b).hexdigest()==row['sha256']
 return b

def function(s,name):
 m=re.search(r'^(?:static )?(?:bool|void|int) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());i=a+1;d=1
 while d:d+=(s[i]=='{')-(s[i]=='}');i+=1
 return s[m.start():i]
with tempfile.TemporaryDirectory(prefix='e900-poweroff-') as tmp:
 r=Path(tmp);f=r/path;f.parent.mkdir(parents=True);f.write_bytes(fixture(path))
 subprocess.run(['git','init','-q',str(r)],check=True)
 patch=P/'patches/linux/0064-e900-poweroff-wol-opt-in.patch'
 subprocess.run(['git','-C',str(r),'apply',str(patch)],check=True)
 old=fixture(path).decode();new=f.read_text()
 # All regular suspend/resume bodies remain exactly pinned upstream.
 for name in ['meson6_dwmac_suspend','meson6_dwmac_resume']:
  assert function(new,name)==function(old,name)
 assert 'static bool e900_poweroff_wol;' in new
 assert 'module_param(e900_poweroff_wol, bool, 0644);' in new
 helper=function(new,'e900_poweroff_wol_ready')
 shutdown=function(new,'meson6_dwmac_shutdown')
 baseline=function(old,'meson6_dwmac_shutdown').replace('meson6_dwmac_shutdown','baseline_shutdown',1)
 # Reverse patch must reproduce the entire baseline, not just selected bodies.
 subprocess.run(['git','-C',str(r),'apply','--reverse',str(patch)],check=True)
 assert f.read_bytes()==fixture(path)
 c=r/'test.c'
 c.write_text(r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
#define WAKE_MAGIC 32
#define SYSTEM_POWER_OFF 4
static int system_state;
#define dev_info(d,...) ((void)(d),(void)snprintf(last_log,sizeof(last_log),__VA_ARGS__))
#define pr_info(...) ((void)0)
#define IS_ERR_OR_NULL(x) (!(x))
struct device_node {int dummy;};
struct device {struct device_node *of_node;};
struct platform_device {struct device dev;};
struct net_device {struct phy_device *phydev;};
struct phy_driver {void (*remove)(struct phy_device *);};
struct phy_device {u32 phy_id;struct phy_driver *drv;};
struct plat_stmmacenet_data {void *suspend,*exit;};
struct stmmac_priv {struct phy_device *phydev;struct device *device;u32 wolopts;struct plat_stmmacenet_data *plat;};
struct pinctrl {int dummy;};struct pinctrl_state {int dummy;};
static bool e900_poweroff_wol;
static unsigned support_internal_phy_wol,is_internal_phy;
static int family,root_present,board_ok,board_prop,internal_prop,internal_value,running,wakeup,refs;
static int events[16],n,quiesce_ret;
static char last_log[256];
static struct device_node root;
static struct pinctrl pin;
static struct pinctrl_state pinstate;
static struct platform_device pdev;
static struct phy_driver driver;
static struct phy_device phy;
static struct net_device net;
static struct plat_stmmacenet_data plat;
static struct stmmac_priv priv;
static int is_meson_gxlx2_cpu(void){return family;}
static struct device_node *of_find_node_by_path(const char *p){assert(!strcmp(p,"/"));if(!root_present)return 0;refs++;return &root;}
static int of_property_read_string(struct device_node *p,const char *k,const char **v){assert(p==&root&&!strcmp(k,"coreelec-dt-id"));*v=board_ok?"gxlx2_p291_1g_e900v21c":"other";return board_prop;}
static int of_property_read_u32(struct device_node *p,const char *k,u32 *v){assert(p==&root&&!strcmp(k,"internal_phy"));*v=internal_value;return internal_prop;}
static void of_node_put(struct device_node *p){assert(p==&root);refs--;}
static int netif_running(struct net_device *p){assert(p==&net);return running;}
static int device_may_wakeup(struct device *p){assert(p==&pdev.dev);return wakeup;}
static struct net_device *platform_get_drvdata(struct platform_device *p){assert(p==&pdev);return &net;}
static struct stmmac_priv *netdev_priv(struct net_device *p){assert(p==&net);return &priv;}
static struct pinctrl *devm_pinctrl_get(struct device *p){assert(p==&pdev.dev);events[n++]=1;return &pin;}
static struct pinctrl_state *pinctrl_lookup_state(struct pinctrl *p,const char *s){assert(p==&pin&&!strcmp(s,"internal_gpio_pins"));return &pinstate;}
static void pinctrl_select_state(struct pinctrl *p,struct pinctrl_state *s){assert(p==&pin&&s==&pinstate);events[n++]=2;}
static void devm_pinctrl_put(struct pinctrl *p){assert(p==&pin);events[n++]=3;}
static void dwmac_meson_disable_analog(struct device *p){assert(p==&pdev.dev);events[n++]=4;}
static void remove_phy(struct phy_device *p){assert(p==&phy);events[n++]=5;}
static void genphy_suspend(struct phy_device *p){assert(p==&phy);events[n++]=6;}
static int stmmac_pltfr_suspend(struct device *p){assert(p==&pdev.dev);events[n++]=7;return quiesce_ret;}
'''+'\n'+helper+'\n'+baseline+'\n'+shutdown+r'''
static void reset(void){
 system_state=SYSTEM_POWER_OFF;
 e900_poweroff_wol=true;family=root_present=board_ok=running=wakeup=internal_value=1;
 board_prop=internal_prop=0;support_internal_phy_wol=1;is_internal_phy=1;
 refs=n=0;quiesce_ret=0;driver.remove=remove_phy;
 phy.phy_id=0x01814400;phy.drv=&driver;net.phydev=&phy;
 pdev.dev.of_node=&root;plat.suspend=plat.exit=0;
 priv.phydev=&phy;priv.device=&pdev.dev;priv.wolopts=WAKE_MAGIC;priv.plat=&plat;
}
int main(void){int bits,k,expected[16],count,allow;
 /* Independent guard bits; reject every unsafe combination. */
 for(bits=0;bits<4096;bits++){
  reset();e900_poweroff_wol=!!(bits&1);family=!!(bits&2);root_present=!!(bits&4);
  board_ok=!!(bits&8);internal_value=!!(bits&16);support_internal_phy_wol=!!(bits&32);
  if(!(bits&64))priv.phydev=net.phydev=0;
  phy.phy_id=(bits&128)?0x01814400:0x01803301;
  running=!!(bits&256);wakeup=!!(bits&512);priv.wolopts=(bits&1024)?WAKE_MAGIC:0;
  if(!(bits&2048))phy.drv=0;
  /* baseline also requires a driver if phy exists; its null-driver case is
   * an upstream precondition violation, tested only in the new guard. */
  allow=bits==4095;
  assert(e900_poweroff_wol_ready(&pdev,&net,&priv)==allow);assert(refs==0);
  if(priv.phydev&&!phy.drv)continue;
  baseline_shutdown(&pdev);count=n;memcpy(expected,events,sizeof(events));n=0;
  meson6_dwmac_shutdown(&pdev);assert(refs==0);
  if(allow){assert(n==1&&events[0]==7);}else{assert(n==count);for(k=0;k<n;k++)assert(events[k]==expected[k]);}
 }
 for(k=0;k<5;k++){
  reset();if(k==0)board_prop=-1;if(k==1)internal_prop=-1;
  if(k==2)internal_value=2;if(k==3)plat.suspend=&root;if(k==4)plat.exit=&root;
  assert(!e900_poweroff_wol_ready(&pdev,&net,&priv));assert(refs==0);
 }
 for(k=0;k<4;k++){reset();system_state=k;assert(!e900_poweroff_wol_ready(&pdev,&net,&priv));}
 /* Normal userspace shutdown may close the interface before device_shutdown:
  * stmmac_release clears priv->phydev. Reject without dereferencing it and
  * report the actual lifecycle state rather than an unexplained rejection.
  * Legacy GXL setup leaves is_internal_phy=0; this differs from the DT flag.
  */
 reset();running=0;priv.phydev=net.phydev=0;is_internal_phy=0;
 meson6_dwmac_shutdown(&pdev);
 assert(n==1&&events[0]==7); /* original platform suspend, no analog/remove */
 assert(strstr(last_log,"running=0 phy=0 drv=0"));
 assert(strstr(last_log,"wake=1 wol=0x20 internal_wol=1 callbacks=0/0"));
 reset();quiesce_ret=-5;meson6_dwmac_shutdown(&pdev);assert(n==1&&events[0]==7);assert(strstr(last_log,"ret=-5"));
 return 0;
}
''')
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',str(c),'-o',str(r/'test')],check=True)
  subprocess.run([str(r/'test')],check=True)
print('PASS: actual shutdown vs pinned baseline, 4096 guard states, DT errors, callback exclusion and quiesce error; GNU89/99')
print('PENDING: ARM kernel build, shutdown network ordering, actual PHY retention, BL poweroff wait/reset and physical Magic wake')
