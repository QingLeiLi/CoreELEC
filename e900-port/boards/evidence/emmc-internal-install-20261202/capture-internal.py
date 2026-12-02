from pathlib import Path
import hashlib,json,os,subprocess,time
PROTECTED={'bootloader-first4m': {'offset': 0, 'bytes': 4194304, 'sha256': '5f1b73251f722d218f95588c9425fcd49682e2ee34e9a68561fbe9f76a9b98bf'}, 'mpt': {'offset': 37748736, 'bytes': 704, 'sha256': '00f2930e7c43dbd6e4ccee8b8bd41e6973c97ceff8646b07e459fafcdd4a22e1'}, 'env': {'offset': 658505728, 'bytes': 8388608, 'sha256': '95d4f594fbf00fc981ec84da29b11aac104b0a599682baa32b6ac1a04ab70764'}}
cmd=Path('/proc/cmdline').read_text().strip();boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
assert boot!='3a2d7060-5607-432f-afe8-1006bd51ca32'
assert all(x in cmd.split() for x in ['e900_internal=1','e900_internal_trial=20261202p1','boot=LABEL=CE_E900BOOT','disk=LABEL=CE_E900DATA','e900_emmc_mpt=rw'])
mounts=[line.split() for line in Path('/proc/mounts').read_text().splitlines()]
flash=next(r for r in mounts if r[1]=='/flash');storage=next(r for r in mounts if r[1]=='/storage');root=next(r for r in mounts if r[1]=='/')
assert os.stat(flash[0]).st_rdev==os.stat('/dev/bootfiles').st_rdev
assert os.stat(storage[0]).st_rdev==os.stat('/dev/data').st_rdev
assert root[2]=='squashfs' and root[0].startswith('/dev/loop')
back=Path('/sys/block/'+Path(root[0]).name+'/loop/backing_file').read_text().strip();assert back=='/flash/SYSTEM'
assert Path('/dev/.update_disabled').exists()
p=Path('/storage/.e900-phase1-root-write-test');assert not p.exists();data=os.urandom(4096);p.write_bytes(data)
fd=os.open(p,os.O_RDONLY);os.fsync(fd);os.close(fd);assert p.read_bytes()==data;p.unlink();os.sync()
r=dict(boot=boot,cmdline=cmd,flash_mount=flash,storage_mount=storage,root_mount=root,SYSTEM_backing_file=back,internal_root_verified=True,storage_write_read_remove=True,upstream_ota_disabled=True,bootloader_env_modified_by_installer=False,protected={})
fd=os.open('/dev/mmcblk0',os.O_RDONLY)
try:
 for name,part in PROTECTED.items():
  h=hashlib.sha256();pos=part['offset'];left=part['bytes']
  while left:
   d=os.pread(fd,min(left,1048576),pos);assert d;h.update(d);pos+=len(d);left-=len(d)
  actual=h.hexdigest();r['protected'][name]=dict(sha256=actual,unchanged=actual==part['sha256']);assert actual==part['sha256']
finally:os.close(fd)
r['services']={name:subprocess.run(['systemctl','is-active',name],stdout=subprocess.PIPE,text=True).stdout.strip() for name in ['kodi','bluetooth','connman']}
r['os_release']=Path('/etc/os-release').read_text().splitlines()
r['internal_blkid']=subprocess.check_output(['blkid','/dev/bootfiles','/dev/data'],text=True).splitlines()
r['usb_mounts']=[row for row in mounts if row[0] in ['/dev/sda1','/dev/sda2']]
r['picture_verified']=False;r['standalone_without_USB_verified']=False
Path('/storage/e900-phase1-internal-validation.json').write_text(json.dumps(r,indent=2)+'\n');os.sync();print(json.dumps(r),flush=True)
