#!/usr/bin/env python3
"""Bounded E900 BLE latency isolation, explicit --execute only.
Uses standard MGMT/HCI APIs; no key edits, controller reset, arbitrary MMIO or reboot.
MGMT Load Connection Parameters clears disabled transient entries; reload all stored
LE parameters unchanged except this target's latency. Restore cached values finally.
Live link latency may remain zero after a successful trial; record it, do not claim
persistent repair. Raw captures stay private on the box.
"""
import argparse,configparser,ctypes,json,os,re,select,signal,socket,struct,subprocess,time
from pathlib import Path
TARGET='0C:F3:DE:B4:9C:1F';CONTROLLER='48:7E:48:12:8E:EC'
def addr_bytes(address):
    if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}',address):raise ValueError('Bad address')
    return bytes.fromhex(address.replace(':',''))[::-1]
def valid_params(values):
    lo,hi,lat,to=values
    return 6<=lo<=hi<=3200 and 0<=lat<=499 and 10<=to<=3200 and to*4>(lat+1)*hi

def mgmt_packet(rows,zero=False,interval_units=None):
    if interval_units is not None and (not zero or interval_units not in (8,54)):raise ValueError("Unapproved interval policy")
    entries=[]
    for address,kind,values in rows:
        values=list(values)
        if zero and address==TARGET:
            values[2]=0
            if interval_units is not None:values[0]=values[1]=interval_units
        if kind not in (1,2) or not valid_params(values):raise ValueError('Invalid BLE parameters')
        entries.append(addr_bytes(address)+struct.pack('<B4H',kind,*values))
    if not 1<=len(entries)<=64:raise ValueError('Invalid row count')
    payload=struct.pack('<H',len(entries))+b''.join(entries)
    return struct.pack('<HHH',0x35,0,len(payload))+payload

def update_packet(handle,interval,timeout):
    if not 0<=handle<=0x0eff or not valid_params((interval,interval,0,timeout)):raise ValueError('Bad live link')
    return b'\x01'+struct.pack('<HB7H',0x2013,14,handle,interval,interval,0,timeout,0,0)

def event(packet):
    if len(packet)<3 or packet[0]!=4 or len(packet)!=packet[2]+3:return None
    p=packet[3:]
    if packet[1]==0x3e and p:
        if p[0]==1 and len(p)==19:
            return dict(kind='connection',status=p[1],handle=int.from_bytes(p[2:4],'little'),
                        address=':'.join(f'{x:02X}' for x in p[6:12][::-1]),
                        interval=int.from_bytes(p[12:14],'little'),latency=int.from_bytes(p[14:16],'little'),timeout=int.from_bytes(p[16:18],'little'))
        if p[0]==3 and len(p)==10:
            status,handle,interval,lat,to=struct.unpack('<B4H',p[1:])
            return dict(kind='update',status=status,handle=handle,interval=interval,latency=lat,timeout=to)
    if packet[1]==5 and len(p)==4:
        return dict(kind='disconnect',status=p[0],handle=int.from_bytes(p[1:3],'little'),reason=p[3])
    return None

def channel(index,number):
    # This CE Python omits AF_BLUETOOTH address parsing; Linux ABI is still present.
    s=socket.socket(31,socket.SOCK_RAW,1)
    libc=ctypes.CDLL(None,use_errno=True);libc.bind.argtypes=[ctypes.c_int,ctypes.c_void_p,ctypes.c_uint];libc.bind.restype=ctypes.c_int
    address=ctypes.create_string_buffer(struct.pack('=HHH',31,index,number))
    if libc.bind(s.fileno(),address,6):
        err=ctypes.get_errno();s.close();raise OSError(err,os.strerror(err))
    return s

def load(mgmt,packet):
    mgmt.settimeout(3)
    if mgmt.send(packet)!=len(packet):raise OSError('Short MGMT send')
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        data=mgmt.recv(65535)
        if len(data)<9:continue
        kind,index,size=struct.unpack_from('<HHH',data)
        if kind in (1,2) and index==0 and struct.unpack_from('<H',data,6)[0]==0x35:
            if data[8]:raise OSError('MGMT load status '+str(data[8]))
            return
    raise TimeoutError('MGMT load result missing')

def inputs():
    base=Path('/storage/.cache/bluetooth')/CONTROLLER;rows=[]
    for path in sorted(base.glob('*/info')):
        c=configparser.ConfigParser();c.read(path)
        if 'LE' not in c.get('General','SupportedTechnologies',fallback='') or 'ConnectionParameters' not in c:continue
        values=tuple(c.getint('ConnectionParameters',k) for k in ['MinInterval','MaxInterval','Latency','Timeout'])
        kind=2 if c.get('General','AddressType',fallback='public')=='static' else 1
        rows.append((path.parent.name,kind,values))
    target=[row for row in rows if row[0]==TARGET]
    if len(target)!=1 or target[0][2]!=(8,8,99,500):raise RuntimeError('Baseline parameters changed; review first')
    return rows

def transport_snapshot():
    row={'at':time.monotonic()}
    try:row['raw']=Path('/sys/module/sprdbt_tty/parameters/e900_bt_transport_stats').read_text().strip()
    except OSError as exc:row['unavailable']=str(exc)
    return row

def run(interval_units=8):
    os.umask(0o077)
    assert Path('/proc/device-tree/coreelec-dt-id').read_bytes().rstrip(b'\0')==b'gxlx2_p291_1g_e900v21c'
    assert CONTROLLER in subprocess.check_output(['bluetoothctl','show'],text=True)
    info=subprocess.check_output(['bluetoothctl','info',TARGET],text=True)
    assert 'Paired: yes' in info and 'Connected: no' in info
    def interrupted(signum,frame):raise InterruptedError('Trial interrupted by signal '+str(signum))
    for number in [signal.SIGTERM,signal.SIGINT,signal.SIGHUP]:signal.signal(number,interrupted)
    rows=inputs();original=mgmt_packet(rows);trial=mgmt_packet(rows,True,interval_units)
    out=Path('/storage/.cache/e900-bt-evidence')/(('latency-zero-' if interval_units==8 else 'interval54-latency0-')+str(int(time.time())));out.mkdir(parents=True)
    result={'boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'variable':'target latency99->0' if interval_units==8 else 'interval8->54 under latency0', 'interval_units':interval_units,'events':[],'started':time.monotonic()}
    result['transport_before']=transport_snapshot()
    hci=channel(0,0);hci.setsockopt(0,2,struct.pack('=IIIH2x',1<<4,(1<<5)|(1<<14)|(1<<15),1<<30,0));hci.setblocking(False)
    mgmt=channel(65535,3);processes=[];applied=False;handle=None;sent=False;connected_at=None
    def save():
        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    def note(row):
        row['at']=time.monotonic();result['events'].append(row);save()
    try:
        mon=subprocess.Popen(['btmon','-w',str(out/'capture.btsnoop')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);processes.append(mon);time.sleep(.2)
        if mon.poll() is not None:raise RuntimeError('Monitor failed')
        applied=True;load(mgmt,trial);note({'kind':'cached_latency_zero'})
        processes.append(subprocess.Popen(['bluetoothctl','--timeout','300','scan','le'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        processes.append(subprocess.Popen(['bluetoothctl','--timeout','295','connect',TARGET],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        deadline=time.monotonic()+300
        while time.monotonic()<deadline:
            readable,_,_=select.select([hci],[],[],.25)
            if readable:
                e=event(hci.recv(65535))
                if e and e['kind']=='connection' and e['address']==TARGET:
                    note(e)
                    if e['status']==0:handle=e['handle'];connected_at=time.monotonic()
                elif e and handle is not None and e['handle']==handle:
                    note(e)
                    if e['kind']=='disconnect':result['ended']='link_disconnected';break
                    if e['kind']=='update' and e['status']==0 and (e['latency']!=0 or e['interval']!=interval_units) and not sent:
                        command=update_packet(handle,interval_units,e['timeout']);sent=True
                        if hci.send(command)!=len(command):raise OSError('Short HCI send')
                        note({'kind':'request_live_latency_zero','handle':handle,'interval_units':interval_units})
            if connected_at is not None and time.monotonic()-connected_at>=20:
                result['ended']='connection_event_without_disconnect_20s';break
        result.setdefault('ended','window_expired')
    except Exception as exc:result['error']=str(exc)
    finally:
        for p in processes[1:]:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        if applied:
            # The original control socket can have a full receive queue after
            # a scan. MGMT applies the change before queuing its completion;
            # reply delivery can then fail, so a send errno is not proof the
            # change was rejected. Use a fresh private socket, never resend.
            restore_mgmt = None
            try:
                restore_mgmt=channel(65535,3)
                load(restore_mgmt,original)
                result['cached_parameters_restored']=True
            except Exception as exc:result['restore_error']=str(exc)
            finally:
                if restore_mgmt is not None:restore_mgmt.close()
        for p in processes[:1]:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        hci.close();mgmt.close()
        result['transport_after']=transport_snapshot()
        result['ended_at']=time.monotonic();save()
    result['connection_state']=subprocess.check_output(['bluetoothctl','info',TARGET],text=True)
    result['input_devices']=Path('/proc/bus/input/devices').read_text();save()
    print(json.dumps({k:v for k,v in result.items() if k not in ['connection_state','input_devices']},indent=2))
    print('private_result',out)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true');parser.add_argument('--interval-units',type=int,choices=[8,54],default=8);args=parser.parse_args()
    if args.execute:run(args.interval_units)
    else:print('Prepared only. --execute changes target latency temporarily; no changes made.')
