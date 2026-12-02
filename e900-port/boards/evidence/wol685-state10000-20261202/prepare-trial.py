from pathlib import Path
import subprocess,json,os,re,gzip,time
T=Path('/sys/kernel/debug/tracing');w=Path('/storage/e900-wol685-state10000');w.mkdir(exist_ok=True);assert not (w/'prepared.json').exists()
assert Path('/sys/module/gx_pm/parameters/e900_pm_timeout').read_text().strip()=='30'
assert Path('/sys/firmware/devicetree/base/cpus/idle-states/system-sleep-0/arm,psci-suspend-param').read_bytes()==bytes.fromhex('00010000')
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip();assert boot=='f4a0c57b-cee4-47e3-a752-5535510dce59'
assert (T/'current_tracer').read_text().strip()=='nop' and (T/'events/enable').read_text().strip()=='0'
assert (T/'set_ftrace_filter').read_text().strip()=='#### all functions enabled ####'
assert Path('/sys/class/net/eth0/carrier').read_text().strip()=='1'
assert Path('/sys/class/net/eth0/device/power/wakeup').read_text().strip()=='enabled'
assert Path('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()=='N'
assert Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()=='0'
subprocess.run(['ip','route','del','192.168.31.36/32','dev','eth0'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
route=subprocess.check_output(['ip','route','list'],text=True);assert not any(line.startswith('192.168.31.36 ') or line.startswith('192.168.31.36/32 ') for line in route.splitlines())
(w/'route-before.txt').write_text(route)
subprocess.run(['ip','route','add','192.168.31.36/32','dev','eth0','src','192.168.31.11'],check=True)
assert 'dev eth0' in subprocess.check_output(['ip','route','get','192.168.31.36'],text=True)
old=dict(on=(T/'tracing_on').read_text().strip(),clock=re.search(r'\[(\w+)\]',(T/'trace_clock').read_text())[1],buffer=(T/'buffer_size_kb').read_text().split()[0],pm_timeout=Path('/sys/module/gx_pm/parameters/e900_pm_timeout').read_text().strip())
(w/'before-trace.gz').write_bytes(gzip.compress((T/'trace').read_bytes()));(w/'before.dmesg.gz').write_bytes(gzip.compress(subprocess.check_output(['dmesg'])))
events=['power/suspend_resume','power/device_pm_callback_start','power/device_pm_callback_end'];functions=['slp_mgr_wakeup','hci_cmd_send_sync','sprdwl_suspend_resume_handle']
try:
 (T/'tracing_on').write_text('0');(T/'trace_clock').write_text('global');(T/'buffer_size_kb').write_text('256');(T/'trace').write_text('')
 (T/'set_ftrace_filter').write_text('\n'.join(functions));(T/'current_tracer').write_text('function')
 for ev in events:(T/'events'/ev/'enable').write_text('1')
 (T/'tracing_on').write_text('1');(T/'trace_marker').write_text('E900_WOL685_PREPARED')
 Path('/sys/devices/platform/aml_pm/time_out').write_text('45')
 assert Path('/sys/devices/platform/aml_pm/time_out').read_text().strip()=='45'
 report=dict(boot=boot,time=time.time(),old=old,events=events,functions=functions,firmware_timeout=45,PM_diagnostic_timeout=30,wifi_enabled=True,bluetooth_enabled=True,temporary_return_route='192.168.31.36/32 dev eth0 src 192.168.31.11',wake_on=subprocess.check_output(['ethtool','eth0'],text=True).split('Wake-on:')[-1].splitlines()[0].strip(),target_mac=Path('/sys/class/net/eth0/address').read_text().strip())
 (w/'prepared.json').write_text(json.dumps(report,indent=2)+'\n');os.sync();print(json.dumps(report),flush=True)
except BaseException:
 (T/'tracing_on').write_text('0')
 for ev in events:(T/'events'/ev/'enable').write_text('0')
 (T/'current_tracer').write_text('nop');(T/'set_ftrace_filter').write_text('');(T/'trace_clock').write_text(old['clock']);(T/'buffer_size_kb').write_text(old['buffer']);(T/'tracing_on').write_text(old['on'])
 Path('/sys/devices/platform/aml_pm/time_out').write_text('0')
 subprocess.run(['ip','route','del','192.168.31.36/32','dev','eth0']);raise
