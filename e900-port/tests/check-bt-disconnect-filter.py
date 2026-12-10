#!/usr/bin/env python3
"""Exercise real vendor receive functions, before and after suppression fix."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,tempfile
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
def function(s, marker):
    start=s.index(marker); end=s.index('{',start)+1; depth=1
    while depth:
        depth+=(s[end]=='{')-(s[end]=='}');end+=1
    return s[start:end]
STUB=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define HCI_EVT 4
#define HCI_ACL 2
#define PACKET_TYPE 0
#define EVT_HEADER_SIZE 2
#define EVT_HEADER_EVENT 1
#define ACL_HEADER_SIZE_HB 4
#define ACL_HEADER_SIZE_LB 3
#define BT_HCI_EVT_CMD_COMPLETE 14
#define BT_HCI_EVT_CMD_STATUS 15
#define BT_HCI_OP_SET_STARTSLEEP 0xfd0d
#define BD_ADDR_LEN 6
#define LE_Enhanced_Connection_Complete 10
#define Connection_Complete 1
#define MTTY_STATE_CLOSE 0
#define STREAM_TO_UINT8(v,p) do{v=*(p)++;}while(0)
#define STREAM_TO_UINT16(v,p) do{v=(p)[0]|((p)[1]<<8);p+=2;}while(0)
#define STREAM_TO_ARRAY(a,p,n) do{memcpy(a,p,n);p+=n;}while(0)
static void report(const char *f,...) __attribute__((format(printf,1,2)));
static void report(const char *f,...){(void)f;}
#define BT_DEBUG(...) report(__VA_ARGS__)
#define pr_info(...) report(__VA_ARGS__)
#define pr_err(...) report(__VA_ARGS__)
static bool soc;
static int is_meson_gxlx2_cpu(void){return soc;}
static unsigned char dis_flag,red_bt_flag,resume_rxmsg[7],own_public_addr[6];
static struct {unsigned short opcode;int wait;} hci_cmd;
static struct {int state;} dev,*mtty_dev=&dev;
static int closeflag,delivered;
static void up(int *s){(*s)++;}
static void atomic_set(int *s,int v){*s=v;}
static void sitm_cleanup(void){}
static int bluetooth_set_power(void *d,bool blocked){return 0;}
static void mdbg_assert_interface(const char *s){}
static int upper(const unsigned char *b,int n){delivered++;return n;}
'''
MAIN=r'''
static void reset(int family){
 soc=family;dis_flag=0;red_bt_flag=0;hci_cmd.opcode=0;hci_cmd.wait=0;
 closeflag=0;delivered=0;memset(resume_rxmsg,0,7);resume_rxmsg[4]=16;
}
static void ack(int status,int complete){
 unsigned char st[]={4,15,4,0,1,6,4};
 unsigned char cc[]={4,14,4,1,6,4,0};
 st[3]=status;cc[6]=status;hci_cmd.opcode=0x0406;
 if(complete)rx_data_recv(cc,sizeof(cc),upper);
 else rx_data_recv(st,sizeof(st),upper);
 assert(hci_cmd.wait==1 && delivered==0);hci_cmd.opcode=0;
}
static void link(int status,int enhanced){
 unsigned char b[34]={4,0x3e,19,1,0,16,0};
 b[3]=enhanced?10:1;b[4]=status;
 if(enhanced)b[2]=31;
 rx_data_recv(b,b[2]+3,upper);
}
static void disconnect(int handle){
 unsigned char b[]={4,5,4,0,16,0,0x3e};b[4]=handle;
 rx_data_recv(b,sizeof(b),upper);
}
int main(void){
 int family,complete,status,enhanced;
 for(family=0;family<2;family++)for(complete=0;complete<2;complete++){
  /* Rejected internal command must not swallow a future disconnection. */
  reset(family);ack(0x12,complete);
  assert(dis_flag==((FIXED&&family)?0:0x64));
  disconnect(16);assert(delivered==((FIXED&&family)?1:0));
  /* Accepted PM command retains exactly one matching suppression. */
  reset(family);ack(0,complete);disconnect(17);
  assert(delivered==1 && dis_flag==0x64);
  disconnect(16);assert(delivered==1 && dis_flag==0);
  disconnect(16);assert(delivered==2);
  for(status=0;status<2;status++)for(enhanced=0;enhanced<2;enhanced++){
   reset(family);ack(0,complete);link(status,enhanced);
   assert(delivered==1);
   assert(dis_flag==((FIXED&&family&&!status)?0:0x64));
   disconnect(16);assert(delivered==((FIXED&&family&&!status)?2:1));
  }
  /* An unsuccessful connection does not own or invalidate a PM handle. */
  {
   unsigned char failed_link[22]={4,0x3e,19,1,0x3e,0,0};
   reset(family);ack(0,complete);
   rx_data_recv(failed_link,sizeof(failed_link),upper);
   assert(resume_rxmsg[4]==((FIXED&&family)?16:0));
   disconnect(16);
   assert(delivered==((FIXED&&family)?1:2));
  }
  /* Exact failure/new-handle-reuse chain: baseline hides the real event. */
  reset(family);ack(0x12,complete);link(0,0);disconnect(16);
  assert(delivered==((FIXED&&family)?2:1));
 }
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='e900-bt-filter-') as tmp:
 r=Path(tmp);fixtures=json.loads((P/'tests/source-fixtures.json').read_text())
 for n in ['BT/tty-sdio/hci.c','BT/tty-sdio/sdio.c','BT/tty-sdio/include/hci.h']:
  row=next(x for x in fixtures if x['path']==n and x['repo']=='CoreELEC/uwe5631-aml')
  raw=(A/'sources'/n.replace('/','__')).read_bytes()
  assert hashlib.sha256(raw).hexdigest()==row['sha256']
  p=r/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
 for name in ['0002-gxlx2-hci-bounded-wait.patch','0004-gxlx2-bt-pm-error-propagation.patch','0008-gxlx2-disconnect-filter-lifetime.patch']:
  if name.startswith('0008'):before=(r/'BT/tty-sdio/hci.c').read_text()
  subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(r),'-i',str(P/'patches/wireless'/name)],check=True,stdout=subprocess.PIPE)
 after=(r/'BT/tty-sdio/hci.c').read_text()
 for fixed,s in enumerate([before,after]):
  for standard in ['gnu89','gnu99']:
   c=r/'test.c';c.write_text('#define FIXED %d\n'%fixed+STUB+function(s,'static int recv_kernel_event(')+'\n'+function(s,'int rx_data_recv(')+MAIN)
   subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror','-Wno-unused-parameter','-Wno-implicit-fallthrough',str(c),'-o',str(r/'test')],check=True)
   subprocess.run([str(r/'test')],check=True)
 print('PASS: real baseline reproduces swallowed disconnect; fix rejects failed-command ownership, expires token on new successful LE link, preserves valid PM one-shot suppression and other CPUs')
 print('PENDING: ARM build, pre-filter hardware events and BLE authentication/ATT/HID; not a proven radio-link repair')
