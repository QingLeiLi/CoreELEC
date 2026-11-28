#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,shutil,tarfile,os
flash=Path('/var/media/COREELEC');storage=Path('/var/media/STORAGE');work=storage/'e900-build296'
mounts=[line.split() for line in Path('/proc/mounts').read_text().splitlines()]
assert any(x[0]=='/dev/mmcblk0p1' and x[1]=='/flash' for x in mounts)
assert any(x[0]=='/dev/sda1' and x[1]==str(flash) for x in mounts)
assert any(x[0]=='/dev/sda2' and x[1]==str(storage) for x in mounts)
assert Path('/sys/firmware/devicetree/base/emmc@d0074000/status').read_bytes()==b'disabled\0'
assert not (work/'DEPLOYED.json').exists()
metadata=json.loads((work/'provenance.json').read_text());files=metadata['files']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
with tarfile.open(work/'payload.tar') as t:
 assert set(t.getnames())==set(files)
 for m in t.getmembers():
  assert m.isfile() and '/' not in m.name
  with t.extractfile(m) as src,(work/m.name).open('wb') as dst:shutil.copyfileobj(src,dst)
for name,record in files.items():assert sha(work/name)==record['sha256'],name
previous=work/'previous';previous.mkdir()
for name in ['s905_autoscript','aml_autoscript','cfgload']:shutil.copy2(flash/name,previous/name)
old_drop=storage/'.config/system.d/kodi.service.d/30-e900-osd-rdma.conf'
if old_drop.exists():shutil.copy2(old_drop,previous/'30-e900-osd-rdma.conf')
archive=work/'archived294';archive.mkdir()
for name in ['SYSTEM294','e900-Image294','e900-uInitrd294','e900-dtb294']:
 src=flash/name
 if src.exists():
  dst=archive/name;shutil.copy2(src,dst);assert sha(src)==sha(dst);src.unlink()
need=sum(r['bytes'] for n,r in files.items())+16*1024*1024
assert shutil.disk_usage(flash).free>need,'Insufficient flash reserve'
for name in ['SYSTEM296','e900-Image296','e900-uInitrd296','e900-dtb296']:
 dst=flash/(name+'.new');shutil.copyfile(work/name,dst);assert sha(dst)==files[name]['sha256'];dst.rename(flash/name)
os.sync()
# Use the SYSTEM built-in OSD service, retaining the old drop-in for rollback.
if old_drop.exists():old_drop.unlink()
for name in ['s905_autoscript','aml_autoscript','cfgload']:
 dst=flash/(name+'.new');shutil.copyfile(work/'boot296.script',dst);dst.rename(flash/name)
os.sync()
report={'run':46177203143,'commit':metadata['commit'],'state':'USB deployed, not booted','boot_before':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'sd_untouched':True,'emmc_written':False,'flash_free_bytes':shutil.disk_usage(flash).free,'rollback':'build295 files retained on FAT, old scripts/drop-in in previous; build294 archived on USB storage'}
(work/'DEPLOYED.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
