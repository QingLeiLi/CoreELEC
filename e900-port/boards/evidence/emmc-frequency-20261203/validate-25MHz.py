from pathlib import Path
import os,mmap,json,time,subprocess,hashlib,struct
P=Path;clock=P('/sys/kernel/debug/emmc/clock');ios=P('/sys/kernel/debug/emmc/ios')
assert P('/proc/sys/kernel/random/boot_id').read_text().strip()=='84d46e6f-679e-4ba8-aaa1-6f69486f46a7'
assert clock.read_text().strip()=='50000000'
r={'boot':P('/proc/sys/kernel/random/boot_id').read_text().strip(),'block_writes':False}
def counts():
 s=subprocess.check_output(['dmesg'],text=True)
 return {x:s.count(x) for x in ['data crc','req failed (CMD18)','I/O error','response crc']}
def regs():
 assert 'power mode:\t2 (on)' in ios.read_text()
 fd=os.open('/dev/mem',os.O_RDONLY|os.O_SYNC)
 try:
  with mmap.mmap(fd,4096,flags=mmap.MAP_SHARED,prot=mmap.PROT_READ,offset=0xd0074000) as m:return {k:struct.unpack_from('<I',m,o)[0] for k,o in [('clock',0),('delay',4),('adjust',8),('cfg',0x44)]}
 finally:os.close(fd)
b=mmap.mmap(-1,1024*1024);v=memoryview(b);test=P('/storage/.cache/e900-emmc-25MHz-84d46e6f.tmp');success=False
assert not test.exists();r['before_counts']=counts();r['before_regs']=regs()
try:
 clock.write_text('25000000');r['after_clock_regs']=regs();assert (r['before_regs']['clock']&~0x3f)==(r['after_clock_regs']['clock']&~0x3f)
 assert all(r['before_regs'][k]==r['after_clock_regs'][k] for k in ['delay','adjust','cfg'])
 h=hashlib.sha256();start=time.monotonic();fd=os.open('/dev/boot',os.O_RDONLY|os.O_DIRECT)
 try:
  for _ in range(32):assert os.readv(fd,[v])==len(v);h.update(v)
 finally:os.close(fd)
 assert h.hexdigest()=='5ff508e115fbd4594034cc30739142d2a7e9e6c493c8b5ea61977d327e777eec'
 r['raw_read']={'bytes':32*1024*1024,'sha256':h.hexdigest(),'seconds':time.monotonic()-start};assert counts()==r['before_counts']
 payload=hashlib.shake_256(b'E900-ordinary-file-write-validation-20261203').digest(1024*1024)
 start=time.monotonic();fd=os.open(test,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  offset=0
  while offset<len(payload):
   n=os.write(fd,payload[offset:]);assert n>0;offset+=n
  os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(test,os.O_RDONLY|os.O_DIRECT)
 try:assert os.readv(fd,[v])==len(v);assert hashlib.sha256(v).digest()==hashlib.sha256(payload).digest()
 finally:os.close(fd)
 r['ordinary_file']={'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),'fsync_direct_read_match':True,'seconds':time.monotonic()-start}
 assert counts()==r['before_counts'];success=True
except (OSError,AssertionError) as e:r['error']=str(e)
finally:
 if test.exists():test.unlink();fd=os.open(test.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 if not success:clock.write_text('50000000')
 r['success']=success;r['final_clock']=clock.read_text().strip();r['final_regs']=regs();r['final_counts']=counts();r['file_removed']=not test.exists();r['ios']=ios.read_text()
 v.release();b.close();print(json.dumps(r,indent=2),flush=True)
