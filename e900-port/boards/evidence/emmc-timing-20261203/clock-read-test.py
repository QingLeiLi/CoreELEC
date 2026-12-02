from pathlib import Path
import os,mmap,hashlib,time,json,subprocess
clock=Path('/sys/kernel/debug/emmc/clock');ios=Path('/sys/kernel/debug/emmc/ios')
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='42370926-fbbc-4651-9785-0eb11f0e4551'
old=clock.read_text().strip();assert old=='50000000'
r={'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'method':'O_RDONLY|O_DIRECT, boot/recovery first 8MiB x2 per clock, no block writes','stages':[]}
buffer=mmap.mmap(-1,1024*1024);v=memoryview(buffer)
def stage(name):
 before=subprocess.check_output(['dmesg'],text=True);row={'stage':name,'clock':clock.read_text().strip(),'ios':ios.read_text(),'samples':[]};r['stages'].append(row)
 for path in ['/dev/boot','/dev/recovery']:
  for trial in range(2):
   fd=os.open(path,os.O_RDONLY|os.O_DIRECT);h=hashlib.sha256();start=time.monotonic()
   try:
    for _ in range(8):
     n=os.readv(fd,[v]);assert n==len(v),(path,n);h.update(v)
   finally:os.close(fd)
   row['samples'].append({'path':path,'trial':trial,'bytes':8*1024*1024,'sha256':h.hexdigest(),'seconds':time.monotonic()-start})
 after=subprocess.check_output(['dmesg'],text=True);row['new_crc']=after.count('data crc')-before.count('data crc');row['new_cmd18_failure']=after.count('req failed (CMD18)')-before.count('req failed (CMD18)')
 assert row['new_crc']==0 and row['new_cmd18_failure']==0,'Stop on new CRC'
try:
 stage('reference_50MHz');clock.write_text('25000000');stage('temporary_25MHz')
finally:
 clock.write_text(old);v.release();buffer.close();r['restored_clock']=clock.read_text().strip();r['restored_ios']=ios.read_text()
 print(json.dumps(r,indent=2),flush=True)
