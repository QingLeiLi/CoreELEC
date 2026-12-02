from pathlib import Path
import subprocess,json,time,os,gzip
w=Path('/storage/e900-wol685-state10000');T=Path('/sys/kernel/debug/tracing');settings=json.loads((w/'prepared.json').read_text());assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==settings['boot']
assert not (w/'request.json').exists()
r=dict(boot=settings['boot'],mode='mem',request_epoch=time.time(),request_uptime=Path('/proc/uptime').read_text().strip(),firmware_timeout=Path('/sys/devices/platform/aml_pm/time_out').read_text().strip())
(w/'request.json').write_text(json.dumps(r,indent=2)+'\n');os.sync();(T/'trace_marker').write_text('E900_WOL685_MEM_REQUEST')
try:
 import importlib.util
 spec=importlib.util.spec_from_file_location('pm_once','/storage/e900-wol-state10000/pm-state-once.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 module.request_once('mem')
 r['sysfs_write_returned']=True
except BaseException as e:r['error']=type(e).__name__+': '+str(e)
finally:
 r['returned_epoch']=time.time();r['returned_uptime']=Path('/proc/uptime').read_text().strip()
 (T/'trace_marker').write_text('E900_WOL685_MEM_RETURN');(T/'tracing_on').write_text('0')
 (w/'after.trace.gz').write_bytes(gzip.compress((T/'trace').read_bytes()));(w/'after.dmesg.gz').write_bytes(gzip.compress(subprocess.check_output(['dmesg'])))
 r['stats']={p.parent.name:p.read_text() for p in (T/'per_cpu').glob('cpu*/stats')}
 r['time_out_before_cleanup']=Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()
 for ev in settings['events']:(T/'events'/ev/'enable').write_text('0')
 (T/'current_tracer').write_text('nop');(T/'set_ftrace_filter').write_text('');(T/'trace_clock').write_text(settings['old']['clock']);(T/'buffer_size_kb').write_text(settings['old']['buffer']);(T/'tracing_on').write_text(settings['old']['on'])
 Path('/sys/devices/platform/aml_pm/time_out').write_text('0')
 r['trace_restored']=True;r['time_out_final']=Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()
 (w/'returned.json').write_text(json.dumps(r,indent=2)+'\n');os.sync()
 print(json.dumps(r),flush=True)
