from pathlib import Path
import hashlib,json,os,shutil,subprocess
f=Path('/var/media/COREELEC');w=Path('/storage/e900-env-phase2');names=['aml_autoscript','s905_autoscript','cfgload']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='493cb627-9620-43e4-b596-91d515f023ca'
assert '/dev/sda1 '+str(f)+' vfat ' in Path('/proc/mounts').read_text()
assert all(sha(f/n)=='e6dd623bd1ea3341c861b075854255a97df593984ed16fd14cab234fa557e2ac' for n in names)
assert all(sha(f/(n+'.e900-env-test'))=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
assert all((f/n).is_file() and (f/n).stat().st_size>0 for n in ['e900-Image297','e900-uInitrd297','e900-dtb297-suspend10000','SYSTEM297'])
subprocess.run(['mount','-o','remount,rw',str(f)],check=True)
try:
 for n in names:
  t=f/(n+'.usb-priority-new');shutil.copyfile(f/(n+'.e900-env-test'),t);t.replace(f/n)
 os.sync();assert all(sha(f/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
finally:subprocess.run(['mount','-o','remount,ro',str(f)],check=True)
r=dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),policy='USB297 first when inserted; persistent eMMC when absent',usb_scripts_sha256='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53',backup_preserved=True,usb_payloads_unchanged=True,USB_fat_readonly=True,ENV_written=False,reboot=False,current_system='eMMC')
(w/'usb-priority-restored.json').write_text(json.dumps(r,indent=2)+'\n');os.sync();print(json.dumps(r),flush=True)
