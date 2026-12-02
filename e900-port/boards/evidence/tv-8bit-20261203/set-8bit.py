"""One fixed SDR-format trial; no PM/CEC/PHY/register writes or boot changes."""
from pathlib import Path
import json,time,sys
base=Path('/sys/class/amhdmitx/amhdmitx0');out=Path('/run/e900-tv-8bit')
assert Path('/proc/device-tree/coreelec-dt-id').read_bytes().rstrip(b'\0')==b'gxlx2_p291_1g_e900v21c'
assert (base/'hpd_state').read_text().strip()=='1'
config=(base/'config').read_text();edid=(base/'edid').read_text()
assert 'Rx Manufacturer Name: KOA' in edid and 'Rx Product Code: 0030' in edid
assert '1920x1080p60hz' in config and 'EOTF: SDR' in config
mode=sys.argv[1]
if mode=='apply':
 assert 'Colour depth: 12-bit' in config and 'Colourspace: YUV444' in config
 out.mkdir(exist_ok=False)
 (out/'before.json').write_text(json.dumps({'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'config':config,'attr':(base/'attr').read_text(),'edid':edid},indent=2))
 (base/'attr').write_text('444,8bit,now')
 time.sleep(1)
 after=(base/'config').read_text();(out/'after.txt').write_text(after)
 assert 'Colour depth: 8-bit' in after and 'Colourspace: YUV444' in after,'Not applied: stop; do not trigger display suspend'
elif mode=='rollback':
 before=json.loads((out/'before.json').read_text());assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==before['boot']
 (base/'attr').write_text('444,12bit,now');time.sleep(1)
 after=(base/'config').read_text();(out/'rollback.txt').write_text(after)
 assert 'Colour depth: 12-bit' in after
else:raise ValueError(mode)
print(after,flush=True)
