import socket,time,json,datetime,select,pathlib
root=pathlib.Path('/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/github-CoreELEC/e900-port/boards/evidence/poweroff-control-20261205')
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.bind(('0.0.0.0',6666));s.setblocking(False)
with (root/'netconsole.jsonl').open('a',buffering=1) as f:
 print('Receiver ready on UDP6666',flush=True)
 until=time.monotonic()+900
 while time.monotonic()<until:
  if select.select([s],[],[],1)[0]:
   data,addr=s.recvfrom(65535)
   msg={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'peer':addr[0],'text':data.decode(errors='replace')}
   f.write(json.dumps(msg)+'\n')
   print(msg['text'].strip(),flush=True)
