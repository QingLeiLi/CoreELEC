import socket,select,struct,time,json,subprocess,threading
from pathlib import Path
out={'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'packets':[],'tests':[]}
sock=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3));sock.setblocking(False)
def tests():
 for source in ['eth0','wlan0','192.168.31.11','192.168.31.102']:
  q=subprocess.run(['ping','-I',source,'-c','2','-W','2','192.168.31.1'],capture_output=True,text=True,timeout=8)
  out['tests'].append({'bind':source,'rc':q.returncode,'output':q.stdout+q.stderr})
t=threading.Thread(target=tests);t.start();deadline=time.monotonic()+25
while (t.is_alive() or time.monotonic()<deadline-22) and time.monotonic()<deadline:
 if not select.select([sock],[],[],.2)[0]:continue
 d,a=sock.recvfrom(2048)
 if a[0] not in ('eth0','wlan0') or len(d)<42:continue
 m={'t':time.monotonic(),'if':a[0],'direction':'out' if a[2]==4 else 'in','src_mac':d[6:12].hex(':'),'dst_mac':d[:6].hex(':')}
 if d[12:14]==b'\x08\x06':
  m.update(proto='arp',op=struct.unpack_from('!H',d,20)[0],sender_ip=socket.inet_ntoa(d[28:32]),target_ip=socket.inet_ntoa(d[38:42]))
  if not any(x in ['192.168.31.11','192.168.31.102','192.168.31.1'] for x in [m['sender_ip'],m['target_ip']]):continue
 elif d[12:14]==b'\x08\x00' and d[23]==1:
  n=14+(d[14]&15)*4;m.update(proto='icmp',src=socket.inet_ntoa(d[26:30]),dst=socket.inet_ntoa(d[30:34]),icmp_type=d[n])
  if not (m['src']=='192.168.31.1' or m['dst']=='192.168.31.1'):continue
 else:continue
 if len(out['packets'])<120:out['packets'].append(m)
t.join();sock.close()
print(json.dumps(out,indent=2))
