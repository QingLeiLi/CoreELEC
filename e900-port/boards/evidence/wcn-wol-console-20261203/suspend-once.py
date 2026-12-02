from pathlib import Path
import subprocess,json,time,os,gzip,importlib.util
w=Path('/storage/e900-wcn-wol-console-20261202');T=Path('/sys/kernel/debug/tracing')
settings=json.loads((w/'settings.json').read_text())
assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==settings['boot']
assert not (w/'request.json').exists()
assert Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()=='N'
assert Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()=='0'
spec=importlib.util.spec_from_file_location('pm_once','/storage/e900-wol-state10000/pm-state-once.py');pm=importlib.util.module_from_spec(spec);spec.loader.exec_module(pm)
Path('/sys/devices/platform/aml_pm/time_out').write_text('45')
(w/'before.dmesg.gz').write_bytes(gzip.compress(subprocess.check_output(['dmesg'])))
os.sync()
r=dict(boot=settings['boot'],mode='mem',request_epoch=time.time(),request_uptime=Path('/proc/uptime').read_text().strip(),firmware_timeout=45)
(w/'request.json').write_text(json.dumps(r,indent=2)+'\n')
(T/'trace_marker').write_text('E900_WCN_PM_REQUEST')
with Path('/dev/kmsg').open('w') as f:f.write('<3>E900_WCN_PM_REQUEST trial=console20261202 boot='+settings['boot']+'\n')
try:
 pm.request_once('mem');r['sysfs_write_returned']=True
except BaseException as e:r['error']=type(e).__name__+': '+str(e)
finally:
 r['returned_epoch']=time.time();r['returned_uptime']=Path('/proc/uptime').read_text().strip();r['tracing_on_at_return']=(T/'tracing_on').read_text().strip()
 (w/'after.dmesg.gz').write_bytes(gzip.compress(subprocess.check_output(['dmesg'])))
 (w/'returned.json').write_text(json.dumps(r,indent=2)+'\n');os.sync()
 try:
  subprocess.run(['python3','/storage/e900-wcn-resume-trace.py','--collect','--output',str(w)],check=True)
 finally:Path('/sys/devices/platform/aml_pm/time_out').write_text('0')
 os.sync();print(json.dumps(r),flush=True)
