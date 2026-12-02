from pathlib import Path
import hashlib,json,os,struct,subprocess,zlib
w=Path('/storage/e900-env-phase2');boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();cmd=Path('/proc/cmdline').read_text().strip();words=cmd.split()
assert boot!='39b6af0e-1cd9-469a-b0ca-78d76accac77'
assert all(v in words for v in ['e900_internal=1','boot=LABEL=CE_E900BOOT','disk=LABEL=CE_E900DATA','e900_emmc_mpt=rw','loglevel=7','systemd.show_status=auto'])
assert not any(v.startswith('e900_internal_trial=') for v in words)
mounts=[line.split() for line in Path('/proc/mounts').read_text().splitlines()]
flash=next(v for v in mounts if v[1]=='/flash');storage=next(v for v in mounts if v[1]=='/storage');root=next(v for v in mounts if v[1]=='/')
assert os.stat(flash[0]).st_rdev==os.stat('/dev/bootfiles').st_rdev
assert os.stat(storage[0]).st_rdev==os.stat('/dev/data').st_rdev
assert root[0].startswith('/dev/loop') and root[2]=='squashfs'
back=Path('/sys/block/'+Path(root[0]).name+'/loop/backing_file').read_text().strip();assert back=='/flash/SYSTEM'
uf=next(v for v in mounts if v[0]=='/dev/sda1');usb=Path(uf[1]);names=['aml_autoscript','s905_autoscript','cfgload']
assert all(hashlib.sha256((usb/n).read_bytes()).hexdigest()=='e6dd623bd1ea3341c861b075854255a97df593984ed16fd14cab234fa557e2ac' for n in names)
assert all(hashlib.sha256((usb/(n+'.e900-env-test')).read_bytes()).hexdigest()=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
assert not Path('/sys/block/mmcblk1').exists()
fd=os.open('/dev/env',os.O_RDONLY)
try:e=os.pread(fd,8388608,0)
finally:os.close(fd)
expected=json.loads((w/'env-write.json').read_text());assert hashlib.sha256(e).hexdigest()==expected['env_after_sha256']
assert e[:65536]==(w/'candidate-private.bin').read_bytes();assert struct.unpack_from('<I',e)[0]==zlib.crc32(e[4:65536])
r=dict(boot=boot,cmdline=cmd,persistent_env_boot_verified=True,USB_connected=True,USB_boot_scripts_absent=False,internal_default_USB_bridge_reboot_passed=True,SD_absent=True,physical_USB_unplug_test=False,flash_mount=flash,storage_mount=storage,root_mount=root,SYSTEM_backing_file=back,env_after_sha256=expected['env_after_sha256'],env_persisted_after_reboot=True,bootargs_separator_correct=True,upstream_ota_disabled=Path('/dev/.update_disabled').exists(),picture_verified=False)
r['services']={n:subprocess.run(['systemctl','is-active',n],stdout=subprocess.PIPE,text=True).stdout.strip() for n in ['kodi','bluetooth','connman']}
(w/'bridge-reboot-result.json').write_text(json.dumps(r,indent=2)+'\n');os.sync();print(json.dumps(r),flush=True)
