#!/usr/bin/env python3
"""Compile the real patched PM callback/status getter; no HCI or PM on hardware."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT=Path(__file__).resolve().parents[1]
AUDIT=Path(os.environ.get('E900_AUDIT_ROOT',PORT.parent/'coreelec-audit'))

def function(text,name):
    match=re.search(r'^(?:static )?int '+name+r'\([^;]*?\)\s*\{',text,re.M)
    assert match,name
    start=text.index('{',match.start());end=start+1;depth=1
    while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[match.start():end]+'\n'

with tempfile.TemporaryDirectory(prefix='e900-bt-pm-') as temporary:
    root=Path(temporary)
    rows=json.loads((PORT/'tests/source-fixtures.json').read_text())
    for name in ['BT/tty-sdio/hci.c','BT/tty-sdio/sdio.c','BT/tty-sdio/include/hci.h']:
        row=next(r for r in rows if r['repo']=='CoreELEC/uwe5631-aml' and r['path']==name)
        data=(AUDIT/'sources'/name.replace('/','__')).read_bytes()
        assert hashlib.sha256(data).hexdigest()==row['sha256']
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    for patch in ['0002-gxlx2-hci-bounded-wait.patch','0004-gxlx2-bt-pm-error-propagation.patch']:
        subprocess.run(['git','apply',str(PORT/'patches/wireless'/patch)],cwd=root,check=True)
    hci=(root/'BT/tty-sdio/hci.c').read_text()
    callback=(root/'BT/tty-sdio/sdio.c').read_text()
    assert 'int e900_hci_pm_status(void);' in (root/'BT/tty-sdio/include/hci.h').read_text()
    program=r'''
#include <stdbool.h>
#include <assert.h>
#include <string.h>
#include <errno.h>
#include <stdarg.h>
#define READ_ONCE(x) (x)
static bool soc,e900_hci_sync_fault;
static int ticks,inject_fault;
static unsigned long powered;
static unsigned char red_bt_flag;
static int need_indicate_cp2_woble;
#ifdef UNISOC_AMLOGIC_SUSPEND
static int dis_cmd_flag,early_flag;
#endif
static const char *woble;
#define WOBLE_TYPE woble
#define MARLIN_BLUETOOTH 0
static int is_meson_gxlx2_cpu(void){return soc;}
static unsigned long marlin_get_power_state(void){return powered;}
#define test_bit(bit,p) ((*(p)>>(bit))&1)
static void tick(void){ticks++;if(inject_fault)e900_hci_sync_fault=true;}
#define hci_disconnect() tick()
#define hci_cleanup_wakeup_list() tick()
#define hci_add_device_to_wakeup_list_rtk() tick()
#define hci_add_device_to_wakeup_list() tick()
#define hci_set_scan_parameters() tick()
#define hci_set_scan_enable(x) tick()
#define hci_set_ap_sleep_mode(x,y) tick()
#define hci_set_ap_start_sleep() tick()
#define resume_transfer_upper(x,y) tick()
static void report(const char *fmt,...) __attribute__((format(printf,1,2)));
static void report(const char *fmt,...){(void)fmt;}
#define pr_info(...) report(__VA_ARGS__)
#define pr_err(...) report(__VA_ARGS__)
'''+function(hci,'e900_hci_pm_status')+function(callback,'bt_tx_powerchange')+r'''
int main(void){
 int family,mode,power,enabled,red,fault,result;
 for(family=0;family<2;family++)for(mode=0;mode<2;mode++)
 for(power=0;power<2;power++)for(enabled=0;enabled<2;enabled++)
 for(red=0;red<2;red++)for(fault=0;fault<2;fault++){
  soc=family;powered=power;woble=enabled?"enable":"disable";
  red_bt_flag=red?0x22:0x11;inject_fault=fault;e900_hci_sync_fault=false;ticks=0;
#ifdef UNISOC_AMLOGIC_SUSPEND
  dis_cmd_flag=0x11;early_flag=0;
#endif
  result=bt_tx_powerchange(3,mode);
  assert(result==((family && e900_hci_sync_fault)?-EIO:0));
  assert((ticks>0)==(power && enabled));
 }
 soc=true;e900_hci_sync_fault=true;assert(e900_hci_pm_status()==-EIO);
 soc=false;assert(e900_hci_pm_status()==0);
 return 0;
}
'''
    c=root/'test.c';c.write_text(program)
    for standard in ['gnu89','gnu99']:
        for define in [[],['-DUNISOC_AMLOGIC_SUSPEND']]:
            subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',*define,str(c),'-o',str(root/'test')],check=True)
            subprocess.run([str(root/'test')],check=True)
print('PASS: actual BT PM callback propagates quarantined GXLX2 error; legacy families and both WOBLE compile branches preserved')
print('PENDING: ARM module build and hardware missing-ACK recovery; this is error propagation, not RF recovery')
