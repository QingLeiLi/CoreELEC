import os,sys,time,json,socket,select,ctypes,resource,gzip,base64,importlib.util
from pathlib import Path
out=Path('/run/e900-wol-ram');out.mkdir(exist_ok=True)
assert not (out/'request.json').exists()
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();token='wolram20261203a'
assert Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()=='N'
assert Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()=='0'
spec=importlib.util.spec_from_file_location('capture','/run/e900-wol-trace.py');capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
# All imports and file objects are prepared before PM. Result writes use tmpfs.
T=capture.TRACE;settings=json.loads((out/'settings.json').read_text());assert settings['boot']==boot
stats=list((T/'per_cpu').glob('cpu*/stats'))
resource.setrlimit(resource.RLIMIT_MEMLOCK,(resource.RLIM_INFINITY,resource.RLIM_INFINITY))
libc=ctypes.CDLL(None,use_errno=True);assert libc.mlockall(3)==0,('mlockall',ctypes.get_errno())
sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'eth0\0');sock.bind(('192.168.31.11',0))
control=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);control.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'eth0\0');control.bind(('0.0.0.0',6668));control.settimeout(90)
kmsg=os.open('/dev/kmsg',os.O_WRONLY|os.O_CLOEXEC);power=os.open('/sys/power/state',os.O_WRONLY|os.O_CLOEXEC)
def event(name,**extra):
 data=json.dumps(dict(token=token,event=name,boot=boot,epoch=time.time(),**extra)).encode()
 for _ in range(3):sock.sendto(data,('192.168.31.36',6667))
def ship(kind,data):
 data=gzip.compress(data,mtime=0);count=(len(data)+799)//800
 for n in range(count):
  packet=json.dumps(dict(token=token,kind=kind,index=n,total=count,data=base64.b64encode(data[n*800:(n+1)*800]).decode())).encode()
  sock.sendto(packet,('192.168.31.36',6667));time.sleep(.002)
event('READY',locked=True)
try:
 data,peer=control.recvfrom(2048);assert peer[0]=='192.168.31.36' and data==('GO '+token).encode();control.close()
 Path('/sys/devices/platform/aml_pm/time_out').write_text('45')
 r=dict(boot=boot,request_epoch=time.time(),request_uptime=Path('/proc/uptime').read_text().strip(),firmware_timeout=45)
 (out/'request.json').write_text(json.dumps(r));(T/'trace_marker').write_text('E900_WOL_RAM_REQUEST')
 os.write(kmsg,('<3>E900_WOL_RAM_REQUEST '+token+'\n').encode());event('REQUEST')
 try:
  count=os.write(power,b'mem');assert count==3
  r['write_returned']=True
 except BaseException as e:r['error']=repr(e)
 r['returned_epoch']=time.time();r['returned_uptime']=Path('/proc/uptime').read_text().strip();r['tracing_on_at_return']=(T/'tracing_on').read_text().strip()
 event('RETURN',result=r);(T/'tracing_on').write_text('0')
 trace=(T/'trace').read_bytes();(out/'after.trace').write_bytes(trace)
 status={p.parent.name:p.read_text() for p in stats};(out/'stats.json').write_text(json.dumps(status));(out/'returned.json').write_text(json.dumps(r))
 ship('trace',trace);ship('stats',json.dumps(status).encode());ship('returned',json.dumps(r).encode());ship('trigger',(T/'events/printk/console/trigger').read_bytes());event('DONE')
finally:
 os.close(power);os.close(kmsg);Path('/sys/devices/platform/aml_pm/time_out').write_text('0');capture.restore(settings)
