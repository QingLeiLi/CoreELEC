from pathlib import Path
import hashlib,json,os,shutil,subprocess
w=Path('/storage/e900-env-phase2');f=Path('/var/media/COREELEC');names=['aml_autoscript','s905_autoscript','cfgload']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='39b6af0e-1cd9-469a-b0ca-78d76accac77'
assert json.loads((w/'persistent-boot-result.json').read_text())['persistent_env_boot_verified']
assert all(not (f/n).exists() for n in names)
assert all(sha(f/(n+'.e900-env-test'))=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
assert sha(w/'internal-default-usb-rescue.script')=='e6dd623bd1ea3341c861b075854255a97df593984ed16fd14cab234fa557e2ac'
subprocess.run(['mount','-o','remount,rw',str(f)],check=True)
try:
 for n in names:
  t=f/(n+'.bridge-new');shutil.copyfile(w/'internal-default-usb-rescue.script',t);t.replace(f/n)
 os.sync();assert all(sha(f/n)=='e6dd623bd1ea3341c861b075854255a97df593984ed16fd14cab234fa557e2ac' for n in names)
except BaseException:
 for n in names:shutil.copyfile(f/(n+'.e900-env-test'),f/n)
 os.sync();raise
finally:subprocess.run(['mount','-o','remount,ro',str(f)],check=True)
r=dict(boot_before='39b6af0e-1cd9-469a-b0ca-78d76accac77',USB_script_policy='call persistent internal boot; if loader returns use unchanged USB297 payloads',script_sha256='e6dd623bd1ea3341c861b075854255a97df593984ed16fd14cab234fa557e2ac',original_scripts_preserved=True,original_suffix='.e900-env-test',USB_fat_readonly=True,ENV_written_by_this_step=False)
(w/'usb-bridge.json').write_text(json.dumps(r,indent=2)+'\n');os.sync();print(json.dumps(r),flush=True)
