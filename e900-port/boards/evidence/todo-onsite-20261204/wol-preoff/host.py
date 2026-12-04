import socket,time,select,json
from pathlib import Path
out=Path('/tmp/e900-onsite-wol-preoff');token='onsite1204preoff1';events=[]
rx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);rx.bind(('192.168.31.36',17677));tx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);tx.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);tx.bind(('192.168.31.36',0))
print('HOST_READY',flush=True);end=time.monotonic()+150;send_at=None;sent=False;go=False
try:
 while time.monotonic()<end:
  if send_at is not None and not sent and time.monotonic()>=send_at:
   for _ in range(3):
    tx.sendto(b'\xff'*6+bytes.fromhex('02c928d4bc8f')*16,('192.168.31.255',9));time.sleep(.2)
   sent=True;events.append(dict(event='WIRED_MAGIC_SENT',epoch=time.time()));print('WIRED_MAGIC_SENT',flush=True)
  ready,_,_=select.select([rx],[],[],.2)
  if not ready:continue
  b,peer=rx.recvfrom(4096)
  if peer[0]!='192.168.31.11':continue
  try:r=json.loads(b)
  except ValueError:continue
  if r.get('token')!=token:continue
  r['received_epoch']=time.time();events.append(r);print(json.dumps(r),flush=True)
  if r['event']=='READY' and not go:tx.sendto(('GO '+token).encode(),('192.168.31.255',17678));go=True
  if r['event']=='REQUEST' and send_at is None:send_at=time.monotonic()+20
  if r['event']=='DONE':end=min(end,time.monotonic()+2)
finally:
 (out/'host-events.json').write_text(json.dumps(events,indent=2)+'\n');rx.close();tx.close()
