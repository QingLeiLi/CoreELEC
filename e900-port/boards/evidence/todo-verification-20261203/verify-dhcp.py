import socket,select,struct,time,json,subprocess,threading
from pathlib import Path
mac=bytes.fromhex(Path('/sys/class/net/eth0/address').read_text().strip().replace(':',''))
r={'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'mac':mac.hex(':'),'packets':[],'commands':[]}
s=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3));s.bind(('eth0',0));s.setblocking(False)
def action():
 for args in [['connmanctl','disconnect','ethernet_02c928d4bc8f_cable'],['connmanctl','connect','ethernet_02c928d4bc8f_cable']]:
  try:
   q=subprocess.run(args,text=True,capture_output=True,timeout=10);r['commands'].append({'args':args,'rc':q.returncode,'output':q.stdout+q.stderr})
  except subprocess.TimeoutExpired:r['commands'].append({'args':args,'timeout':True})
  time.sleep(1)
t=threading.Thread(target=action);t.start();end=time.monotonic()+25
while time.monotonic()<end:
 if not select.select([s],[],[],.2)[0]:continue
 d,a=s.recvfrom(4096)
 if len(d)<282 or d[12:14]!=b'\x08\x00' or d[23]!=17:continue
 n=14+(d[14]&15)*4
 src,dst=struct.unpack_from('!HH',d,n)
 if {src,dst}!={67,68}:continue
 b=d[n+8:]
 if len(b)<240 or b[28:34]!=mac or b[236:240]!=b'\x63\x82\x53\x63':continue
 opts={};pos=240
 while pos<len(b):
  code=b[pos];pos+=1
  if code==255:break
  if code==0:continue
  if pos>=len(b):break
  length=b[pos];pos+=1
  if pos+length>len(b):break
  v=b[pos:pos+length];pos+=length
  if code==53 and length==1:opts['message_type']=v[0]
  if code in (50,54) and length==4:opts[{50:'requested_ip',54:'server'}[code]]=socket.inet_ntoa(v)
  if code==51 and length==4:opts['lease_seconds']=int.from_bytes(v,'big')
  if code==61:opts['client_id_hex']=v.hex()
  if code==12:opts['hostname']=v.decode(errors='replace')
 r['packets'].append({'t':time.monotonic(),'direction':'out' if a[2]==4 else 'in','src_mac':d[6:12].hex(':'),'dst_mac':d[:6].hex(':'),'xid':b[4:8].hex(),'ciaddr':socket.inet_ntoa(b[12:16]),'yiaddr':socket.inet_ntoa(b[16:20]),'options':opts})
t.join();s.close()
for key,args in [('wired',['connmanctl','services','ethernet_02c928d4bc8f_cable']),('ip',['ip','-o','-4','addr','show','eth0']),('ping',['ping','-I','eth0','-c','3','-W','2','192.168.31.1'])]:
 q=subprocess.run(args,text=True,capture_output=True,timeout=10);r[key]={'rc':q.returncode,'output':q.stdout+q.stderr}
print(json.dumps(r,indent=2))
