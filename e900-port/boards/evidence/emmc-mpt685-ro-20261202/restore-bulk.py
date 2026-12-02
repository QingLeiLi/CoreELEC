from pathlib import Path
import hashlib,json,os,shutil,subprocess
w=Path('/storage/e900-mpt685-ro-20261202');f=Path('/flash');names=['aml_autoscript','s905_autoscript','cfgload']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='a56cdc03-8c4a-4c01-8d08-b44600858910'
assert Path('/sys/block/mmcblk0/ro').read_text().strip()=='1'
assert all(sha(f/n)=='84cd412d56abdb55adb63a7c867039d69315193a2d140b3e9fb11f07e75778ae' for n in names)
assert all(sha(w/'previous'/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
subprocess.run(['mount','-o','remount,rw','/flash'],check=True)
try:
 for n in names:
  t=f/(n+'.restore');shutil.copyfile(w/'previous'/n,t);t.replace(f/n)
 for n in ['E9BULK0','E9BULK1']:
  assert sha(f/n)==sha(w/n)
  (f/n).unlink()
 os.sync();assert all(sha(f/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
finally:subprocess.run(['mount','-o','remount,ro','/flash'],check=True)
report=dict(boot='a56cdc03-8c4a-4c01-8d08-b44600858910',entries_restored=True,next_boot='original USB297 normal DT',current_running='USB685 MPT RO',flash_readonly=True,emmc_written=False,additional_reboot=False)
(w/'bulk-restored.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
