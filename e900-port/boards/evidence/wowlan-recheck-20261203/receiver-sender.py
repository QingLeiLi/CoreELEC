"""One Wi-Fi-MAC Magic batch after device REQUEST; independent wired UDP evidence."""
import socket,select,time,json,pathlib,gzip,base64
out=pathlib.Path(__file__).resolve().parent;token='wowlan20261203c'
rx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);rx.bind(('192.168.31.36',6667))
nc=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);nc.bind(('192.168.31.36',6666))
tx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);tx.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);tx.bind(('192.168.31.36',0))
print('HOST_RECEIVER_READY',flush=True)
events=[];chunks={};send_at=None;sent=False;ready=False;deadline=time.monotonic()+240
log=(out/'netconsole-trial.log').open('wb',buffering=0)
try:
 while time.monotonic()<deadline:
  if send_at is not None and not sent and time.monotonic()>=send_at:
   packet=b'\xff'*6+bytes.fromhex('487e48128eeb')*16
   for _ in range(5):
    events.append(dict(event='WIFI_MAGIC_SENT',epoch=time.time(),mac='48:7e:48:12:8e:eb',bytes=tx.sendto(packet,('192.168.31.255',9))));time.sleep(.4)
   sent=True;print('WIFI_MAGIC_BATCH_SENT',flush=True)
  readers,_,_=select.select([rx,nc],[],[],.2)
  for fd in readers:
   data,peer=fd.recvfrom(8192)
   if peer[0]!='192.168.31.11':continue
   if fd is nc:
    log.write(data)
    if b'E900_WOWLAN' in data:print(data.decode(errors='replace').strip(),flush=True)
    continue
   try:r=json.loads(data)
   except ValueError:continue
   if r.get('token')!=token:continue
   if 'event' in r:
    r['received_epoch']=time.time();events.append(r);print(json.dumps(r),flush=True)
    if r['event']=='READY' and not ready:
     ready=True;tx.sendto(('GO '+token).encode(),('192.168.31.255',6668))
    if r['event']=='REQUEST' and send_at is None:send_at=time.monotonic()+20
    if r['event']=='DONE':deadline=min(deadline,time.monotonic()+3)
   else:chunks.setdefault(r['kind'],{})[r['index']]=r
finally:
 (out/'events.json').write_text(json.dumps(events,indent=2)+'\n')
 for kind,group in chunks.items():
  total=next(iter(group.values()))['total']
  if set(group)==set(range(total)):
   content=b''.join(base64.b64decode(group[i]['data']) for i in range(total));(out/(kind+'.gz')).write_bytes(content);print('RECEIVED',kind,len(gzip.decompress(content)),flush=True)
  else:print('INCOMPLETE',kind,len(group),total,flush=True)
 log.close();rx.close();nc.close();tx.close()
