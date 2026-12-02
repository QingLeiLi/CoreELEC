import socket,time,json,pathlib,base64,gzip
out=pathlib.Path(__file__).resolve().parent;token='wolram20261203a'
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.bind(('192.168.31.36',6667));s.settimeout(.2)
tx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);tx.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);tx.bind(('192.168.31.36',0))
print('HOST_RECEIVER_READY',flush=True);events=[];chunks={};deadline=time.monotonic()+210;send_at=None;sent=False;ready=False
try:
 while time.monotonic()<deadline:
  if send_at is not None and not sent and time.monotonic()>=send_at:
   packet=b'\xff'*6+bytes.fromhex('02c928d4bc8f')*16
   for _ in range(5):
    events.append(dict(event='MAGIC_SENT',epoch=time.time(),bytes=tx.sendto(packet,('192.168.31.255',9))));time.sleep(.4)
   sent=True;print('MAGIC_BATCH_SENT',flush=True)
  try:data,peer=s.recvfrom(4096)
  except socket.timeout:continue
  try:r=json.loads(data)
  except ValueError:continue
  if r.get('token')!=token or peer[0]!='192.168.31.11':continue
  if 'event' in r:
   r['received_epoch']=time.time();events.append(r);print(json.dumps(r),flush=True)
   if r['event']=='READY' and not ready:
    ready=True;tx.sendto(('GO '+token).encode(),('192.168.31.255',6668))
   if r['event']=='REQUEST' and send_at is None:send_at=time.monotonic()+20
   if r['event']=='DONE':deadline=min(deadline,time.monotonic()+2)
  else:
   group=chunks.setdefault(r['kind'],{});group[r['index']]=r
finally:
 (out/'events.json').write_text(json.dumps(events,indent=2)+'\n')
 for kind,group in chunks.items():
  total=next(iter(group.values()))['total']
  if set(group)==set(range(total)):
   content=b''.join(base64.b64decode(group[i]['data']) for i in range(total));(out/(kind+'.gz')).write_bytes(content);print('RECEIVED',kind,len(gzip.decompress(content)),flush=True)
  else:print('INCOMPLETE',kind,len(group),total,flush=True)
 s.close();tx.close()
