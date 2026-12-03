"""Bounded same-boot V3 read plus ordinary-file fsync/direct-read check."""
from pathlib import Path
import os,mmap,struct,json,time,subprocess,hashlib
P=Path;root=P('/storage/e900-validation-47076789435');boot=P('/proc/sys/kernel/random/boot_id').read_text().strip()
assert boot=='b5f8a45e-a265-4272-849d-5174fbce195c'
assert P('/proc/device-tree/emmc@d0074000/compatible').read_bytes()==b'amlogic, meson-mmc-gxlx2\0'
ios=P('/sys/kernel/debug/emmc/ios');assert '3 (8 bits)' in ios.read_text() and '8 (mmc DDR52)' in ios.read_text()
expected=next(json.loads(x)['raw_after'] for x in (root/'deployment.jsonl').read_text().splitlines() if json.loads(x)['kind']=='preflight')
def logs():return subprocess.check_output(['dmesg'],text=True)
def counts():
 s=logs();return {t:s.count(t) for t in ['data crc','req failed','EXT4-fs error','I/O error']}
r={'boot':boot,'ios':ios.read_text(),'before_counts':counts(),'reads':[],'block_writes':False,'suspend_performed':False}
buf=mmap.mmap(-1,1024*1024);v=memoryview(buf);test=root/'v3-ordinary-file-test.tmp'
assert not test.exists()
try:
 for iteration in range(2):
  start=time.monotonic();h=hashlib.sha256();fd=os.open('/dev/boot',os.O_RDONLY|os.O_DIRECT)
  try:
   for _ in range(32):assert os.readv(fd,[v])==len(v);h.update(v)
  finally:os.close(fd)
  seconds=time.monotonic()-start;r['reads'].append({'bytes':32*1024*1024,'seconds':seconds,'MiB_s':32/seconds,'sha256':h.hexdigest()})
  assert h.hexdigest()==expected,'Raw boot digest mismatch'
  assert counts()==r['before_counts'],'New storage error; stop'
 payload=hashlib.shake_256(b'E900-V3-bounded-file-check-20261203').digest(1024*1024)
 start=time.monotonic();fd=os.open(test,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  offset=0
  while offset<len(payload):offset+=os.write(fd,payload[offset:])
  os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(test,os.O_RDONLY|os.O_DIRECT)
 try:assert os.readv(fd,[v])==len(v);assert hashlib.sha256(v).digest()==hashlib.sha256(payload).digest()
 finally:os.close(fd)
 r['file_write']={'bytes':len(payload),'fsync_direct_read_match':True,'seconds':time.monotonic()-start}
 assert counts()==r['before_counts'],'New file storage error'
 r['success']=True
except (OSError,AssertionError) as e:r['error']=str(e);r['success']=False
finally:
 if test.exists():
  test.unlink();fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
 r['final_counts']=counts();r['file_removed']=not test.exists()
 print(json.dumps(r,indent=2))
