import os,sys,time,json,socket,select,ctypes,resource,gzip,base64,importlib.util,fcntl,struct
from pathlib import Path
out=Path('/run/e900-v3pm-20261203');out.mkdir(exist_ok=True)
assert not (out/'request.json').exists()
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();token='v3pm20261203a'
assert boot=='ab350b4b-40ca-43ef-8585-be510dce41d7'
assert '3 (8 bits)' in Path('/sys/kernel/debug/emmc/ios').read_text()
assert Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()=='N'
assert Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()=='0'
spec=importlib.util.spec_from_file_location('capture','/run/e900-wol-trace.py');capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
# All imports and file objects are prepared before PM. Result writes use tmpfs.
T=capture.TRACE;settings=json.loads((out/'settings.json').read_text());assert settings['boot']==boot
stats=list((T/'per_cpu').glob('cpu*/stats'))
def network():
 r={'emmc_ios':Path('/sys/kernel/debug/emmc/ios').read_text(),'routes':Path('/proc/net/route').read_text(),'arp':Path('/proc/net/arp').read_text(),'interfaces':{}}
 for name in ('eth0','wlan0'):
  iface={};fd=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
  try:iface['ipv4_address']=socket.inet_ntoa(fcntl.ioctl(fd,0x8915,struct.pack('256s',name.encode()))[20:24])
  except OSError as e:iface['ipv4_error']=str(e)
  finally:fd.close()
  for prop in ['address','carrier','operstate','statistics/rx_packets','statistics/tx_packets','statistics/rx_dropped','statistics/rx_errors']:
   try:iface['mac_address' if prop == 'address' else prop]=Path('/sys/class/net',name,prop).read_text().strip()
   except OSError as e:iface['mac_address' if prop == 'address' else prop]=str(e)
  iface['ignore_linkdown']=Path('/proc/sys/net/ipv4/conf',name,'ignore_routes_with_linkdown').read_text().strip()
  r['interfaces'][name]=iface
 fd=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
 try:fd.connect(('192.168.31.36',6667));r['normal_route_source']=fd.getsockname()[0]
 except OSError as e:r['normal_route_error']=str(e)
 finally:fd.close()
 return r
for name in ('eth0','wlan0'):
 assert Path('/proc/sys/net/ipv4/conf',name,'ignore_routes_with_linkdown').read_text().strip()=='1'
before_network=network()
kreader=os.open('/dev/kmsg',os.O_RDONLY|os.O_NONBLOCK|os.O_CLOEXEC);os.lseek(kreader,0,os.SEEK_END)
resource.setrlimit(resource.RLIMIT_MEMLOCK,(resource.RLIM_INFINITY,resource.RLIM_INFINITY))
libc=ctypes.CDLL(None,use_errno=True);assert libc.mlockall(3)==0,('mlockall',ctypes.get_errno())
sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'eth0\0');sock.bind(('192.168.31.11',0))
control=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);control.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'eth0\0');control.bind(('0.0.0.0',6668));control.settimeout(90)
kmsg=os.open('/dev/kmsg',os.O_WRONLY|os.O_CLOEXEC);power=os.open('/sys/power/state',os.O_WRONLY|os.O_CLOEXEC)
send_errors=[]
def safe_send(data):
 try:sock.sendto(data,('192.168.31.36',6667))
 except OSError as e:send_errors.append(str(e))
def event(name,**extra):
 data=json.dumps(dict(token=token,event=name,boot=boot,epoch=time.time(),**extra)).encode()
 for _ in range(3):safe_send(data)
def ship(kind,data):
 data=gzip.compress(data,mtime=0);count=(len(data)+799)//800
 for n in range(count):
  packet=json.dumps(dict(token=token,kind=kind,index=n,total=count,data=base64.b64encode(data[n*800:(n+1)*800]).decode())).encode()
  safe_send(packet);time.sleep(.002)
event('READY',locked=True);ship('before-network',json.dumps(before_network).encode())
try:
 data,peer=control.recvfrom(2048);assert peer[0]=='192.168.31.36' and data==('GO '+token).encode();control.close()
 Path('/sys/devices/platform/aml_pm/time_out').write_text('45')
 r=dict(boot=boot,request_epoch=time.time(),request_uptime=Path('/proc/uptime').read_text().strip(),firmware_timeout=45)
 (out/'request.json').write_text(json.dumps(r));(T/'trace_marker').write_text('E900_V3PM_REQUEST')
 os.write(kmsg,('<3>E900_V3PM_REQUEST '+token+'\n').encode());event('REQUEST')
 try:
  count=os.write(power,b'mem');assert count==3
  r['write_returned']=True
 except BaseException as e:r['error']=repr(e)
 r['returned_epoch']=time.time();r['returned_uptime']=Path('/proc/uptime').read_text().strip();r['tracing_on_at_return']=(T/'tracing_on').read_text().strip()
 event('RETURN',result=r);ship('after-network',json.dumps(network()).encode());(T/'tracing_on').write_text('0')
 trace=(T/'trace').read_bytes();(out/'after.trace').write_bytes(trace)
 status={p.parent.name:p.read_text() for p in stats};(out/'stats.json').write_text(json.dumps(status));(out/'returned.json').write_text(json.dumps(r))
 chunks=[];lost=0
 for _ in range(20000):
  try:chunks.append(os.read(kreader,8192))
  except BlockingIOError:break
  except OSError as e:
   if e.errno==32:lost+=1;continue
   r['kmsg_read_error']=str(e);break
 kdata=b''.join(chunks);(out/'after.kmsg').write_bytes(kdata)
 ship('kmsg',kdata);r['kmsg_overruns']=lost;r['udp_send_errors']=send_errors
 (out/'returned.json').write_text(json.dumps(r))
 ship('trace',trace);ship('stats',json.dumps(status).encode());ship('returned',json.dumps(r).encode());ship('trigger',(T/'events/printk/console/trigger').read_bytes());event('DONE')
finally:
 os.close(power);os.close(kmsg);os.close(kreader);Path('/sys/devices/platform/aml_pm/time_out').write_text('0');capture.restore(settings);Path('/proc/sys/kernel/printk').write_text('1 4 1 7');event('CLEANED',timer=Path('/sys/devices/platform/aml_pm/time_out').read_text().strip(),tracer=(T/'current_tracer').read_text().strip())
