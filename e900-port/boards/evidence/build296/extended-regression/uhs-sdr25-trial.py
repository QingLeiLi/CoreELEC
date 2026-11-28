#!/usr/bin/env python3
"""One build296 SDR25@50MHz trial; prepare, activate or restore only, no reboot."""
from pathlib import Path
import hashlib,json,struct,zlib,subprocess,os,sys
base=Path('/storage/e900-build296/hevc-boot-uhs-wol')
work=base/'uhs-sdr25-50m';flash=Path('/flash')
names=['s905_autoscript','aml_autoscript','cfgload']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def image(script):
 body=struct.pack('>II',len(script),0)+script
 h=bytearray(struct.pack('>7I4B32s',0x27051956,0,0,len(body),0,0,zlib.crc32(body),5,2,6,0,b'E900 SDR25 50MHz trial'))
 struct.pack_into('>I',h,4,zlib.crc32(h));return h+body
def mount(mode):subprocess.run(['mount','-o','remount,'+mode,'/flash'],check=True)
def store(name,data):
 p=flash/(name+'.new')
 with p.open('wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
 p.rename(flash/name)
assert 'SYSTEM_IMAGE=SYSTEM296' in Path('/proc/cmdline').read_text().split()
assert any(x.split()[:2]==['/dev/sda1','/flash'] for x in Path('/proc/mounts').read_text().splitlines())
assert Path('/sys/firmware/devicetree/base/emmc@d0074000/status').read_bytes()==b'disabled\0'
assert Path('/sys/class/vdec/vdec_status').read_text().strip()=='No vdec.'
action=sys.argv[1]
if action=='prepare':
 assert not work.exists();work.mkdir();previous=work/'previous';previous.mkdir()
 for n in names:(previous/n).write_bytes((flash/n).read_bytes())
 b=(previous/names[0]).read_bytes();assert all((previous/n).read_bytes()==b for n in names)
 s=b[72:].decode();assert s.count('e900-dtb296')==1 and 'e900_uhs_trial=' not in s
 s=s.replace('e900-dtb296','e900-dtb296-sdr25-50m').replace('loglevel=4 ', 'loglevel=4 e900_uhs_trial=sdr25_50 ')
 (work/'trial.script').write_bytes(image(s.encode()))
 metadata=json.loads((base/'e900-dtb296-sdr25-50m.json').read_text())
 assert sha(flash/'e900-dtb296')==metadata['source_sha256']
 assert sha(base/'e900-dtb296-sdr25-50m')==metadata['output_sha256']
 mount('rw')
 try:store('e900-dtb296-sdr25-50m',(base/'e900-dtb296-sdr25-50m').read_bytes());os.sync()
 finally:mount('ro')
 (work/'READY').write_text('DTB staged; original boot entry remains active\n')
 print('PREPARED_NOT_ACTIVATED')
elif action in ['activate','restore']:
 assert (work/'READY').exists()
 trial=(work/'trial.script').read_bytes()
 for n in names:assert (flash/n).read_bytes() in [trial,(work/'previous'/n).read_bytes()]
 mount('rw')
 try:
  for n in names:store(n,trial if action=='activate' else (work/'previous'/n).read_bytes())
  os.sync()
 finally:mount('ro')
 (work/'LAST_ACTION').write_text(action+'\n')
 print(action.upper()+'_NO_REBOOT')
else:raise ValueError('Expected prepare, activate or restore')
