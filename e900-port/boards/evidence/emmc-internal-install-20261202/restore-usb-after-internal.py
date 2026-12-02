from pathlib import Path
import hashlib,json,os,shutil,subprocess
rf=Path('/var/media/COREELEC');rs=Path('/var/media/STORAGE/e900-aml-candidate-v3');names=['aml_autoscript','s905_autoscript','cfgload']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert 'e900_internal_trial=20261202p1' in Path('/proc/cmdline').read_text().split()
assert os.stat('/dev/sda1').st_rdev!=os.stat('/dev/bootfiles').st_rdev
mounts=[r.split() for r in Path('/proc/mounts').read_text().splitlines()]
assert any(r[0]=='/dev/sda1' and r[1]==str(rf) for r in mounts)
assert all(sha(rf/n)=='e552e7167a6cba4c8ac5774b12a1a2020b59490a36e10203bf03eada0cc5fada' for n in names)
assert all(sha(rs/'original-entries'/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
for n in names:
 p=rf/(n+'.original');shutil.copyfile(rs/'original-entries'/n,p);p.replace(rf/n)
os.sync();assert all(sha(rf/n)=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
subprocess.run(['mount','-o','remount,ro',str(rf)],check=True)
r=dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),current_system='internal eMMC',usb_entries_restored=True,next_boot='USB297 if USB remains inserted',env_written=False,USB_fat_readonly=True)
Path('/storage/e900-phase1-usb-restored.json').write_text(json.dumps(r,indent=2)+'\n');(rs/'internal-usb-restored.json').write_text(json.dumps(r,indent=2)+'\n');os.sync();print(json.dumps(r),flush=True)
