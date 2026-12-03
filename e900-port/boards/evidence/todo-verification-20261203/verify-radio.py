import subprocess,time,json
from pathlib import Path
r={'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'commands':[]}
def command(args,timeout=8):
 start=time.monotonic()
 try:
  p=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
  v={'command':args,'rc':p.returncode,'output':p.stdout+p.stderr,'seconds':time.monotonic()-start}
 except subprocess.TimeoutExpired:v={'command':args,'timeout':True,'seconds':time.monotonic()-start}
 r['commands'].append(v);return v
command(['ping','-I','wlan0','-c','2','-W','2','192.168.31.1'])
scan=command(['connmanctl','scan','wifi'],15)
if scan.get('timeout'):
 r['stopped']='Wi-Fi scan client timed out; no reset or further scan'
else:
 command(['ping','-I','wlan0','-c','2','-W','2','192.168.31.1'])
 start=Path('/sys/module/sprdbt_tty/parameters/e900_bt_transport_stats').read_text()
 # Discovery only. Client exit releases its discovery session, no pair/remove/connect.
 p=command(['bluetoothctl','--timeout','5','scan','on'],8)
 # Do not persist bystander device names/addresses.
 p['output']='\n'.join(line for line in p.get('output','').splitlines() if any(x in line for x in ['Discovery started','Discovery stopped','Failed','Error','Discovering:']))
 command(['bluetoothctl','show'])
 r['transport_before']=start;r['transport_after']=Path('/sys/module/sprdbt_tty/parameters/e900_bt_transport_stats').read_text()
 command(['ping','-I','eth0','-c','2','-W','2','192.168.31.1'])
r['fault']=Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text()
print(json.dumps(r,indent=2))
