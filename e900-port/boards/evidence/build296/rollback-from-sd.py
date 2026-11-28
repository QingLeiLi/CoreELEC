#!/usr/bin/env python3
"""Run only after booting the preserved SD, with USB attached."""
from pathlib import Path
import shutil,os
flash=Path('/var/media/COREELEC');storage=Path('/var/media/STORAGE');work=storage/'e900-build296'
mounts=[x.split() for x in Path('/proc/mounts').read_text().splitlines()]
assert any(x[0].startswith('/dev/mmcblk') and x[1]=='/flash' for x in mounts)
assert any(x[0]=='/dev/sda1' and x[1]==str(flash) for x in mounts)
for name in ['SYSTEM295','e900-Image295','e900-uInitrd295','e900-dtb295']:assert (flash/name).is_file()
for name in ['s905_autoscript','aml_autoscript','cfgload']:
 shutil.copy2(work/'previous'/name,flash/(name+'.rollback'))
 (flash/(name+'.rollback')).rename(flash/name)
old=work/'previous/30-e900-osd-rdma.conf'
if old.exists():shutil.copy2(old,storage/'.config/system.d/kodi.service.d/30-e900-osd-rdma.conf')
os.sync();print('USB entry restored to build295; no reboot performed')
