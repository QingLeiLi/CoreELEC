import os,time,json,socket,resource,ctypes
from pathlib import Path
out=Path('/run/e900-onsite-wol-preoff');out.mkdir();token='onsite1204preoff1';host='192.168.31.36'
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();assert boot=='b5f8a45e-a265-4272-849d-5174fbce195c'
assert Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()=='0'
assert Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()=='N'
assert Path('/sys/module/hdmitx20/parameters/gxlx2_suspend_phy_preoff').read_text().strip()=='Y'
before_ios=Path('/sys/kernel/debug/emmc/ios').read_text()
control=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);control.bind(('0.0.0.0',17678));control.settimeout(60)
tx=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);tx.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'eth0\0');tx.bind(('192.168.31.11',0))
power=os.open('/sys/power/state',os.O_WRONLY);kfd=os.open('/dev/kmsg',os.O_RDONLY|os.O_NONBLOCK);os.lseek(kfd,0,os.SEEK_END)
resource.setrlimit(resource.RLIMIT_MEMLOCK,(resource.RLIM_INFINITY,resource.RLIM_INFINITY));libc=ctypes.CDLL(None,use_errno=True);assert libc.mlockall(3)==0
r={'boot':boot,'before_ios':before_ios,'timer':45,'display_policy_changed':'only0062 PHY preoff N->Y','udp_errors':[]}
def event(name,**data):
 b=json.dumps(dict(token=token,event=name,epoch=time.time(),**data)).encode()
 for _ in range(3):
  try:tx.sendto(b,(host,17677))
  except OSError as e:r['udp_errors'].append(str(e))
def clocks():return dict(boottime=time.clock_gettime(time.CLOCK_BOOTTIME),monotonic=time.monotonic())
event('READY')
try:
 data,peer=control.recvfrom(1024);assert peer[0]==host and data==('GO '+token).encode();control.close()
 Path('/sys/devices/platform/aml_pm/time_out').write_text('45');r['before']=clocks();(out/'request.json').write_text(json.dumps(r));event('REQUEST')
 assert os.write(power,b'mem')==3
 r['after']=clocks();r['returned']=True
 r['after_ios']=Path('/sys/kernel/debug/emmc/ios').read_text();r['hci_fault_after']=Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()
 event('RETURN',clocks=r['after'])
except BaseException as e:r['error']=repr(e)
finally:
 Path('/sys/devices/platform/aml_pm/time_out').write_text('0');os.close(power)
 chunks=[]
 for _ in range(15000):
  try:chunks.append(os.read(kfd,8192))
  except BlockingIOError:break
  except OSError as e:
   if e.errno==32:continue
   r['kmsg_error']=str(e);break
 os.close(kfd);(out/'after.kmsg').write_bytes(b''.join(chunks));r['timer_after']=Path('/sys/devices/platform/aml_pm/time_out').read_text().strip();(out/'returned.json').write_text(json.dumps(r,indent=2)+'\n');event('DONE',returned=r.get('returned',False),error=r.get('error'))
