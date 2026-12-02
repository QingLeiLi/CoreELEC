from pathlib import Path
import fcntl,hashlib,json,os,stat,struct,time,zlib
w=Path('/storage/e900-env-phase2');EXPECTED_NEW='30a2d46548d0222197f8e5e318dd509fe6ec85532e4ed2827609ca5871a3be6f'
EXPECTED_OLD='95d4f594fbf00fc981ec84da29b11aac104b0a599682baa32b6ac1a04ab70764'
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
assert boot=='1fc63a45-97be-4b53-b51a-d9322d23fddb'
assert 'e900_internal=1' in Path('/proc/cmdline').read_text().split()
p=Path('/sys/block/mmcblk0/env')
assert int((p/'start').read_text())*512==658505728 and int((p/'size').read_text())*512==8388608
assert (p/'ro').read_text().strip()=='0' and (p/'dev').read_text().strip()=='179:4'
assert not any(line.split()[2]=='179:4' for line in Path('/proc/self/mountinfo').read_text().splitlines())
new=(w/'candidate-private.bin').read_bytes();assert len(new)==65536 and hashlib.sha256(new).hexdigest()==EXPECTED_NEW
assert struct.unpack_from('<I',new)[0]==zlib.crc32(new[4:])
def fields(record):
 rows=record[4:].split(b'\0\0',1)[0].split(b'\0');pairs=[r.split(b'=',1) for r in rows]
 values=dict(pairs);assert len(values)==len(rows);return values

def region_hashes():
 fd=os.open('/dev/mmcblk0',os.O_RDONLY)
 try:
  return {name:hashlib.sha256(os.pread(fd,size,offset)).hexdigest() for name,offset,size in [('bootloader',0,4194304),('mpt',37748736,704)]}
 finally:os.close(fd)
def save(r):
 t=w/'env-write.json.tmp'
 with t.open('x') as f:json.dump(r,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
 t.replace(w/'env-write.json');fd=os.open(w,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
assert not (w/'env-write.json').exists() and not (w/'original-env.bin').exists()
before_regions=region_hashes();r=dict(boot=boot,start=time.time(),scope=dict(device='/dev/env',absolute_offset=658505728,bytes=65536),private_values_exported=False,emmc_written=False,success=False,protected_before=before_regions)
fd=os.open('/dev/env',os.O_RDWR|os.O_EXCL|os.O_NOFOLLOW)
try:
 st=os.fstat(fd);assert stat.S_ISBLK(st.st_mode) and (os.major(st.st_rdev),os.minor(st.st_rdev))==(179,4)
 req=0x80001272|(struct.calcsize('P')<<16)
 assert struct.unpack('<Q',fcntl.ioctl(fd,req,bytes(8)))[0]==8388608
 old=os.pread(fd,8388608,0);assert len(old)==8388608 and hashlib.sha256(old).hexdigest()==EXPECTED_OLD
 assert struct.unpack_from('<I',old)[0]==zlib.crc32(old[4:65536])
 a,b=fields(old[:65536]),fields(new)
 assert set(a)==set(b) and [k for k in a if a[k]!=b[k]]==[b'start_emmc_autoscript']
 assert b'loglevel=7 ";' in b[b'start_emmc_autoscript']
 with (w/'original-env.bin').open('xb') as f:f.write(old);f.flush();os.fsync(f.fileno())
 os.chmod(w/'original-env.bin',0o600);os.sync()
 r.update(original_env_sha256=EXPECTED_OLD,candidate_record_sha256=EXPECTED_NEW,changed_keys=['start_emmc_autoscript'],backup=str(w/'original-env.bin'))
 save(r)
 r['emmc_written']=True;save(r)
 done=0
 while done<len(new):
  n=os.pwrite(fd,new[done:],done);assert n>0;done+=n
 os.fsync(fd);fcntl.ioctl(fd,0x1261)
 actual=os.pread(fd,8388608,0);assert len(actual)==8388608
 assert actual[:65536]==new and actual[65536:]==old[65536:]
 assert fields(actual[:65536])==b
 changed=[i for i in range(65536) if old[i]!=actual[i]]
 r.update(readback_match=True,tail_unchanged=True,changed_byte_count=len(changed),changed_relative_bounds=[min(changed),max(changed)],env_after_sha256=hashlib.sha256(actual).hexdigest(),success=True)
except BaseException as e:
 r['error']=type(e).__name__+': '+str(e);raise
finally:
 os.close(fd);r['end']=time.time();save(r)
after=region_hashes();assert after==before_regions;r['protected_after']=after;save(r)
print(json.dumps(r),flush=True)
