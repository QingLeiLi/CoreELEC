from pathlib import Path
import hashlib,json,os,shutil,subprocess
w=Path('/storage/e900-mpt685-ro-20261202');f=Path('/flash');names=['aml_autoscript','s905_autoscript','cfgload']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='8dc2390a-8e9b-4338-b2b9-4f23d2a8087b'
assert Path('/sys/block/mmcblk0/ro').read_text().strip()=='1'
assert all(sha(f/n)=='880f32e2dbd5b9d2b359d0f79d0552123f67f4852e2e742f30cf36d23139a51c' for n in names)
assert all(sha(w/'previous'/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
subprocess.run(['mount','-o','remount,rw','/flash'],check=True)
try:
 for n in names:
  t=f/(n+'.restore');shutil.copyfile(w/'previous'/n,t);t.replace(f/n)
 os.sync();assert all(sha(f/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
finally:subprocess.run(['mount','-o','remount,ro','/flash'],check=True)
report=dict(boot='8dc2390a-8e9b-4338-b2b9-4f23d2a8087b',entries_restored=True,next_boot='original USB297 normal DT',current_running='USB685 MPT RO',flash_readonly=True,emmc_written=False,additional_reboot=False)
(w/'restored.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
