from pathlib import Path
import subprocess,json,socket,re,gzip
root=Path('/storage/e900-validation-47279070941')
def run(*args):
 p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,universal_newlines=True)
 return dict(rc=p.returncode,text=p.stdout.strip())
def rpc(method,params):
 with socket.create_connection(('127.0.0.1',9090),3) as s:
  s.settimeout(3);s.sendall((json.dumps(dict(jsonrpc='2.0',id=1,method=method,params=params))+'\n').encode());b=b''
  while True:
   b+=s.recv(16384)
   try:return json.loads(b)
   except ValueError:
    if len(b)>65536:raise
r=dict(run='47279070941',commit='6d778b770a6be658b9300ca2c48d1243ded5b096',boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),release=Path('/etc/os-release').read_text(),cmdline=Path('/proc/cmdline').read_text().strip())
r['services']={n:run('systemctl','is-active',n) for n in ['kodi','connman','bluetooth','e900-wol']}
r['failed']=run('systemctl','--failed','--no-pager','--plain')
r['space']=run('df','-h','/flash','/storage')
r['network']=run('ip','-4','addr','show');r['route']=run('ip','route')
r['new_params']={str(p):p.read_text().strip() for n in ['e900_poweroff_wol','gxlx2_suspend_phy_preoff','gxlx2_suspend_phy_first'] for p in Path('/sys/module').glob('*/parameters/'+n)}
p=Path('/run/e900-bt-att-policy.env');r['bt_att_policy']=p.read_text() if p.exists() else 'MISSING'
r['bt_service_policy']=run('systemctl','show','bluetooth','-p','EnvironmentFiles','-p','ExecStartPre')
r['mmc_ios']={str(p):p.read_text() for p in Path('/sys/kernel/debug').glob('mmc*/ios')}
r['ir_rules_present']={str(p):p.exists() for p in [Path('/usr/lib/udev/rules.d/99-e900-unicom-ble-remote.rules'),Path('/storage/.config/udev.rules.d/99-e900-unicom-ble-remote.rules')]}
for name in ['hpd_state','ready']:
 p=Path('/sys/class/amhdmitx/amhdmitx0')/name
 if p.exists():r['hdmi_'+name]=p.read_text().strip()
for m,p in [('JSONRPC.Ping',{}),('XBMC.GetInfoLabels',{'labels':['System.CurrentWindow','System.CurrentControl']}),('Player.GetActivePlayers',{})]:
 try:r[m]=rpc(m,p)
 except Exception as e:r[m]=dict(error=str(e))
d=run('dmesg')['text'];gzip.open(root/'postboot.dmesg.gz','wb').write(d.encode());r['storage_errors']=[l for l in d.splitlines() if re.search(r'mmc.*(error|CRC|failed)|EXT4-fs error|I/O error',l,re.I)]
assert r['boot']!='67542f36-b413-4e52-8dfd-0bce86dd78f5'
assert '20261204061256' in r['release']
(root/'postboot.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r,ensure_ascii=False,indent=2))
