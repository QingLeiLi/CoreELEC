import socket,struct,select,time,threading,json
r={'tests':[],'packets':[]};raw=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3));raw.setblocking(False)
def work():
 for server in ['192.168.31.1','223.5.5.5']:
  s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.settimeout(3)
  try:
   s.sendto(struct.pack('!6H',0xe900,0x100,1,0,0,0)+b'\x07example\x03com\0'+struct.pack('!HH',1,1),(server,53));a,p=s.recvfrom(4096)
   r['tests'].append({'server':server,'local':s.getsockname(),'header':list(struct.unpack_from('!6H',a))})
  except OSError as e:r['tests'].append({'server':server,'local':s.getsockname(),'error':str(e)})
  finally:s.close()
t=threading.Thread(target=work);t.start();end=time.monotonic()+8
while time.monotonic()<end and t.is_alive():
 if not select.select([raw],[],[],.2)[0]:continue
 d,a=raw.recvfrom(4096)
 if a[0] not in ('eth0','wlan0') or len(d)<42 or d[12:14]!=b'\x08\x00' or d[23]!=17:continue
 n=14+(d[14]&15)*4
 sport,dport=struct.unpack_from('!HH',d,n)
 if 53 not in (sport,dport):continue
 if len(d)<n+20 or d[n+8:n+10]!=b'\xe9\x00':continue
 r['packets'].append({'if':a[0],'out':a[2]==4,'src':socket.inet_ntoa(d[26:30]),'dst':socket.inet_ntoa(d[30:34]),'src_mac':d[6:12].hex(':'),'dst_mac':d[:6].hex(':'),'ports':[sport,dport],'header':list(struct.unpack_from('!6H',d,n+8))})
t.join();raw.close();print(json.dumps(r,indent=2))
