import socket,time,json,datetime,pathlib
root=pathlib.Path('/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/github-CoreELEC/e900-port/boards/evidence/poweroff-control-20261205')
def mark(kind,**kw):
 r=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),monotonic=time.monotonic(),kind=kind,**kw)
 with (root/'timeline.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
 print(json.dumps(r),flush=True)
def online():
 try:
  with socket.create_connection(('192.168.31.11',22),.7) as c:
   c.settimeout(.7);return c.recv(100).startswith(b'SSH-')
 except OSError:return False
mark('baseline',ssh=online())
print('Waiting for /tmp/e900-poweroff-control-GO',flush=True)
while not pathlib.Path('/tmp/e900-poweroff-control-GO').exists():time.sleep(.2)
mark('poweroff_requested')
# Wait for shutdown then require 60 continuous seconds without SSH; no Magic before that.
end=time.monotonic()+50;down=None
while time.monotonic()<end:
 if not online():
  down=time.monotonic();mark('ssh_unreachable');break
 time.sleep(1)
if down is None:mark('STOP_no_shutdown');raise SystemExit(2)
while time.monotonic()-down<60:
 if online():mark('STOP_spontaneous_return_no_magic');raise SystemExit(3)
 time.sleep(2)
mark('silent_window_complete',seconds=time.monotonic()-down)
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
mac=bytes.fromhex('02c928d4bc8f');packet=b'\xff'*6+mac*16
for i in range(5):
 mark('magic_send',index=i+1);s.sendto(packet,('192.168.31.255',9));time.sleep(.3)
s.close()
end=time.monotonic()+110
while time.monotonic()<end:
 if online():mark('ssh_return_after_magic');raise SystemExit(0)
 time.sleep(2)
mark('STOP_no_ssh_after_magic');raise SystemExit(4)
