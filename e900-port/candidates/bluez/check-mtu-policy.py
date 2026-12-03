#!/usr/bin/env python3
"""Candidate only: execute actual BlueZ5.75 exchange and response functions."""
from pathlib import Path
import hashlib,json,subprocess,shutil,tempfile,sys
P=Path(__file__).resolve().parent
meta=json.loads((P/'source.json').read_text())
source=Path(sys.argv[1]) if len(sys.argv)>1 else P.parents[3].parent/'coreelec-audit/bluetooth-whitebox-20261203/bluez-5.75'
raw=(source/meta['file']).read_bytes();assert hashlib.sha256(raw).hexdigest()==meta['file_sha256']
def function(s,mark):
 a=s.index(mark);b=s.index('{',a)+1;depth=1
 while depth:depth+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[a:b]
with tempfile.TemporaryDirectory(prefix='e900-bluez-mtu-') as tmp:
 r=Path(tmp);p=r/meta['file'];p.parent.mkdir(parents=True);p.write_bytes(raw)
 subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(r),'-i',str(P/'0001-opt-in-att-mtu23.patch')],check=True,stdout=subprocess.PIPE)
 s=p.read_text();a=s.index('struct mtu_op {');b=s.index('};',a)+2
 stub=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define BT_ATT_BREDR 1
#define BT_ATT_OP_ERROR_RSP 1
#define BT_ATT_OP_MTU_REQ 2
#define BT_ATT_OP_MTU_RSP 3
#define MIN(a,b) ((a)<(b)?(a):(b))
#define new0(type,n) ((type *)calloc(n,sizeof(type)))
struct bt_att {int type;uint16_t mtu;};
typedef void (*bt_gatt_result_callback_t)(bool,uint8_t,void *);
typedef void (*bt_gatt_destroy_func_t)(void *);
static unsigned request_value,send_result=1,freed,callbacks;
static bool success_seen;
static void *pending;
static int bt_att_get_link_type(struct bt_att *a){return a->type;}
static uint16_t get_le16(const void *p){const uint8_t *b=p;return b[0]|(b[1]<<8);}
static void put_le16(uint16_t v,void *p){uint8_t *b=p;b[0]=v;b[1]=v>>8;}
static bool bt_att_set_mtu(struct bt_att *a,uint16_t v){a->mtu=v;return true;}
static uint8_t process_error(const void *p,uint16_t n){return n?*(const uint8_t *)p:0;}
static unsigned bt_att_send(struct bt_att *a,uint8_t opcode,const void *p,uint16_t n,void (*cb)(uint8_t,const void *,uint16_t,void *),void *data,void (*destroy)(void *)){
 assert(a&&opcode==2&&n==2&&cb&&destroy);request_value=get_le16(p);pending=send_result?data:NULL;return send_result;
}
static void result_cb(bool ok,uint8_t e,void *u){assert(u);callbacks++;success_seen=ok;(void)e;}
static void user_destroy(void *u){assert(u);freed++;}
'''
 code=stub+s[a:b]+'\n'+function(s,'static void destroy_mtu_op(')+'\n'+function(s,'static void mtu_cb(')+'\n'+function(s,'unsigned int bt_gatt_exchange_mtu(')+r'''
int main(void){
 const char *modes[]={NULL,"0","1","true",""};unsigned i,j,k;int user=1;
 uint16_t peers[]={23,28,517};uint8_t p[2];
 for(i=0;i<5;i++)for(j=0;j<2;j++)for(k=0;k<3;k++){
  struct bt_att a={.type=j,.mtu=517};unsigned expected=i==2&&j!=BT_ATT_BREDR?23:517;
  if(modes[i])setenv("E900_BT_ATT_MTU23",modes[i],1);else unsetenv("E900_BT_ATT_MTU23");
  assert(bt_gatt_exchange_mtu(&a,517,result_cb,&user,user_destroy)==1);
  assert(request_value==expected);assert(((struct mtu_op *)pending)->client_rx_mtu==expected);
  put_le16(peers[k],p);callbacks=0;mtu_cb(3,p,2,pending);
  assert(callbacks==1&&success_seen&&a.mtu==MIN(expected,peers[k]));destroy_mtu_op(pending);
 }
 {
  struct bt_att a={0,517};unsigned before=freed;
  setenv("E900_BT_ATT_MTU23","1",1);
  assert(!bt_gatt_exchange_mtu(NULL,517,NULL,NULL,NULL));assert(!bt_gatt_exchange_mtu(&a,0,NULL,NULL,NULL));
  assert(bt_gatt_exchange_mtu(&a,23,result_cb,&user,user_destroy)==1&&request_value==23);
  mtu_cb(3,NULL,2,pending);assert(!success_seen&&a.mtu==517);destroy_mtu_op(pending);assert(freed==before+1);
  send_result=0;assert(!bt_gatt_exchange_mtu(&a,517,result_cb,&user,user_destroy)&&!pending);
 }
 return 0;
}
'''
 c=r/'test.c';c.write_text(code)
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',str(c),'-o',str(r/'test')],check=True)
  subprocess.run([str(r/'test')],check=True)
 print('PASS: actual exchange emits/stores same limit; response min calculation; opt-in exact1; absent/other modes and BR/EDR unchanged; invalid input, malformed response, failed-send and lifecycle')
 print('PENDING: candidate not installed, ARM BlueZ build, source-patched on-device comparison; current driver packet workaround is distinct')
