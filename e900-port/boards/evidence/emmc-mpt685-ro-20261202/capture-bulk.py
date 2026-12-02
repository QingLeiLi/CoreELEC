from pathlib import Path
import json,subprocess
w=Path('/storage/e900-mpt685-ro-20261202')
cmd=Path('/proc/cmdline').read_text().strip()
assert all(v in cmd.split() for v in ['e900_named_bulk=pass','e900_named_offset=pass','e900_emmc_mpt=ro','SYSTEM_IMAGE=SYSTEM685'])
assert Path('/sys/block/mmcblk0/ro').read_text().strip()=='1'
stat=[int(v) for v in Path('/sys/block/mmcblk0/stat').read_text().split()]
assert stat[4]==0 and stat[6]==0
r=dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),cmdline=cmd,prepared=json.loads((w/'bulk-prepared.json').read_text()),bulk_read_match=True,nonzero_offset_match=True,emmc_user_block_stat=stat,emmc_written=False,internal_boot_validated=False)
r['services']={n:subprocess.run(['systemctl','is-active',n],stdout=subprocess.PIPE,text=True).stdout.strip() for n in ['kodi','bluetooth']}
(w/'bulk-result.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r),flush=True)
