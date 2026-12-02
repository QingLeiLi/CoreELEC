from pathlib import Path
import hashlib,json,os,subprocess
w=Path('/storage/e900-mpt685-ro-20261202');b=Path('/sys/block/mmcblk0')
ROWS=[{'name': 'bootloader', 'offset': 0, 'size': 4194304, 'flags': 0, 'end': 4194304}, {'name': 'reserved', 'offset': 37748736, 'size': 67108864, 'flags': 0, 'end': 104857600}, {'name': 'cache', 'offset': 113246208, 'size': 536870912, 'flags': 2, 'end': 650117120}, {'name': 'env', 'offset': 658505728, 'size': 8388608, 'flags': 0, 'end': 666894336}, {'name': 'logo', 'offset': 675282944, 'size': 33554432, 'flags': 1, 'end': 708837376}, {'name': 'recovery', 'offset': 717225984, 'size': 33554432, 'flags': 1, 'end': 750780416}, {'name': 'rsv', 'offset': 759169024, 'size': 8388608, 'flags': 1, 'end': 767557632}, {'name': 'tee', 'offset': 775946240, 'size': 8388608, 'flags': 1, 'end': 784334848}, {'name': 'crypt', 'offset': 792723456, 'size': 33554432, 'flags': 1, 'end': 826277888}, {'name': 'misc', 'offset': 834666496, 'size': 33554432, 'flags': 1, 'end': 868220928}, {'name': 'instaboot', 'offset': 876609536, 'size': 536870912, 'flags': 1, 'end': 1413480448}, {'name': 'boot', 'offset': 1421869056, 'size': 33554432, 'flags': 1, 'end': 1455423488}, {'name': 'system', 'offset': 1463812096, 'size': 1073741824, 'flags': 1, 'end': 2537553920}, {'name': 'params', 'offset': 2545942528, 'size': 67108864, 'flags': 2, 'end': 2613051392}, {'name': 'bootfiles', 'offset': 2621440000, 'size': 536870912, 'flags': 2, 'end': 3158310912}, {'name': 'swdb', 'offset': 3166699520, 'size': 16777216, 'flags': 2, 'end': 3183476736}, {'name': 'data', 'offset': 3191865344, 'size': 4626317312, 'flags': 4, 'end': 7818182656}]
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
cmd=Path('/proc/cmdline').read_text().strip()
assert boot!='e3f7a096-4286-4736-976a-8ed172d3f209'
assert 'e900_emmc_mpt=ro' in cmd and 'e900_emmc_probe_ro=' not in cmd
assert 'SYSTEM_IMAGE=SYSTEM685' in cmd and 'BOOT_IMAGE=e900-Image685' in cmd
log=subprocess.check_output(['dmesg'],text=True)
assert 'e900-emmc-mpt: existing MPT partitions=17 mode=ro; vendor maintenance skipped' in log
assert b.joinpath('ro').read_text().strip()=='1'
assert int(b.joinpath('size').read_text())*512==7818182656
stat=lambda:[int(v) for v in (b/'stat').read_text().split()]
report=dict(boot=boot,cmdline=cmd,stat_before=stat(),parts=[],mounts=[],emmc_written=False)
assert report['stat_before'][4]==0 and report['stat_before'][6]==0
for index,row in enumerate(ROWS,1):
 p=b/row['name']
 assert 'PARTN='+str(index) in (p/'uevent').read_text().splitlines()
 actual=dict(name=row['name'],device=p.name,offset=int((p/'start').read_text())*512,size=int((p/'size').read_text())*512,ro=int((p/'ro').read_text()))
 assert actual['offset']==row['offset'] and actual['size']==row['size'] and actual['ro']==1
 report['parts'].append(actual)
assert len([p for p in b.iterdir() if (p/'partition').is_file()])==17
for name in ['system','bootfiles']:
 r=next(r for r in report['parts'] if r['name']==name)
 point=Path('/run/e900-mpt685-'+name);point.mkdir()
 mounted=False
 try:
  subprocess.run(['mount','-t','ext4','-o','ro,noload,nodev,nosuid,noexec','/dev/'+r['device'],str(point)],check=True,timeout=45)
  mounted=True
  entry=[x for x in Path('/proc/mounts').read_text().splitlines() if x.split()[1]==str(point)]
  assert len(entry)==1 and 'ro' in entry[0].split()[3].split(',')
  report['mounts'].append(dict(name=name,options=entry[0].split()[3],root_entry_count=sum(1 for p in point.iterdir())))
 finally:
  if mounted:subprocess.run(['umount',str(point)],check=True,timeout=20)
  point.rmdir()
report['stat_after']=stat();assert report['stat_after'][4]==0 and report['stat_after'][6]==0
report['mmc_log']=[line for line in log.splitlines() if 'e900-emmc' in line or ('emmc' in line and any(k in line for k in ['new ','timing','width','clock','error']))]
report['services']={name:subprocess.run(['systemctl','is-active',name],stdout=subprocess.PIPE,text=True).stdout.strip() for name in ['kodi','bluetooth']}
(w/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
