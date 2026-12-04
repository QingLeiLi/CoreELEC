#!/usr/bin/env python3
"""Execute real SDIO exit/registration helpers, including the old dangling case."""
from pathlib import Path
import os,json,hashlib,re,tempfile,subprocess,shutil
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
def function(s,name):
 m=re.search(r'^(?:static )?(?:int|void) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]+'\n'
with tempfile.TemporaryDirectory(prefix='e900-sdio-lifetime-') as td:
 root=Path(td);path='BSP/sdio/sdiohal_main.c';old=(A/'sources'/path.replace('/','__')).read_bytes()
 row=next(r for r in json.loads((P/'tests/source-fixtures.json').read_text()) if r['path']==path)
 assert hashlib.sha256(old).hexdigest()==row['sha256']
 target=root/path;target.parent.mkdir(parents=True);target.write_bytes(old)
 other=root/'BSP/sleep/slp_mgr.c';other.parent.mkdir(parents=True);other.write_bytes((A/'sources/BSP__sleep__slp_mgr.c').read_bytes())
 for name in ['0003-gxlx2-wcn-wake-error-state.patch','0005-gxlx2-wcn-resume-irq-trigger.patch','0009-aml-sdio-driver-lifetime.patch']:
  subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches/wireless'/name)],check=True,stdout=subprocess.PIPE)
 new=target.read_text();scan=function(new,'sdiohal_scan_card');remove=function(new,'sdiohal_remove_card')
 assert 'sdiohal_register_bus_driver()' in scan
 assert scan.count('sdiohal_unregister_bus_driver()')==2
 assert 'sdiohal_unlock_scan_ws();\n\t\treturn ret;' in scan
 assert 'sdiohal_unregister_bus_driver()' in remove
 # Runtime AML card retention must not be changed to a physical rescan/remove.
 assert '#ifdef CONFIG_AML_BOARD\n\t/* As for amlogic platform, don\'t need to remove sdio card. */\n\treturn;\n#endif' in remove
 code=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <errno.h>
#include <string.h>
#define CONFIG_DEBUG_FS 1
#define sdiohal_info(...) ((void)0)
#define SDIOHAL_RX_EXTERNAL_IRQ 1
#define WCN_CARD_EXIST(p) (*(p))
struct sdiohal_data_t {bool flag_init;int xmit_cnt,irq_type,irq_num,gpio_num;void *sdio_dev_host;};
static struct sdiohal_data_t data,*sdiohal_data;
static int sdiohal_driver;
static bool sdiohal_driver_registered;
static int registered_bus,alive,threads,forced_error,unregs,events[16],n;
static struct sdiohal_data_t *sdiohal_get_data(void){assert(alive);return sdiohal_data;}
static int sdio_register_driver(int *d){assert(d==&sdiohal_driver);if(forced_error)return forced_error;if(registered_bus)return -EBUSY;registered_bus=1;return 0;}
static void sdio_unregister_driver(int *d){assert(d==&sdiohal_driver&&registered_bus&&alive);registered_bus=0;unregs++;events[n++]=3;}
static void sdiohal_debug_deinit(void){events[n++]=1;}
static void sdiohal_stop_thread(void){threads=0;events[n++]=2;}
static void gpio_free(int gpio){assert(gpio==17);events[n++]=4;}
static void sdiohal_misc_deinit(void){events[n++]=5;}
static void kfree(void *p){assert(p==&data);alive=0;events[n++]=6;}
static void sdiohal_unregister_bus_driver(void);
static void sdiohal_remove_card(void){
#ifndef CONFIG_AML_BOARD
 sdiohal_unregister_bus_driver();
#endif
}
'''+function(new,'sdiohal_register_bus_driver')+function(new,'sdiohal_unregister_bus_driver')+function(old.decode(),'sdiohal_exit').replace('sdiohal_exit','baseline_exit',1)+function(new,'sdiohal_exit')+r'''
static void reset(int card){memset(&data,0,sizeof(data));sdiohal_data=&data;data.flag_init=true;data.xmit_cnt=card;data.irq_type=1;data.irq_num=47;data.gpio_num=17;alive=threads=1;registered_bus=forced_error=unregs=n=0;sdiohal_driver_registered=false;}
int main(void){int cycle,saved[16],count;
 reset(1);assert(!sdiohal_register_bus_driver());baseline_exit();
#ifdef CONFIG_AML_BOARD
 assert(registered_bus&&!alive&&!unregs); /* Reproduces the original defect. */
#else
 assert(!registered_bus&&!alive&&unregs==1);
 memcpy(saved,events,sizeof(events));count=n;
 reset(1);assert(!sdiohal_register_bus_driver());sdiohal_exit();assert(n==count&&!memcmp(saved,events,n*sizeof(int)));
#endif
 for(cycle=0;cycle<8;cycle++){
  reset(cycle%2);assert(!sdiohal_register_bus_driver());
  /* A failed duplicate registration does not erase an already-owned driver. */
  assert(sdiohal_register_bus_driver()==-EBUSY);
#ifdef CONFIG_AML_BOARD
  sdiohal_exit();assert(!registered_bus&&!alive&&unregs==1&&!threads);
  assert(events[0]==1&&events[1]==2&&events[2]==3&&events[3]==4&&events[4]==5&&events[5]==6);
#else
  if(!data.xmit_cnt)sdiohal_unregister_bus_driver();
  sdiohal_exit();assert(!registered_bus&&!alive&&unregs==1);
#endif
 }
 reset(0);forced_error=-EIO;assert(sdiohal_register_bus_driver()==-EIO);
 sdiohal_exit();assert(!registered_bus&&!unregs&&!alive);
 reset(0);assert(!sdiohal_register_bus_driver());sdiohal_unregister_bus_driver();
#ifdef CONFIG_AML_BOARD
 sdiohal_unregister_bus_driver(); /* Already-clean timeout path is idempotent. */
#endif
 sdiohal_exit();assert(unregs==1&&!alive);
 (void)saved;(void)count;return 0;
}
'''
 c=root/'test.c';c.write_text(code)
 for standard in ['gnu89','gnu99']:
  for aml in [False,True]:
   subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror']+(['-DCONFIG_AML_BOARD=1'] if aml else [])+[str(c),'-o',str(root/'test')],check=True)
   subprocess.run([str(root/'test')],check=True)
print('PASS: real old exit reproduces dangling registration; fixed AML exit stops workers/unregisters before free; repeated cycles, failed/duplicate register, no-card/error cleanup and non-AML baseline; GNU89/99')
print('PENDING: full ARM module build, real unload IRQ/work races and source-patched hardware; do not hot-reload the old module')
