"""One scoped live parameter override during fresh pairing; no bond/cache writes."""
from pathlib import Path
import importlib.util,json,os,signal,time,select,subprocess,struct
os.umask(0o077)
s=importlib.util.spec_from_file_location('trial','/run/e900-bt-latency-trial.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
out=Path(Path('/run/e900-bt-repair-path').read_text());result={'started':time.monotonic(),'events':[],'policy':'one update to54/0 after target update; no MGMT/cache writes'}
h=None;sent=False;handle=None;connected_at=None

def save(): (out/'live-guard.json').write_text(json.dumps(result,indent=2)+'\n')
def note(e): e['at']=time.monotonic();result['events'].append(e);save()
def stop(*args): raise InterruptedError('stop requested')
for sig in [signal.SIGTERM,signal.SIGINT]:signal.signal(sig,stop)
try:
 h=m.channel(0,0);h.setsockopt(0,2,struct.pack('=IIIH2x',1<<4,(1<<5)|(1<<14)|(1<<15),1<<30,0));h.setblocking(False)
 result['transport_before']=m.transport_snapshot();save();Path('/run/e900-bt-live-guard-ready').write_text(str(out));deadline=time.monotonic()+300
 while time.monotonic()<deadline:
  ready,_,_=select.select([h],[],[],.2)
  if ready:
   packet=h.recv(65535);e=m.event(packet)
   if e and e['kind']=='connection' and e.get('address')==m.TARGET:
    note(e)
    if e['status']==0:handle=e['handle'];connected_at=time.monotonic()
   elif e and handle is not None and e.get('handle')==handle:
    note(e)
    if e['kind']=='disconnect':result['ended']='link_disconnected';break
    if e['kind']=='update' and e['status']==0 and (e['interval']!=54 or e['latency']!=0) and not sent:
     command=m.update_packet(handle,54,e['timeout']);sent=True
     if h.send(command)!=len(command):raise OSError('short HCI send')
     note(dict(kind='one_override_sent',handle=handle,interval=54,latency=0,timeout=e['timeout']))
   if len(packet)>=7 and packet[:3]==b'\x04\x0f\x04' and int.from_bytes(packet[5:7],'little')==0x2013:
    note(dict(kind='le_update_command_status',status=packet[3],our_override_already_sent=sent))
  if connected_at is not None and time.monotonic()-connected_at>=25:
   result['ended']='connection_event_without_disconnect_25s';break
 result.setdefault('ended','window_expired')
except Exception as exc:result['error']=str(exc)
finally:
 if h is not None:h.close()
 result['transport_after']=m.transport_snapshot();result['ended_at']=time.monotonic();save();Path('/run/e900-bt-live-guard-ready').unlink(missing_ok=True)
