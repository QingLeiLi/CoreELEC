from pathlib import Path
import hashlib,json,os,subprocess
w=Path('/storage/e900-aml-candidate-v3');before=json.loads((w/'protected-before.json').read_text());applied=json.loads((w/'apply-v2-20261202.json').read_text())
assert applied['success'] and applied['emmc_written'] and [x['partition'] for x in applied['completed']]==['boot','bootfiles','data']
assert sum(x['bytes'] for x in applied['completed'])==5196742656 and all(x['readback'] for x in applied['completed'])
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3a2d7060-5607-432f-afe8-1006bd51ca32'
report=dict(boot='3a2d7060-5607-432f-afe8-1006bd51ca32',protected={},mounts=[],apply_success=True,env_written=False,bl_written=False)
fd=os.open('/dev/mmcblk0',os.O_RDONLY)
try:
 for name,r in before['protected'].items():
  h=hashlib.sha256();pos=r['offset'];left=r['bytes']
  while left:
   d=os.pread(fd,min(left,1048576),pos);assert d;h.update(d);pos+=len(d);left-=len(d)
  assert h.hexdigest()==r['sha256'];report['protected'][name]=dict(sha256=h.hexdigest(),unchanged=True)
finally:os.close(fd)
# Resolve the same labels as the initramfs, not only a known hardcoded path.
for label,device in [('CE_E900BOOT','/dev/bootfiles'),('CE_E900DATA','/dev/data')]:
 p=subprocess.run(['blkid','-c','/dev/null','-L',label],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,check=True,timeout=30)
 assert os.stat(p.stdout.strip()).st_rdev==os.stat(device).st_rdev
 report.setdefault('label_resolution',{})[label]=p.stdout.strip()
for name,device,fstype,options in [('flash','/dev/bootfiles','vfat','ro,nodev,nosuid,noexec'),('storage','/dev/data','ext4','rw,nodev,nosuid,noexec')]:
 point=Path('/run/e900-installed-'+name);point.mkdir();mounted=False
 try:
  subprocess.run(['mount','-t',fstype,'-o',options,device,str(point)],check=True,timeout=45);mounted=True
  if name=='flash':
   expected={'SYSTEM':174272512,'e900-Image':29073416,'e900-uInitrd':3897666,'dtb.img':56882}
   assert all((point/n).stat().st_size==size for n,size in expected.items())
   assert 'UPDATE_DISABLED=yes' in (point/'post-sysroot.sh').read_text()
   result=dict(name=name,mounted=True,files=expected,update_disabled_hook=True)
  else:
   p=point/'.e900-phase1-write-test';data=os.urandom(4096);p.write_bytes(data)
   fd=os.open(p,os.O_RDONLY);os.fsync(fd);os.close(fd)
   assert p.read_bytes()==data;p.unlink();os.sync()
   result=dict(name=name,mounted=True,write_read_remove=True,root_uid=point.stat().st_uid,root_gid=point.stat().st_gid)
   assert (result['root_uid'],result['root_gid'])==(0,0)
  report['mounts'].append(result)
 finally:
  if mounted:subprocess.run(['umount',str(point)],check=True,timeout=30)
  point.rmdir()
report['usb_entries_unchanged']=all(hashlib.sha256((Path('/flash')/n).read_bytes()).hexdigest()=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in ['aml_autoscript','s905_autoscript','cfgload'])
assert report['usb_entries_unchanged'];report['internal_boot_validated']=False
(w/'installed-validation.json').write_text(json.dumps(report,indent=2)+'\n');os.sync();print(json.dumps(report),flush=True)
