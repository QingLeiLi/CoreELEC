from pathlib import Path
import hashlib,json,os,subprocess
f=Path('/var/media/COREELEC');names=['aml_autoscript','s905_autoscript','cfgload'];w=Path('/storage/e900-env-phase2')
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='1fc63a45-97be-4b53-b51a-d9322d23fddb'
r=json.loads((w/'env-write.json').read_text());assert r['success'] and r['readback_match'] and r['tail_unchanged']
assert '/dev/sda1 '+str(f)+' vfat ' in Path('/proc/mounts').read_text()
for n in names:
 assert hashlib.sha256((f/n).read_bytes()).hexdigest()=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53'
 assert not (f/(n+'.e900-env-test')).exists()
subprocess.run(['mount','-o','remount,rw',str(f)],check=True)
try:
 for n in names:(f/n).rename(f/(n+'.e900-env-test'))
 os.sync();assert all(not (f/n).exists() for n in names)
 assert all(hashlib.sha256((f/(n+'.e900-env-test')).read_bytes()).hexdigest()=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
except BaseException:
 for n in names:
  p=f/(n+'.e900-env-test')
  if p.exists():p.rename(f/n)
 os.sync();raise
finally:subprocess.run(['mount','-o','remount,ro',str(f)],check=True)
report=dict(boot_before=r['boot'],USB_connected=True,USB_known_boot_scripts_absent=True,SD_absent=True,bootloader_env_test='new persistent start_emmc_autoscript, no USB trigger',backup_suffix='.e900-env-test')
(w/'usb-bypass.json').write_text(json.dumps(report,indent=2)+'\n');os.sync();print(json.dumps(report),flush=True)
