from pathlib import Path
import struct,hashlib,zlib,json,importlib.util
w=Path(__file__).resolve().parent
p=Path('../emmc-mpt685-ro-20261202/e900-dtb685-mpt-ro');data=bytearray(p.read_bytes());assert hashlib.sha256(data).hexdigest()=='1f8a13eb9f471cb4fa4be0aa8d8a49c4d00b02899e0b2da3042914597d0bcd57'
magic,total,off,strings=struct.unpack_from('>4I',data);assert magic==0xd00dfeed
pos=off;stack=[];found=[]
while True:
 token=struct.unpack_from('>I',data,pos)[0];pos+=4
 if token==1:
  end=data.index(0,pos);stack.append(bytes(data[pos:end]).decode());pos=(end+4)&~3
 elif token==2:stack.pop()
 elif token==3:
  length,nameoff=struct.unpack_from('>2I',data,pos);pos+=8;end=data.index(0,strings+nameoff);name=bytes(data[strings+nameoff:end]).decode();path='/'.join(stack)
  if path=='/cpus/idle-states/system-sleep-0' and name=='arm,psci-suspend-param':
   assert length==4 and data[pos:pos+4]==bytes.fromhex('00020000');found.append(pos);data[pos:pos+4]=bytes.fromhex('00010000')
  pos=(pos+length+3)&~3
 elif token==4:pass
 elif token==9:break
 else:raise ValueError(token)
assert len(found)==1
spec=importlib.util.spec_from_file_location('board','e900-port/scripts/validate-board.py');b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
x=b.read_fdt(p.read_bytes());y=b.read_fdt(bytes(data));changes=[(n,k) for n in x for k in x[n] if x[n][k]!=y[n][k]];assert changes==[('/cpus/idle-states/system-sleep-0','arm,psci-suspend-param')]
out=w/'internal-state10000.dtb';out.write_bytes(data)
e=Path('../emmc-env-phase2-20261202/candidate-private.bin').read_bytes();assert hashlib.sha256(e).hexdigest()=='30a2d46548d0222197f8e5e318dd509fe6ec85532e4ed2827609ca5871a3be6f'
fields=e[4:].split(b'\0\0',1)[0].split(b'\0');values=dict(f.split(b'=',1) for f in fields);key=b'start_emmc_autoscript';old=values[key];assert old.count(b'loglevel=7 ')==1 and b'gx_pm.e900_pm_timeout' not in old
values[key]=old.replace(b'loglevel=7 ',b'gx_pm.e900_pm_timeout=30 loglevel=7 ')
body=b'\0'.join(key+b'='+values[key] if f.startswith(key+b'=') else f for f in fields)+b'\0\0';assert len(body)<65532;body+=bytes(65532-len(body));new=struct.pack('<I',zlib.crc32(body))+body
(w/'env-diagnostic-private.bin').write_bytes(new)
r=dict(old_dtb_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),new_dtb_sha256=hashlib.sha256(data).hexdigest(),dtb_bytes=len(data),changed_dtb_properties=changes,raw_boot_dtb_offset=32976896,env_old_record_sha256=hashlib.sha256(e).hexdigest(),env_new_record_sha256=hashlib.sha256(new).hexdigest(),env_changed_keys=['start_emmc_autoscript'],diagnostic_timeout=30)
(w/'payloads.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
