from pathlib import Path
import struct,json,sys
p=Path(sys.argv[1]);d=p.read_bytes();pos=16;t0=None;att=[];ev=[];parts={};mtu=[];dropped=0;rx_lengths=[];acl_rx_lengths=[]
assert struct.unpack('>8sII',d[:16])==(b'btsnoop\0',1,2001)
while pos+24<=len(d):
 _,n,f,lost,ts=struct.unpack_from('>IIIIQ',d,pos);pos+=24;b=d[pos:pos+n];pos+=n;op=f&65535;dropped=max(dropped,lost)
 if t0 is None:t0=ts
 t=(ts-t0)/1e6
 if op==3 and len(b)>=3:
  row=None
  if b[0] in (8,0x30):row=dict(kind='encryption',status=b[2])
  if b[0]==5:row=dict(kind='disconnect',reason=b[5])
  if b[0]==0x3e and b[2]==3:row=dict(kind='update',interval=int.from_bytes(b[6:8],'little'),latency=int.from_bytes(b[8:10],'little'))
  if row:row['t']=t;ev.append(row)
 if op in (4,5) and len(b)>=4:
  flags,length=struct.unpack_from('<HH',b);handle=flags&4095;pb=(flags>>12)&3;key=(op,handle)
  if op==5:acl_rx_lengths.append(length)
  if pb in (0,2):parts[key]=bytearray(b[4:])
  elif pb==1 and key in parts:parts[key].extend(b[4:])
  else:continue
  buf=parts[key]
  if len(buf)<4:continue
  ln,cid=struct.unpack_from('<HH',buf)
  if len(buf)<4+ln:continue
  a=buf[4:4+ln];del parts[key]
  if cid==4 and a:
   row=dict(t=t,direction='TX' if op==4 else 'RX',opcode=hex(a[0]),length=ln)
   if a[0] in (0x0a,0x0c,0x12,0x52,0x1b,0x1d) and len(a)>=3:row['attribute_handle']=int.from_bytes(a[1:3],'little')
   if a[0]==0x0c and len(a)>=5:row['offset']=int.from_bytes(a[3:5],'little')
   if a[0]==1 and len(a)>=5:row.update(request_opcode=hex(a[1]),attribute_handle=int.from_bytes(a[2:4],'little'),error=a[4])
   if a[0] in (2,3) and len(a)==3:mtu.append(dict(direction=row['direction'],opcode=row['opcode'],mtu=int.from_bytes(a[1:3],'little')))
   if op==5:rx_lengths.append(ln)
   att.append(row)
print(json.dumps(dict(events=ev,mtu=mtu,att_count=len(att),last_att=att[-22:],maximum_rx_att=max(rx_lengths,default=0),maximum_rx_acl=max(acl_rx_lengths,default=0),partial_l2cap_count=len(parts),drops=dropped)))
