from pathlib import Path
import configparser,json,subprocess,time,os
profiles=list(Path('/var/media/STORAGE/.cache/connman').glob('wifi_*/settings'));assert len(profiles)==1
p=configparser.ConfigParser(interpolation=None);p.read(profiles[0]);sections=[s for s in p.sections() if s.startswith('wifi_')];assert len(sections)==1
ident=sections[0];s=p[ident];assert ident.endswith('_managed_psk') and s.get('Passphrase') and s.get('SSID')
assert bytes.fromhex(s['SSID']) and 8<=len(s['Passphrase'])<=64
settings=configparser.ConfigParser(interpolation=None);settings.optionxform=str
settings['global']={'Name':'E900 local WiFi recovery'}
settings['service_e900_local']={'Type':'wifi','SSID':s['SSID'],'Security':'psk','Passphrase':s['Passphrase'],'IPv4':'dhcp','AutoConnect':'true'}
target=Path('/storage/.cache/connman/e900-local-recovery.config');assert not target.exists()
with target.open('x') as f:settings.write(f);f.flush();os.fsync(f.fileno())
os.chmod(target,0o600)
report=dict(provisioned_saved_network=True,credentials_exported=False,source='same box USB profile',internal_only=True)
print(json.dumps(report),flush=True);time.sleep(3)
r=subprocess.run(['connmanctl','services'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5);assert ident in r.stdout
try:
 c=subprocess.run(['connmanctl','connect',ident],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=18)
 report.update(connect_returncode=c.returncode,already_connected='Already connected' in c.stderr,connected='Connected' in c.stdout)
except subprocess.TimeoutExpired:report['connect_timeout']=True
Path('/storage/e900-radio-connect-result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
