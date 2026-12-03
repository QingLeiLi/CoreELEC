import os,mmap,hashlib,subprocess,json,time
from pathlib import Path
r={'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'samples':[]}
def counts(text):
 return {s:text.lower().count(s) for s in ['data crc','req failed (cmd18)','i/o error','timeout waiting for hardware interrupt','rx_phase']}
before=subprocess.check_output(['dmesg'],text=True);r['boot_errors']=counts(before)
b=mmap.mmap(-1,1024*1024);v=memoryview(b)
try:
 for device,mb in [('/dev/boot',32),('/dev/recovery',8)]:
  for trial in range(2):
   start=time.monotonic();fd=os.open(device,os.O_RDONLY|os.O_DIRECT);h=hashlib.sha256()
   try:
    for i in range(mb):
     n=os.readv(fd,[v]);assert n==len(v),(device,n);h.update(v)
   finally:os.close(fd)
   row={'device':device,'trial':trial,'bytes':mb*1024*1024,'sha256':h.hexdigest(),'seconds':time.monotonic()-start};r['samples'].append(row)
   current=counts(subprocess.check_output(['dmesg'],text=True));assert current==r['boot_errors'],current
 r['equal']={d:len({x['sha256'] for x in r['samples'] if x['device']==d})==1 for d in ['/dev/boot','/dev/recovery']}
except (OSError,AssertionError) as e:r['error']=str(e)
finally:v.release();b.close()
r['after_errors']=counts(subprocess.check_output(['dmesg'],text=True))
for key,args in {'clock':['sh','-c','cat /sys/kernel/debug/emmc/clock; cat /sys/kernel/debug/emmc/ios'],'ntp':['dbus-send','--system','--print-reply','--dest=net.connman','/','net.connman.Clock.GetProperties'],'sd':['sh','-c','cat /proc/partitions; cat /proc/mounts | grep -E "mmc|var/media"'],'hwdb':['sh','-c','cat /usr/lib/e900-boot/hwdb-build.json; ls -l /etc/udev/hwdb.bin /usr/lib/udev/hwdb.bin 2>/dev/null'],'radio':['sh','-c','cat /sys/module/sprdbt_tty/parameters/e900_bt_transport_stats; cat /sys/module/sprdbt_tty/parameters/e900_hci_sync_fault'],'memory':['sh','-c','uptime; head -n 3 /proc/meminfo']}.items():
 try:
  p=subprocess.run(args,capture_output=True,text=True,timeout=8);r[key]={'rc':p.returncode,'output':p.stdout+p.stderr}
 except OSError as e:r[key]={'error':str(e)}
print(json.dumps(r,indent=2))
