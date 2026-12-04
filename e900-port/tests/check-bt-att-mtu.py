#!/usr/bin/env python3
"""Execute actual BlueZ5.75 ATT exchange, scoped board policy and image/cache wiring."""
from pathlib import Path
import hashlib,json,subprocess,shutil,tempfile,sys
import os,importlib.util
from unittest import mock
PORT=Path(__file__).resolve().parents[1]
P=PORT/'patches/bluez'
meta=next(x for x in json.loads((PORT/'tests/source-fixtures.json').read_text()) if x['repo']=='bluez/bluez' and x['path']=='src/shared/gatt-helpers.c')
meta=dict(meta,file=meta['path'],file_sha256=meta['sha256'])
audit=Path(os.environ.get('E900_AUDIT_ROOT',PORT.parent/'coreelec-audit'))
raw=(Path(sys.argv[1])/meta['file']).read_bytes() if len(sys.argv)>1 else (audit/'sources'/meta['file'].replace('/','__')).read_bytes()
assert hashlib.sha256(raw).hexdigest()==meta['file_sha256']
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
 print('PENDING: ARM BlueZ build and source-patched hardware/reconnect; prior temporary-binary evidence is separate')

# The service policy never changes socket configuration and is scoped by board.
with tempfile.TemporaryDirectory(prefix='e900-bt-policy-') as tmp:
 r=Path(tmp);(r/'run').mkdir();(r/'storage/.config').mkdir(parents=True)
 board=r/'proc/device-tree/coreelec-dt-id';board.parent.mkdir(parents=True)
 override=r/'storage/.config/e900-bt-att-mtu23'
 for name in [None,b'gxlx2_p291_1g_e900v21c\0',b'gxl_p212\0',b'gxlx2_p291_1g_e900v21c-extra\0']:
  for value in [None,'0','1','bad']:
   if name is None:board.unlink(missing_ok=True)
   else:board.write_bytes(name)
   if value is None:override.unlink(missing_ok=True)
   else:override.write_text(value+'\n')
   env=dict(os.environ,E900_BT_POLICY_ROOT=str(r))
   subprocess.run(['sh',str(PORT/'scripts/e900-bt-att-policy.sh')],env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   expected=int(name==b'gxlx2_p291_1g_e900v21c\0' and value in [None,'1'])
   assert (r/'run/e900-bt-att-policy.env').read_text()==f'E900_BT_ATT_MTU23={expected}\n'
   assert not list((r/'run').glob('*.tmp.*'))
 spec=importlib.util.spec_from_file_location('att_installer',PORT/'scripts/install-patches.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 patch='bluez/0001-opt-in-att-mtu23.patch'
 # This comparison intentionally visits non-decoder profiles. Do not inherit
 # the active workflow's decoder-only diagnostics into those fixture cases.
 with mock.patch.dict(os.environ,{'E900_VDIN_CAPTURE':'0','E900_SOURCE_TRACE':'0'}):
  assert patch in m.selected_patches('decoder')
  for profile in ['baseline','identify','hdmi']:assert patch not in m.selected_patches(profile)
 # Keep production guards exercised rather than silently bypassing them.
 for capture,trace in [('1','0'),('0','1'),('1','1')]:
  with mock.patch.dict(os.environ,{'E900_VDIN_CAPTURE':capture,'E900_SOURCE_TRACE':trace}):
   assert patch in m.selected_patches('decoder')
   for profile in ['baseline','identify','hdmi']:
    try:m.selected_patches(profile)
    except RuntimeError as exc:assert 'decoder board profile' in str(exc)
    else:raise AssertionError('Non-decoder diagnostic request accepted: '+profile)
 before=dict(pins=m.PINS,profile='decoder',patches=[])
 after=dict(before,patches=[dict(source=patch,sha256='new')])
 assert m.invalidated_packages(before,after)==['bluez']
 prefix='projects/Amlogic-ce/devices/Amlogic-ng/filesystem/'
 files=m.image_overlay_files('decoder')
 for destination,source in [('usr/lib/e900-boot/e900-bt-att-policy.sh','scripts/e900-bt-att-policy.sh'),('usr/lib/systemd/system/bluetooth.service.d/30-e900-att-mtu.conf','config/30-e900-att-mtu.conf')]:
  assert files[prefix+destination]==(PORT/source).read_bytes()
 print('PASS: workflow diagnostic environment isolated for cross-profile comparison; production guards preserved for VDIN/source/both')
 print('PASS: exact board, missing/wrong board, opt-out/invalid config, atomic policy output, decoder-only image wiring and bluez-only invalidation')
