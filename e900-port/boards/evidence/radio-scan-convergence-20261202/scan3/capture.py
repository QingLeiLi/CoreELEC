from pathlib import Path
import subprocess,time,json,re,gzip
T=Path('/sys/kernel/debug/tracing');w=Path('/storage/e900-radio-scan3');w.mkdir()
assert (T/'current_tracer').read_text().strip()=='nop' and (T/'events/enable').read_text().strip()=='0'
assert (T/'set_ftrace_filter').read_text().strip()=='#### all functions enabled ####'
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();assert boot=='493cb627-9620-43e4-b596-91d515f023ca'
functions=['sprdwl_event_scan_done','sprdwl_scan_done','sprdwl_scan_timeout','sprdwl_scan','cfg80211_scan_done','__cfg80211_scan_done','___cfg80211_scan_done','nl80211_build_scan_msg','nl80211_send_scan_result','nl80211_trigger_scan']
events=['cfg80211/cfg80211_scan_done','cfg80211/rdev_scan']
old=dict(on=(T/'tracing_on').read_text().strip(),clock=re.search(r'\[(\w+)\]',(T/'trace_clock').read_text())[1],buffer=(T/'buffer_size_kb').read_text().split()[0])
(w/'before-trace.gz').write_bytes(gzip.compress((T/'trace').read_bytes()))
report=dict(boot=boot,functions=functions,events=events,old=old,sleep=False,radio_hardware_reset=False,supplicant_restart=True)
p=None
try:
 (T/'tracing_on').write_text('0');(T/'trace_clock').write_text('global');(T/'buffer_size_kb').write_text('512');(T/'trace').write_text('')
 (T/'set_ftrace_filter').write_text('\n'.join(functions));(T/'current_tracer').write_text('function')
 for ev in events:(T/'events'/ev/'enable').write_text('1')
 (T/'tracing_on').write_text('1');(T/'trace_marker').write_text('E900_SCAN3_BEGIN')
 link=Path('/sys/class/net/eth0/carrier').read_text().strip();assert link=='1'
 restart=subprocess.run(['systemctl','--no-block','restart','wpa_supplicant'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5)
 report['supplicant_restart']=dict(returncode=restart.returncode,stderr=restart.stderr[:200])
 time.sleep(3)
 p=subprocess.Popen(['connmanctl','scan','wifi'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 try:
  out,err=p.communicate(timeout=18);report['request']=dict(returncode=p.returncode,stdout=out[:250],stderr=err[:250])
 except subprocess.TimeoutExpired:
  p.terminate();p.communicate(timeout=3);report['request']=dict(timeout=True,client_terminated=True)
 time.sleep(2);(T/'trace_marker').write_text('E900_SCAN3_END');(T/'tracing_on').write_text('0')
 (w/'trace.txt').write_text((T/'trace').read_text());report['stats']={p.parent.name:p.read_text() for p in (T/'per_cpu').glob('cpu*/stats')}
finally:
 if p and p.poll() is None:p.kill();p.wait()
 (T/'tracing_on').write_text('0')
 for ev in events:(T/'events'/ev/'enable').write_text('0')
 (T/'current_tracer').write_text('nop');(T/'set_ftrace_filter').write_text('');(T/'trace_clock').write_text(old['clock']);(T/'buffer_size_kb').write_text(old['buffer']);(T/'tracing_on').write_text(old['on'])
 report['restored']=True;(w/'result.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report),flush=True)
