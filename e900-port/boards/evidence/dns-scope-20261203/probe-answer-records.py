import socket,struct,time,json,secrets,concurrent.futures,subprocess
NAMES=['www.baidu.com','www.aliyun.com','github.com','example.com','0.pool.ntp.org']
def query(name,server,interface=None,tcp=False):
 tx=secrets.randbits(16);q=struct.pack('!6H',tx,0x100,1,0,0,0)+b''.join(bytes([len(x)])+x.encode('ascii') for x in name.split('.'))+b'\0'+struct.pack('!HH',1,1)
 r=dict(name=name,server=server,interface=interface,protocol='tcp' if tcp else 'udp');start=time.monotonic()
 try:
  with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
   s.settimeout(2)
   if interface:s.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,interface.encode()+b'\0')
   if tcp:
    s.connect((server,53));s.sendall(struct.pack('!H',len(q))+q)
    def read(n):
     buf=b''
     while len(buf)<n:
      b=s.recv(n-len(buf))
      if not b:raise OSError('DNS TCP closed early')
      buf+=b
     return buf
    d=read(struct.unpack('!H',read(2))[0])
   else:s.sendto(q,(server,53));d,peer=s.recvfrom(4096)
   h=struct.unpack_from('!6H',d);r.update(reply_id_matches=h[0]==tx,response=bool(h[1]&0x8000),rcode=h[1]&15,answers=h[3],bytes=len(d))
   def skip_name(pos):
    for _ in range(128):
     if pos>=len(d):raise ValueError('truncated name')
     n=d[pos];pos+=1
     if n==0:return pos
     if n&0xc0==0xc0:return pos+1
     if n>63:raise ValueError('bad label')
     pos+=n
    raise ValueError('oversize name')
   pos=12
   for _ in range(h[2]):pos=skip_name(pos)+4
   records=[]
   for _ in range(h[3]):
    pos=skip_name(pos);kind,cls,ttl,size=struct.unpack_from('!HHIH',d,pos);pos+=10
    if kind==1 and cls==1 and size==4:records.append(socket.inet_ntoa(d[pos:pos+4]))
    pos+=size
   r['a_records']=records

 except OSError as e:r['error']=str(e)
 r['seconds']=round(time.monotonic()-start,3);return r
if __name__=='__main__':
 tasks=[(n,s,'eth0',tcp) for n in ['www.baidu.com','github.com','api.themoviedb.org','example.com'] for s in ['192.168.31.1','223.5.5.5'] for tcp in [False,True]]
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:r=list(pool.map(lambda x:query(*x),tasks))
 print(json.dumps(r,indent=2))
