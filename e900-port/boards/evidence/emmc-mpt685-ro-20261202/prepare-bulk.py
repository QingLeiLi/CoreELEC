from pathlib import Path
import hashlib,json,os,struct,subprocess,time,zlib
w=Path('/storage/e900-mpt685-ro-20261202');f=Path('/flash')
ENTRIES=[{'role': 'Image', 'partition': 'boot', 'offset': 0, 'bytes': 29073416, 'read_bytes': 29073920, 'load_address': 285212672}, {'role': 'uInitrd', 'partition': 'boot', 'offset': 29077504, 'bytes': 3897666, 'read_bytes': 3897856, 'load_address': 352321536}, {'role': 'board.dtb', 'partition': 'boot', 'offset': 32976896, 'bytes': 56882, 'read_bytes': 57344, 'load_address': 402653184}]
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='8dc2390a-8e9b-4338-b2b9-4f23d2a8087b'
assert Path('/sys/block/mmcblk0/ro').read_text().strip()=='1'
names=['aml_autoscript','s905_autoscript','cfgload']
sha=lambda b:hashlib.sha256(b).hexdigest()
assert all(sha((f/n).read_bytes())=='18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53' for n in names)
report=dict(boot_before='8dc2390a-8e9b-4338-b2b9-4f23d2a8087b',references=[],emmc_written=False)
fd=os.open('/dev/boot',os.O_RDONLY)
try:
 for i,e in enumerate(ENTRIES[:2]):
  data=os.pread(fd,e['read_bytes'],e['offset']);assert len(data)==e['read_bytes']
  name='E9BULK'+str(i);(w/name).write_bytes(data)
  report['references'].append(dict(name=name,offset=e['offset'],bytes=len(data),sha256=sha(data)))
finally:os.close(fd)
original=(w/'probe.script').read_bytes();text=original[72:].decode()
cmds=[]
for i,e in enumerate(ENTRIES[:2]):
 flag='e900_read'+str(i)
 cmds += ['  setenv '+flag+' fail', '  if fatload usb 0:1 0x22000000 E9BULK'+str(i)+'; then',
          '    if store read boot 0x20000000 0x%x 0x%x; then'%(e['offset'],e['read_bytes']),
          '      if cmp.b 0x20000000 0x22000000 0x%x; then'%e['read_bytes'],
          '        setenv '+flag+' pass','      fi','    fi','  fi']
text=text.replace('if usb dev 0; then','if usb dev 0; then\n'+'\n'.join(cmds))
text=text.replace('e900_emmc_mpt=ro ssh','e900_emmc_mpt=ro e900_named_bulk=${e900_read0} e900_named_offset=${e900_read1} ssh')
assert text.count('store read boot ')==2 and 'saveenv' not in text
body=struct.pack('>II',len(text.encode()),0)+text.encode();header=list(struct.unpack('>7I4B32s',original[:64]));header[1]=0;header[2]=int(time.time());header[3]=len(body);header[6]=zlib.crc32(body);header[11]=b'E900 named read size-offset test';header[1]=zlib.crc32(struct.pack('>7I4B32s',*header));script=struct.pack('>7I4B32s',*header)+body
(w/'bulk-probe.src').write_text(text);(w/'bulk-probe.script').write_bytes(script)
report['script_sha256']=sha(script)
subprocess.run(['mount','-o','remount,rw','/flash'],check=True)
try:
 for ref in report['references']:
  n=ref['name'];assert not (f/n).exists();(f/n).write_bytes((w/n).read_bytes());assert sha((f/n).read_bytes())==ref['sha256']
 os.sync()
 for n in names:
  p=f/(n+'.bulk-new');p.write_bytes(script);p.replace(f/n)
 os.sync();assert all(sha((f/n).read_bytes())==report['script_sha256'] for n in names)
except BaseException:
 for n in names:(f/n).write_bytes((w/'previous'/n).read_bytes())
 os.sync();raise
finally:subprocess.run(['mount','-o','remount,ro','/flash'],check=True)
(w/'bulk-prepared.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
