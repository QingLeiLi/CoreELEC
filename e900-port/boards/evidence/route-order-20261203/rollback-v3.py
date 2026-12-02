from pathlib import Path
Path('/proc/sys/net/ipv4/conf/wlan0/ignore_routes_with_linkdown').write_text('0')
import subprocess
subprocess.run(['ip','addr','del','192.168.31.102/24','dev','wlan0'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
r=subprocess.check_output(['ip','-4','route'],text=True)
if '192.168.31.0/24 dev eth0' not in r:
 subprocess.run(['ip','route','add','192.168.31.0/24','dev','eth0','src','192.168.31.11'])
