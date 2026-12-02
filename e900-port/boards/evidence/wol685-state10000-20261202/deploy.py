from pathlib import Path
import hashlib,json,os,fcntl,struct,subprocess,gzip,time
w=Path('/storage/e900-wol-state10000');m=json.loads((w/'payloads.json').read_text());d=(w/'internal-state10000.dtb').read_bytes();env=(w/'env-diagnostic-private.bin').read_bytes();sha=lambda b:hashlib.sha256(b).hexdigest()
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='6eac8a18-14f8-4b35-b2b8-b4958aa9aa90'
assert sha(d)==m['new_dtb_sha256'] and sha(env)==m['env_new_record_sha256']
assert Path('/sys/block/mmcblk0/boot/start').read_text().strip()==str(1421869056//512)
assert Path('/sys/block/mmcblk0/env/start').read_text().strip()==str(658505728//512)
assert '/dev/bootfiles /flash vfat ro,' in Path('/proc/mounts').read_text()
assert not (w/'deployment.json').exists()
for name in ['boot','env']:
 assert Path('/sys/block/mmcblk0/'+name+'/ro').read_text().strip()=='0'
 assert not any(line.split()[2]=='179:'+str(12 if name=='boot' else 4) for line in Path('/proc/self/mountinfo').read_text().splitlines())
fds=[];report=dict(boot_before='6eac8a18-14f8-4b35-b2b8-b4958aa9aa90',write_ranges=[dict(device='/dev/boot',offset=32976896,bytes=len(d)),dict(device='/dev/env',offset=0,bytes=65536),dict(file='/flash/dtb.img',bytes=len(d))],bootloader_written=False,MPT_written=False,success=False)
try:
 for name,size in [('boot',33554432),('env',8388608)]:
  fd=os.open('/dev/'+name,os.O_RDWR|os.O_EXCL|os.O_NOFOLLOW);fds.append(fd)
  assert struct.unpack('<Q',fcntl.ioctl(fd,0x80001272|(struct.calcsize('P')<<16),bytes(8)))[0]==size
 oldboot=os.pread(fds[0],33554432,0);oldenv=os.pread(fds[1],8388608,0)
 assert len(oldboot)==33554432 and len(oldenv)==8388608
 assert sha(oldboot)=='8c8fd473ce7802e76a3617f7effd40362f5fcbc81a1f1ae52073ddb1f38ee1a4'
 assert sha(oldenv)=='20c564bcec76e0d6e19fe0e92e421cf769d4f950b26bb759f8d60e9bf07e950b'
 pos=m['raw_boot_dtb_offset'];old=oldboot[pos:pos+len(d)];assert sha(old)==m['old_dtb_sha256'] and sha(Path('/flash/dtb.img').read_bytes())==m['old_dtb_sha256']
 (w/'boot-before.bin.gz').write_bytes(gzip.compress(oldboot,compresslevel=1,mtime=0));(w/'env-before-private.bin').write_bytes(oldenv);os.chmod(w/'env-before-private.bin',0o600)
 (w/'fat-dtb-before.bin').write_bytes(old);os.sync()
 def write(fd,data,offset):
  done=0
  while done<len(data):
   n=os.pwrite(fd,data[done:],offset+done);assert n>0;done+=n
  os.fsync(fd);fcntl.ioctl(fd,0x1261)
 write(fds[0],d,pos);newboot=os.pread(fds[0],33554432,0)
 assert newboot==oldboot[:pos]+d+oldboot[pos+len(d):]
 subprocess.run(['mount','-o','remount,rw','/flash'],check=True)
 try:
  p=Path('/flash/dtb.img.pm-new');p.write_bytes(d);p.replace('/flash/dtb.img');os.sync();assert Path('/flash/dtb.img').read_bytes()==d
 finally:subprocess.run(['mount','-o','remount,ro','/flash'],check=True)
 write(fds[1],env,0);newenv=os.pread(fds[1],8388608,0);assert newenv==env+oldenv[65536:]
 report.update(success=True,boot_after_sha256=sha(newboot),ENV_after_sha256=sha(newenv),outside_ranges_unchanged=True)
finally:
 for fd in fds:os.close(fd)
 report['finished_epoch']=time.time();(w/'deployment.json').write_text(json.dumps(report,indent=2)+'\n');os.sync()
print(json.dumps(report),flush=True)
