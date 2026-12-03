import socket,json,time,sys
from pathlib import Path
def rpc(method,params=None):
 request={'jsonrpc':'2.0','id':71,'method':method}
 if params is not None:request['params']=params
 with socket.create_connection(('127.0.0.1',9090),3) as s:
  s.settimeout(4);s.sendall((json.dumps(request)+'\n').encode());buf='';decoder=json.JSONDecoder()
  while True:
   buf+=s.recv(65536).decode()
   while buf.strip():
    buf=buf.lstrip()
    try:r,end=decoder.raw_decode(buf)
    except json.JSONDecodeError:break
    buf=buf[end:]
    if r.get('id')==71:
     if 'error' in r:raise RuntimeError(r['error'])
     return r['result']
if __name__=='__main__':
 out=Path('/storage/.cache/e900-onsite-network');out.mkdir(exist_ok=True)
 if sys.argv[1]=='h264-first':
  assert not rpc('Player.GetActivePlayers'),'Do not interrupt an active player'
  state=rpc('Application.GetProperties',{'properties':['volume','muted']});(out/'playback-audio-before.json').write_text(json.dumps(state)+'\n')
  rpc('Application.SetMute',{'mute':True});rpc('Files.GetDirectory',{'directory':'/storage/videos/','media':'video'})
  reply=rpc('Player.Open',{'item':{'file':'/storage/videos/Test-H264-720p-60s.mp4'}})
  time.sleep(1)
  result=dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),open_reply=reply,players=rpc('Player.GetActivePlayers'),muted=True,at=time.monotonic())
  (out/'h264-first.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
