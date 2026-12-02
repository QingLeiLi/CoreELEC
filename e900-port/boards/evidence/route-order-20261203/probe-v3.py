from pathlib import Path
import subprocess,time,json,socket,select,struct
out=Path('/run/e900-route-order-v3');out.mkdir(exist_ok=True)
assert not (out/'results.json').exists()
def cmd(*args,check=True):return subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=3,check=check).stdout
assert '192.168.31.102' not in cmd('ip','-4','addr','show','wlan0')
assert 'dev eth0' in cmd('ip','-4','route','get','192.168.31.36')
assert Path('/sys/class/net/wlan0/carrier').read_text().strip()=='0'
raw=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3));raw.bind(('eth0',0));raw.setblocking(False)
log=[]
def stage(name,seconds):
 snap=dict(stage=name,wlan_ignore=Path('/proc/sys/net/ipv4/conf/wlan0/ignore_routes_with_linkdown').read_text().strip(),eth_mac=Path('/sys/class/net/eth0/address').read_text().strip(),wlan_mac=Path('/sys/class/net/wlan0/address').read_text().strip(),epoch=time.time(),uptime=Path('/proc/uptime').read_text().strip(),routes=cmd('ip','-4','route'),lookup=cmd('ip','-4','route','get','192.168.31.36','from','192.168.31.11'),addresses=cmd('ip','-4','addr'),packets=[])
 log.append(snap);(out/'results.json').write_text(json.dumps(log,indent=2));print(name,snap['lookup'].strip(),flush=True);end=time.monotonic()+seconds
 while time.monotonic()<end:
  if not select.select([raw],[],[],.2)[0]:continue
  d,addr=raw.recvfrom(2048)
  if len(d)<42 or d[12:14]!=b'\x08\x00' or d[23] not in (1,6):continue
  src,dst=socket.inet_ntoa(d[26:30]),socket.inet_ntoa(d[30:34])
  if {src,dst}!={'192.168.31.36','192.168.31.11'}:continue
  n=14+(d[14]&15)*4;v=dict(epoch=time.time(),direction='out' if addr[2]==4 else 'in',proto=d[23],src=src,dst=dst,source_mac=d[6:12].hex(':'),dest_mac=d[:6].hex(':'))
  if d[23]==1:v['icmp_type']=d[n]
  elif len(d)>n+13:v.update(ports=list(struct.unpack_from('!HH',d,n)),flags=d[n+13])
  if len(snap['packets'])<150:snap['packets'].append(v)
 (out/'results.json').write_text(json.dumps(log,indent=2))
knob=Path('/proc/sys/net/ipv4/conf/wlan0/ignore_routes_with_linkdown')
assert knob.read_text().strip()=='0'
removed=False
try:
 stage('baseline_eth_only',3)
 cmd('ip','addr','add','192.168.31.102/24','dev','wlan0');stage('stale_wlan_eth_route_first',2)
 cmd('ip','route','del','192.168.31.0/24','dev','eth0');removed=True
 cmd('ip','route','append','192.168.31.0/24','dev','eth0','src','192.168.31.11');removed=False
 stage('stale_wlan_route_first',5)
 knob.write_text('1');Path('/proc/sys/net/ipv4/route/flush').write_text('1');stage('ignore_linkdown_enabled',5)
 knob.write_text('0');Path('/proc/sys/net/ipv4/route/flush').write_text('1');stage('ignore_linkdown_disabled_again',4)
finally:
 knob.write_text('0')
 cmd('ip','addr','del','192.168.31.102/24','dev','wlan0',check=False)
 if removed:cmd('ip','route','append','192.168.31.0/24','dev','eth0','src','192.168.31.11',check=False)
 stage('restored_eth_only',3);raw.close()
