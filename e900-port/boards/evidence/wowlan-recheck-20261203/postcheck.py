import json,pathlib,subprocess,mmap,os,struct,time
P=pathlib.Path
r={'boot':P('/proc/sys/kernel/random/boot_id').read_text().strip(),'epoch':time.time()}
def run(args):
 try:
  p=subprocess.run(args,capture_output=True,text=True,timeout=6);return {'ret':p.returncode,'out':p.stdout,'err':p.stderr}
 except subprocess.TimeoutExpired:return {'timeout':True}
r['suspend_reason_sysfs']=run(['cat','/sys/devices/platform/aml_pm/suspend_reason'])
regs=list(P('/proc/device-tree').rglob('exit_reg'))
assert len(regs)==1,regs
raw=regs[0].read_bytes();assert len(raw)==4
address=int.from_bytes(raw,'big');assert 0xc8100000<=address<0xc8101000
fd=os.open('/dev/mem',os.O_RDONLY|os.O_SYNC)
try:
 with mmap.mmap(fd,4096,flags=mmap.MAP_SHARED,prot=mmap.PROT_READ,offset=address&~4095) as m:
  value=struct.unpack_from('<I',m,address&4095)[0]
finally:os.close(fd)
r['firmware_exit']={'dt_property':str(regs[0]),'address':hex(address),'raw':hex(value),'reason_nibble':(value>>28)&15}
r['wlan_ping']=run(['ping','-I','wlan0','-c','3','-W','2','192.168.31.1'])
r['hci']=run(['hciconfig','hci0'])
r['hci_fault']=P('/sys/module/sprdbt_tty/parameters/e900_hci_sync_fault').read_text().strip()
r['services']={n:run(['systemctl','is-active',n]) for n in ['kodi','bluetooth','connman']}
r['before_cleanup_emmc_ios']=P('/sys/kernel/debug/emmc/ios').read_text()
# Resume restored the old DT's 50MHz cap. Restore the pretrial temporary 25MHz
# through the existing claimed-host debugfs interface, not raw MMIO writes.
clock=P('/sys/kernel/debug/emmc/clock');r['before_cleanup_emmc_clock']=clock.read_text().strip()
assert r['before_cleanup_emmc_clock'] in ['25000000','50000000']
if r['before_cleanup_emmc_clock']=='50000000':clock.write_text('25000000')
r['after_cleanup_emmc_ios']=P('/sys/kernel/debug/emmc/ios').read_text()
r['timer']=P('/sys/devices/platform/aml_pm/time_out').read_text().strip()
r['tracer']=P('/sys/kernel/debug/tracing/current_tracer').read_text().strip()
r['printk']=P('/proc/sys/kernel/printk').read_text().strip()
print(json.dumps(r,indent=2))
