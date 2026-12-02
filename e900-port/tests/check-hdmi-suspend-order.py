#!/usr/bin/env python3
"""Run real original/patched HDMI suspend ordering; no physical sink claim."""
from pathlib import Path
import json,hashlib,os,subprocess,tempfile,re,shutil
P=Path(__file__).resolve().parents[1];A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'));path='drivers/amlogic/media/vout/hdmitx/hdmi_tx_20/hw/hdmi_tx_hw.c'
def function(s,name):
 m=re.search(r'^static void '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;depth=1
 while depth:
  depth+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]
with tempfile.TemporaryDirectory(prefix='e900-hdmi-order-') as tmp:
 root=Path(tmp);f=root/path;f.parent.mkdir(parents=True);data=(A/'sources'/path.replace('/','__')).read_bytes();row=next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path']==path);assert hashlib.sha256(data).hexdigest()==row['sha256'];f.write_bytes(data);subprocess.run(['git','init','--quiet',str(root)],check=True)
 for patch in sorted((P/'patches/linux').glob('*.patch')):
  if patch.name.startswith('0061-'):continue
  subprocess.run(['git','-C',str(root),'apply','--include='+path,str(patch)],check=True,stderr=subprocess.PIPE)
 before=f.read_text();a=before.index('\t\t\tunsigned int pll_cntl = P_HHI_HDMI_PLL_CNTL;',before.index('static int hdmitx_cntl('));b=before.index('\n\t\t}',a);original=before[a:b]
 subprocess.run(['git','-C',str(root),'apply',str(P/'patches/linux/0061-gxlx2-hdmi-suspend-phy-order.patch')],check=True)
 after=f.read_text();helper=function(after,'e900_hdmi_suspend_link')
 start=after.index('/* Diagnostic receiver-compatibility isolation;');end=after.index('\n\n',after.index(helper,start)+len(helper))+2
 normalized=after[:start]+after[end:];normalized=normalized.replace('\t\t\te900_hdmi_suspend_link(hdev);',original)
 assert normalized==before,'Changed other control/reset paths'
 program=r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#define P_HHI_HDMI_PLL_CNTL 10
#define P_ANACTRL_HDMIPLL_CTRL0 20
#define MESON_CPU_ID_GXL 2
#define MESON_CPU_ID_G12A 4
#define MESON_CPU_ID_SC2 6
#define HW ""
#define READ_ONCE(x) (x)
#define pr_info(...) ((void)0)
struct hdmitx_dev {int chip_type,gxlx2_direct_hdmi;};
struct event {unsigned kind,reg,value,bit,len;};
static struct event events[8];static int n,family;
static bool gxlx2_suspend_phy_first;
static int is_meson_gxlx2_cpu(void){return family;}
static void hd_set_reg_bits(unsigned r,unsigned v,unsigned b,unsigned l){events[n++]=(struct event){1,r,v,b,l};}
static void udelay(unsigned us){events[n++]=(struct event){2,0,us,0,0};}
static void hdmi_phy_suspend(void){events[n++]=(struct event){3,0,0,0,0};}
'''+helper+'\nstatic void baseline(struct hdmitx_dev *hdev) {\n'+original+r'''
}
int main(void){
 struct hdmitx_dev h;struct event expected[8];int f,c,d,enabled,i;
 for(f=0;f<2;f++)for(c=0;c<8;c++)for(d=0;d<2;d++)for(enabled=0;enabled<2;enabled++){
  family=f;h.chip_type=c;h.gxlx2_direct_hdmi=d;gxlx2_suspend_phy_first=enabled;
  n=0;memset(events,0,sizeof(events));baseline(&h);assert(n==4);memcpy(expected,events,sizeof(expected));
  n=0;memset(events,0,sizeof(events));e900_hdmi_suspend_link(&h);assert(n==4);
  if(f&&c==MESON_CPU_ID_GXL&&d&&enabled){
   assert(events[0].kind==3);for(i=0;i<3;i++)assert(memcmp(&events[i+1],&expected[i],sizeof(expected[i]))==0);
  }else assert(memcmp(events,expected,sizeof(events))==0);
 }
 return 0;
}
'''
 cfile=root/'test.c';cfile.write_text(program)
 for std in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+std,'-Wall','-Wextra','-Werror',str(cfile),'-o',str(root/'test')],check=True);subprocess.run([str(root/'test')],check=True)
 print('PASS: 64 real suspend order cases preserve original by default/non-target; opt-in only moves PHY before unchanged PLL writes/delay; other control paths identical')
 print('PENDING: ARM build, wire-level timing and physical legacy TV outcome')
