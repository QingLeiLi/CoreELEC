#!/usr/bin/env python3
"""Execute the patched HCI command sender; no live Bluetooth or PM operations."""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,tempfile
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
N='BT/tty-sdio/hci.c'
with tempfile.TemporaryDirectory(prefix='e900-hci-') as tmp:
 r=Path(tmp);row=next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path']==N)
 data=(A/'sources'/N.replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
 p=r/N;p.parent.mkdir(parents=True);p.write_bytes(data)
 for extra in ['BT/tty-sdio/sdio.c','BT/tty-sdio/include/hci.h']:
  row=next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path']==extra and x['repo']=='CoreELEC/uwe5631-aml')
  raw=(A/'sources'/extra.replace('/','__')).read_bytes();assert hashlib.sha256(raw).hexdigest()==row['sha256']
  target=r/extra;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 for name in ['0002-gxlx2-hci-bounded-wait.patch','0004-gxlx2-bt-pm-error-propagation.patch']:
  patch=P/'patches/wireless'/name
  with patch.open() as f:subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(r)],stdin=f,check=True,stdout=subprocess.PIPE)
 s=p.read_text();start=s.index('int hci_cmd_send_sync(');a=s.index('{',start);end=a+1;depth=1
 while depth:depth+=(s[end]=='{')-(s[end]=='}');end+=1
 body=s[start:end]
 assert 'e900_hci_sync_fault = false' not in s
 program=r'''
#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <string.h>
#include <stdarg.h>
#define HCI_CMD_MAX_LEN 258
#define BYTE_ALIGNMENT 4
#define HCI_CMD 1
#define WRITE_ONCE(x,v) ((x)=(v))
#define UINT8_TO_STREAM(p,v) (*(p)++=(v))
#define UINT16_TO_STREAM(p,v) do{*(p)++=(v)&255;*(p)++=((v)>>8)&255;}while(0)
#define ARRAY_TO_STREAM(p,d,n) do{memcpy(p,d,n);p+=(n);}while(0)
struct HC_BT_HDR {unsigned short len;unsigned char data[255];};
static struct {unsigned short opcode;int wait;} hci_cmd;
static bool e900_hci_sync_fault, soc=true, e900_hci_freeze_trace_on_fault;
static int trace_frozen;
static void tracing_off(void){trace_frozen++;}
static int e900_hci_sync_lock, writes, waited, unbounded, wait_error, write_error;
static int is_meson_gxlx2_cpu(void){return soc;}
static int mutex_trylock(int *l){if(*l)return 0;*l=1;return 1;}
static void mutex_unlock(int *l){assert(*l);*l=0;}
static int msecs_to_jiffies(int ms){assert(ms==2000);return ms;}
static int down_timeout(int *s,int t){assert(s==&hci_cmd.wait&&t==2000);waited++;return wait_error;}
static void down(int *s){assert(s==&hci_cmd.wait);unbounded++;}
static int write_data(const unsigned char *p,int n){assert(p[0]==1&&n%4==0);writes++;return write_error?write_error:n;}
static struct {int (*write)(const unsigned char *,int);} iface={write_data},*bt_data_interface=&iface;
static void report(const char *f,...) __attribute__((format(printf,1,2)));
static void report(const char *f,...){(void)f;}
#define pr_info(...) report(__VA_ARGS__)
#define pr_err(...) report(__VA_ARGS__)
''' + body + r'''
static void reset(void){
 e900_hci_sync_fault=false;e900_hci_sync_lock=0;wait_error=0;write_error=0;
 writes=0;waited=0;unbounded=0;hci_cmd.opcode=0;soc=true;
 e900_hci_freeze_trace_on_fault=false;trace_frozen=0;
}
int main(void){
 struct HC_BT_HDR payload={.len=3,.data={1,2,3}};int before;
 reset();assert(hci_cmd_send_sync(0xfd09,&payload,0)==0);
 assert(writes==1&&waited==1&&!unbounded&&!e900_hci_sync_fault&&!e900_hci_sync_lock&&!hci_cmd.opcode);
 reset();wait_error=-ETIME;assert(hci_cmd_send_sync(0xfd09,0,0)==-ETIMEDOUT);
 assert(e900_hci_sync_fault&&!e900_hci_sync_lock&&!hci_cmd.opcode&&!trace_frozen);
 /* Late completion cannot satisfy another command: no new send or wait. */
 hci_cmd.wait=1;before=writes;wait_error=0;
 assert(hci_cmd_send_sync(0xfd09,0,0)==-EIO&&writes==before&&waited==1);
 reset();write_error=-ENOMEM;assert(hci_cmd_send_sync(0xfd09,0,0)==-ENOMEM);
 assert(e900_hci_sync_fault&&!waited&&!hci_cmd.opcode&&!e900_hci_sync_lock);
 reset();write_error=1;assert(hci_cmd_send_sync(0xfd09,0,0)==-EIO);
 assert(e900_hci_sync_fault&&!waited);
 reset();e900_hci_sync_lock=1;assert(hci_cmd_send_sync(0xfd09,0,0)==-EBUSY);
 assert(!writes&&!waited&&e900_hci_sync_lock==1);
 reset();soc=false;write_error=-ENOMEM;assert(hci_cmd_send_sync(0xfd09,0,0)==0);
 assert(writes==1&&unbounded==1&&!waited&&!e900_hci_sync_fault);
 reset();e900_hci_freeze_trace_on_fault=true;wait_error=-ETIME;
 assert(hci_cmd_send_sync(0xfd09,0,0)==-ETIMEDOUT&&trace_frozen==1);
 assert(hci_cmd_send_sync(0xfd09,0,0)==-EIO&&trace_frozen==1);
 reset();e900_hci_freeze_trace_on_fault=true;
 assert(hci_cmd_send_sync(0xfd09,0,0)==0&&!trace_frozen);
 return 0;
}
'''
 c=r/'test.c';c.write_text(program)
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror','-Wno-unused-parameter',str(c),'-o',str(r/'test')],check=True)
  subprocess.run([str(r/'test')],check=True)
 print('PASS: actual HCI sender: bounded GXLX2 completion, send failure, partial write, quarantine, late completion rejection, single-flight, legacy CPU behavior')
 print('PENDING: ARM module build, actual missing completion cause and physical resume')
