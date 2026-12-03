from pathlib import Path
import os,mmap,struct,json,time,subprocess,signal
P=Path;clock=P('/sys/kernel/debug/emmc/clock');ios=P('/sys/kernel/debug/emmc/ios')
assert P('/proc/sys/kernel/random/boot_id').read_text().strip()=='84d46e6f-679e-4ba8-aaa1-6f69486f46a7'
assert P('/proc/device-tree/coreelec-dt-id').read_bytes().rstrip(b'\0')==b'gxlx2_p291_1g_e900v21c'
original=clock.read_text().strip();assert original=='50000000'
expected='5ff508e115fbd4594034cc30739142d2a7e9e6c493c8b5ea61977d327e777eec'
import hashlib
r={'boot':P('/proc/sys/kernel/random/boot_id').read_text().strip(),'stages':[],'block_writes':False,'maximum_read_bytes':128*1024*1024}
def logs():return subprocess.check_output(['dmesg'],text=True)
def count(s):return {'crc':s.count('data crc'),'cmd18':s.count('req failed (CMD18)')}
def regs():
 assert 'power mode:\t2 (on)' in ios.read_text()
 fd=os.open('/dev/mem',os.O_RDONLY|os.O_SYNC)
 try:
  with mmap.mmap(fd,4096,flags=mmap.MAP_SHARED,prot=mmap.PROT_READ,offset=0xd0074000) as m:
   return {k:struct.unpack_from('<I',m,o)[0] for k,o in [('clock',0),('delay',4),('adjust',8),('cfg',0x44)]}
 finally:os.close(fd)
def emit(kind,**data):print(json.dumps(dict(kind=kind,**data)),flush=True)
buf=mmap.mmap(-1,1024*1024);v=memoryview(buf);start_counts=count(logs())
def stage(name):
 before=count(logs());config=regs();start=time.monotonic();h=hashlib.sha256();fd=os.open('/dev/boot',os.O_RDONLY|os.O_DIRECT)
 try:
  for _ in range(32):
   n=os.readv(fd,[v]);assert n==len(v);h.update(v)
 finally:os.close(fd)
 after=count(logs());row={'stage':name,'ios':ios.read_text(),'regs_before':config,'regs_after':regs(),'sha256':h.hexdigest(),'seconds':time.monotonic()-start,'counts_before':before,'counts_after':after,'new_crc':after['crc']-before['crc'],'new_cmd18':after['cmd18']-before['cmd18']}
 r['stages'].append(row);emit('stage',**row)
 assert row['sha256']==expected,'Read digest mismatch: stop'
 assert after['crc']-start_counts['crc']<=8,'CRC budget exceeded: stop'
 return row
try:
 baseline=stage('A_reference_50MHz')
 if baseline['new_crc']==0:r['conclusion']='not_reproduced_at_50MHz; no frequency experiment'
 else:
  before=regs();clock.write_text('25000000');after=regs()
  assert (before['clock']&~0x3f)==(after['clock']&~0x3f),'More than divider changed'
  assert all(before[k]==after[k] for k in ['delay','adjust','cfg'])
  emit('clock_changed',before=before,after=after)
  b1=stage('B_25MHz_first')
  if b1['new_crc']:r['conclusion']='25MHz_still_errors; stop'
  else:
   b2=stage('B_25MHz_second')
   if b2['new_crc']:r['conclusion']='25MHz_second_read_errors; stop'
   else:
    before=regs();clock.write_text(original);after=regs()
    assert (before['clock']&~0x3f)==(after['clock']&~0x3f)
    assert all(before[k]==after[k] for k in ['delay','adjust','cfg'])
    a2=stage('A_restored_50MHz')
    r['conclusion']='frequency_dependent_crc_reproduced' if a2['new_crc'] else '50MHz_not_reproduced_after_return; inconclusive'
except (OSError,AssertionError) as e:r['error']=str(e)
finally:
 clock.write_text(original);r['restored_clock']=clock.read_text().strip();r['final_regs']=regs();r['final_counts']=count(logs());r['error_lines']=[x for x in logs().splitlines() if any(z in x for z in ['e900-emmc:','data crc','rx_phase','req failed (CMD18)'])][-80:]
 v.release();buf.close();emit('result',**r)
