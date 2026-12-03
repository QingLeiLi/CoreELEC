import socket,struct,time,select,json,pathlib
P=pathlib.Path
interfaces={'eth0':'192.168.31.11','wlan0':'192.168.31.102'}
macs={x:bytes.fromhex(P('/sys/class/net/'+x+'/address').read_text().strip().replace(':','')) for x in interfaces}
knobs={x:P('/proc/sys/net/ipv4/conf/'+x+'/arp_ignore') for x in interfaces};old={x:p.read_text().strip() for x,p in knobs.items()}
r={'boot':P('/proc/sys/kernel/random/boot_id').read_text().strip(),'original':old,'stages':[]}
def stage(name):
 row={'name':name,'knobs':{x:p.read_text().strip() for x,p in knobs.items()},'probes':[]};r['stages'].append(row)
 # Broadcast from one NIC arrives at the other over the LAN. A healthy strong
 # ARP response policy must not advertise an address owned only by that other NIC.
 for origin,target in [('eth0','192.168.31.11'),('wlan0','192.168.31.102')]:
  s=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(0x0806));s.bind((origin,0));s.setblocking(False)
  mac=macs[origin];packet=b'\xff'*6+mac+b'\x08\x06'+struct.pack('!HHBBH',1,0x0800,6,4,1)+mac+b'\0'*4+b'\0'*6+socket.inet_aton(target)
  responses=[]
  for trial in range(2):
   s.send(packet);end=time.monotonic()+1
   while time.monotonic()<end:
    if not select.select([s],[],[],.1)[0]:continue
    b,a=s.recvfrom(2048)
    if len(b)>=42 and b[12:14]==b'\x08\x06' and b[20:22]==b'\0\x02' and b[28:32]==socket.inet_aton(target):
     responses.append(b[22:28].hex(':'))
  s.close();row['probes'].append({'origin':origin,'target':target,'responses':responses})
try:
 stage('A_default')
 for p in knobs.values():p.write_text('1')
 stage('B_ignore_nonlocal_interface')
 for x,p in knobs.items():p.write_text(old[x])
 stage('A_restored')
finally:
 for x,p in knobs.items():p.write_text(old[x])
 r['restored']={x:p.read_text().strip() for x,p in knobs.items()}
print(json.dumps(r,indent=2))
