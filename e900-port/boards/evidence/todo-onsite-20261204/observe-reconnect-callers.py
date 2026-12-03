#!/usr/bin/env python3
"""Five-minute passive btmon + isolated connection-function trace; run on box.
Raw captures may contain keys; retained only in a private device directory.
Does not initiate connections, alter pairings or change global tracing.
"""
import json,os,signal,subprocess,time
from pathlib import Path
os.umask(0o077)
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
out=Path('/storage/.cache/e900-bt-evidence')/(boot+'-'+str(int(time.time())))
out.mkdir(parents=True)
instance=Path('/sys/kernel/debug/tracing/instances/e900_bt_pair')
mon=None;stop=False;created=False;published=False
def transport_snapshot():
 # Counter fields are individually atomic, not a transactional snapshot.
 # Missing on older modules; that is unavailable evidence, never zero loss.
 path=Path('/sys/module/sprdbt_tty/parameters/e900_bt_transport_stats')
 row={'at':time.monotonic()}
 try:row['raw']=path.read_text().strip()
 except OSError as exc:row['unavailable']=str(exc)
 return row
summary={'boot':boot,'start_uptime':Path('/proc/uptime').read_text(),'pairing_changed':False,'observer_initiates_connections':False,'transport_before':transport_snapshot()}
def end(signum,frame):
 global stop
 stop=True
signal.signal(signal.SIGTERM,end);signal.signal(signal.SIGINT,end)
try:
 if instance.exists():raise RuntimeError('Existing trace instance; refusing to overwrite')
 instance.mkdir();created=True
 (instance/'tracing_on').write_text('0')
 (instance/'set_ftrace_filter').write_text('hci_connect_le\nhci_connect_le_scan\nle_conn_timeout\nhci_abort_conn\n__hci_abort_conn\nhci_conn_timeout\nhci_disconnect\nhci_le_start_enc\nl2cap_chan_timeout\nsmp_timeout\n')
 (instance/'current_tracer').write_text('function')
 (instance/'tracing_on').write_text('1')
 mon=subprocess.Popen(['btmon','-w',str(out/'capture.btsnoop')],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 time.sleep(.2)
 if mon.poll() is not None:raise RuntimeError('btmon failed to start')
 Path('/run/e900-bt-observer-ready').write_text(str(out));published=True
 deadline=time.monotonic()+300
 while not stop and time.monotonic()<deadline:time.sleep(.2)
 summary['stop']='requested' if stop else 'timeout'
except Exception as e:summary['error']=str(e)
finally:
 if mon is not None:
  mon.terminate()
  try:mon.wait(timeout=3)
  except subprocess.TimeoutExpired:mon.kill();mon.wait()
 if created:
  (instance/'tracing_on').write_text('0')
  (out/'functions.txt').write_text((instance/'trace').read_text())
  (instance/'current_tracer').write_text('nop')
  instance.rmdir()
 summary['end_uptime']=Path('/proc/uptime').read_text()
 summary['transport_after']=transport_snapshot()
 (out/'observer.json').write_text(json.dumps(summary,indent=2))
 if published:Path('/run/e900-bt-observer-ready').unlink(missing_ok=True)
