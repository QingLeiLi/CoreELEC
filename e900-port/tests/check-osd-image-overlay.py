#!/usr/bin/env python3
"""Exercise actual CE image overlay copying and checked cache/installer migration."""
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from unittest import mock

PORT=Path(__file__).resolve().parents[1]
REF=Path(os.environ.get('E900_CE_REFERENCE',PORT/'reference/CoreELEC'))
def load(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
installer=load('overlay_installer',PORT/'scripts/install-patches.py')
cache=load('overlay_cache',PORT/'scripts/build-cache.py')
with tempfile.TemporaryDirectory(prefix='e900-osd-overlay-') as tmp:
 root=Path(tmp);checkout=root/'repo';port=root/'port'
 for name in ['scripts','patches','boards','config','vendor']:shutil.copytree(PORT/name,port/name,ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copy2(PORT/'pins.json',port/'pins.json');installer.PORT=port
 recipes=['projects/Amlogic-ce/packages/linux/package.mk','projects/Amlogic-ce/packages/linux-drivers/amlogic/media_modules-aml/package.mk','projects/Amlogic-ce/packages/linux-drivers/amlogic/uwe5631-aml/package.mk','packages/sysutils/keyutils/package.mk','packages/sysutils/usbutils/package.mk','packages/network/connman/package.mk','packages/network/wireguard-linux-compat/package.mk','packages/network/wireguard-tools/package.mk','projects/Amlogic-ce/packages/tools/u-boot-tools/package.mk','packages/tools/megatools/package.mk','packages/tools/nano/package.mk','config/optimize','scripts/image','packages/sysutils/busybox/scripts/init','projects/Amlogic-ce/devices/Amlogic-ng/initramfs/platform_init','projects/Amlogic-ce/packages/mediacenter/kodi/scripts/aml-wait-for-dispcap.sh','projects/Amlogic-ce/packages/mediacenter/kodi/package.mk']
 for rel in recipes:
  dest=checkout/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(REF/rel,dest)
 with mock.patch.dict(os.environ,{'E900_SOURCE_TRACE':'0','E900_VDIN_CAPTURE':'0','E900_INCREMENTAL_REUSE':'1'}),mock.patch.object(installer.subprocess,'check_output',return_value=installer.PINS['coreelec']):
  installer.install(checkout,'decoder')
  state=json.loads((checkout/'.e900-profile.json').read_text())
  assert any(e['destination'].endswith('/addons/resource.language.zh_cn/addon.xml') for e in state['image_files'])
  generic = ET.fromstring(installer.image_overlay_files('decoder')[
   'projects/Amlogic-ce/devices/Amlogic-ng/filesystem/usr/share/kodi/addons/repository.xbmc.org/addon.xml'])
  assert generic.get('id') == 'repository.xbmc.org' and generic.get('version') == '9.9.1'
  directory = generic.find("extension[@point='xbmc.addon.repository']/dir")
  base = 'https://mirrors.aliyun.com/osmc/osmc/download/kodi/addons/omega'
  assert directory.findtext('info') == base + '/addons.xml.gz'
  assert directory.findtext('checksum') == base + '/addons.xml.gz.md5'
  assert directory.find('checksum').get('verify') == 'md5'
  assert directory.findtext('datadir') == base and directory.findtext('artdir') == base
  assert not any(e['destination'].endswith('/repository.coreelec/addon.xml') for e in state['image_files'])
  # Run the pinned CE functions, rather than reimplementing their copy behavior.
  functions=(REF/'config/functions').read_text();a=functions.index('enable_service() {');b=functions.index('### MULTI-THREADED',a)
  image=(REF/'scripts/image').read_text();a=image.index('# Copy DEVICE related files');b=image.index('# Replace placeholders',a)
  target=root/'system';target.mkdir()
  program=functions[functions.index('enable_service() {'):functions.index('### MULTI-THREADED',functions.index('enable_service() {'))]+ '\nINSTALL="$1"\nPROJECT_DIR="$2"\nPROJECT=Amlogic-ce\nDEVICE=Amlogic-ng\n'+image[a:b]
  if sys.platform == 'darwin':
   # The synthetic destination is empty: GNU's remove-destination is a no-op.
   # Keep CE's actual script intact while adapting BSD cp's option parser only.
   assert not list(target.iterdir())
   program = 'cp() { if [ "$1" = "-PR" ] && [ "$2" = "--remove-destination" ]; then shift 2; command cp -PR "$@"; else command cp "$@"; fi; }\n' + program
  subprocess.run(['bash','-e','-c',program,'test',str(target),str(checkout/'projects')],check=True)
  # A file in the development projects/ tree is insufficient: verify the
  # pinned build checkout and real final-image copy both carry/select it.
  keymap=(target/'usr/lib/udev/rc_keymaps/e900v21c.toml').read_text()
  assert keymap==(PORT/'config/e900v21c.toml').read_text()
  assert '0xb3d2 = "KEY_DOWN"' in keymap and '0xb3ce = "KEY_OK"' in keymap
  rule_bytes=(target/'etc/rc_maps.cfg').read_bytes()
  assert b'\r' not in rule_bytes, 'rc_maps must use LF: CR-only fragments can become invalid records'
  rules=[line.split() for line in (target/'etc/rc_maps.cfg').read_text().splitlines() if line.strip() and not line.lstrip().startswith('#')]
  assert all(len(r)==3 for r in rules), 'Reject terminal transcripts and malformed rc_maps records'
  assert all(r[0] != 'spawn' and not any('password:' in x for x in r) for r in rules)
  assert [r for r in rules if r[:2]==['meson-ir','rc-empty']]==[['meson-ir','rc-empty','e900v21c.toml']]
  routing=[line.strip() for line in (target/'usr/lib/sysctl.d/90-e900-linkdown-routes.conf').read_text().splitlines() if line.strip() and not line.lstrip().startswith('#')]
  pvr_buffer=(target/'usr/lib/sysctl.d/90-e900-pvr-rtp-buffer.conf').read_text().splitlines()
  pvr_enable=(target/'usr/lib/tmpfiles.d/e900-pvr-rtp-buffer.conf').read_text().splitlines()
  assert 'net.core.rmem_max = 8388608' in pvr_buffer
  assert 'f /run/e900-pvr-rtp-buffer 0644 root root -' in pvr_enable
  assert routing==['net.ipv4.conf.eth0.ignore_routes_with_linkdown = 1',
                  'net.ipv4.conf.wlan0.ignore_routes_with_linkdown = 1',
                  'net.ipv4.conf.eth0.arp_ignore = 1',
                  'net.ipv4.conf.wlan0.arp_ignore = 1']
  unit=(target/'usr/lib/systemd/system/e900-osd-rdma-image.service').read_text()
  assert 'Before=kodi.service' in unit and 'graphical.target' not in unit
  assert 'After=local-fs.target systemd-modules-load.service' in unit
  assert 'RequiresMountsFor=/storage' in unit
  readahead = target / 'usr/lib/systemd/system/kodi.service.d/25-e900-usb-readahead.conf'
  assert 'ExecStartPre=-/bin/sh /usr/lib/e900-boot/e900-usb-readahead.sh' in readahead.read_text()
  assert (target / 'usr/lib/e900-boot/e900-usb-readahead.sh').is_file()
  for service in ('nmbd', 'smbd'):
    samba = target / f'usr/lib/systemd/system/{service}.service.d/25-e900-samba-parallel-boot.conf'
    assert samba.read_bytes() == (port / 'config/25-e900-samba-parallel-boot.conf').read_bytes()
  assert 'ExecStart=/usr/bin/python3 /usr/lib/e900-boot/e900-osd-rdma-boot.py' in unit
  assert 'ConditionKernelCommandLine=amvideo.gxlx2_hw_init_wait=0' in unit
  drop=(target/'usr/lib/systemd/system/kodi.service.d/30-e900-osd-rdma-image.conf').read_text()
  assert 'Requires=e900-osd-rdma-image.service' in drop and 'After=e900-osd-rdma-image.service' in drop
  calibration_drop=(target/'usr/lib/systemd/system/kodi.service.d/35-e900-hdmi-calibration.conf').read_text()
  assert 'ExecStartPre=-/usr/bin/python3 /usr/lib/e900-boot/e900-hdmi-calibration.py' in calibration_drop
  calibration=load('image_hdmi_calibration',target/'usr/lib/e900-boot/e900-hdmi-calibration.py')
  preset=target/'usr/share/kodi/config/e900-hdmi-calibration.json'
  data=json.loads(preset.read_text())
  p50='1920x1080 @ 50.00 - Full Screen'
  p60='1920x1080 @ 60.00 - Full Screen'
  modes=data['modes']
  assert set(modes)=={p50,p60}
  assert modes[p50]['overscan']=={'left':33,'top':23,'right':1878,'bottom':1058}
  assert modes[p60]['overscan']=={'left':31,'top':22,'right':1887,'bottom':1058}
  connector=root/'hdmi';connector.mkdir()
  (connector/'hpd_state').write_text('1')
  edid=bytes.fromhex('00ffffffffffff00')+bytes(119)+bytes([6])
  (connector/'rawedid').write_text(edid.hex())
  other=calibration.connected_edid(connector)
  assert other==hashlib.sha256(edid).hexdigest() and other!=data['edid_sha256']
  (connector/'hpd_state').write_text('0')
  assert calibration.connected_edid(connector) is None
  (connector/'hpd_state').write_text('1')
  (connector/'rawedid').write_text((edid[:-1]+b'\x00').hex())
  assert calibration.connected_edid(connector) is None
  gui=root/'guisettings.xml'
  baseline='<settings version="2"><setting id="lookandfeel.skinzoom">0</setting></settings>'
  gui.write_text(baseline)
  assert not calibration.apply_calibration(gui,preset,other) and gui.read_text()==baseline
  assert calibration.apply_calibration(gui,preset,data['edid_sha256'])
  with_preset=gui.read_bytes()
  rows=ET.parse(gui).findall('./resolutions/resolution')
  assert {row.findtext('description') for row in rows}=={p50,p60}
  assert all(calibration.has_values(row,modes[row.findtext('description')]) for row in rows)
  assert not calibration.apply_calibration(gui,preset,data['edid_sha256']) and gui.read_bytes()==with_preset

  # A 60 Hz-only image may have already seeded and recorded that mode.
  initial=ET.parse(gui)
  resolutions=initial.find('resolutions')
  resolutions.remove(resolutions.find(f"resolution[description='{p50}']"))
  initial.write(gui)
  calibration_state=root/'.e900-hdmi-calibration.json'
  calibration_state.write_text(json.dumps(dict(description=p60,**modes[p60])))
  assert calibration.apply_calibration(gui,preset,data['edid_sha256'])
  assert set(json.loads(calibration_state.read_text())['modes'])=={p50,p60}
  assert calibration.apply_calibration(gui,preset,other)
  assert not ET.parse(gui).findall('./resolutions/resolution') and not calibration_state.exists()

  # A manually calibrated 50 Hz entry survives matching and a display change.
  gui.write_text(baseline.replace('</settings>',f'<resolutions><resolution><description>{p50}</description>'
                                 '<overscan><left>34</left></overscan></resolution></resolutions></settings>'))
  assert calibration.apply_calibration(gui,preset,data['edid_sha256'])
  assert ET.parse(gui).findtext(f"./resolutions/resolution[description='{p50}']/overscan/left")=='34'
  assert calibration.apply_calibration(gui,preset,other)
  assert [row.findtext('description') for row in ET.parse(gui).findall('./resolutions/resolution')]==[p50]
  assert not calibration_state.exists()
  timing=(target/'usr/lib/systemd/system/e900-boot-timing.service').read_text()
  timing_drop=(target/'usr/lib/systemd/system/kodi.service.d/40-e900-boot-timing.conf').read_text()
  assert 'After=kodi.service' in timing and 'ConditionKernelCommandLine=!e900_boot_timing=0' in timing
  assert 'Wants=e900-boot-timing.service' in timing_drop and 'After=e900-boot-timing.service' not in timing_drop
  assert (target/'usr/lib/e900-boot/e900-boot-timing.py').is_file()
  iptv_drop=(target/'usr/lib/systemd/system/kodi.service.d/45-e900-iptv-default.conf').read_text()
  assert 'ExecStartPre=-/usr/bin/python3 /usr/lib/e900-boot/e900-iptv-default.py' in iptv_drop
  iptv=load('image_iptv_default',target/'usr/lib/e900-boot/e900-iptv-default.py')
  iptv_template=target/'usr/share/kodi/config/e900-iptv-simple-default.xml'
  values={n.get('id'):n.text for n in ET.parse(iptv_template).getroot()}
  assert values['m3uPathType']=='1' and values['kodi_addon_instance_enabled']=='true'
  assert values['m3uUrl']=='http://192.168.31.21:8787/playlist-rtp2httpd.m3u'
  dt=root/'coreelec-dt-id';dt.write_bytes(b'other_board\0')
  profile=root/'pvr.iptvsimple'
  assert not iptv.seed_instance(dt,profile,iptv_template) and not profile.exists()
  dt.write_bytes(b'gxlx2_p291_1g_e900v21c\0')
  profile.mkdir()
  (profile/'settings.xml').write_text('legacy')
  assert not iptv.seed_instance(dt,profile,iptv_template)
  assert (profile/'settings.xml').read_text()=='legacy'
  (profile/'settings.xml').unlink()
  custom=profile/'instance-settings-2.xml';custom.write_text('custom')
  assert not iptv.seed_instance(dt,profile,iptv_template) and custom.read_text()=='custom'
  custom.unlink()
  assert iptv.seed_instance(dt,profile,iptv_template)
  instance=profile/'instance-settings-1.xml'
  assert instance.read_bytes()==iptv_template.read_bytes()
  assert not iptv.seed_instance(dt,profile,iptv_template)
  assert list(profile.iterdir())==[instance]
  assert (target/'usr/lib/e900-boot/e900-boot-mark.sh').is_file()
  network=(target/'usr/lib/systemd/system/kodi-waitonnetwork.service.d/20-e900-fast-boot.conf').read_text()
  assert 'ConditionPathExists=/storage/.config/e900-boot-wait-network' in network
  assert 'ExecStart=' not in network and 'connman.service' not in network
  wol=(target/'usr/lib/systemd/system/e900-wol.service').read_text()
  assert 'ExecStart=/bin/sh /usr/lib/e900-boot/e900-wol.sh' in wol and 'ExecStop=' not in wol
  wol_script=(target/'usr/lib/e900-boot/e900-wol.sh').read_text()
  wol_board=root/'wol-board'; wol_board.write_bytes(b'gxlx2_p291_1g_e900v21c\0')
  wol_tool=root/'ethtool'; wol_tool.write_text(
   '#!/bin/sh\nif [ "$1" = eth0 ]; then printf "%s\\n" "$WOL_STATE"; else printf "%s\\n" "$*"; fi\n')
  wol_tool.chmod(0o755)
  wol_script=wol_script.replace('/proc/device-tree/coreelec-dt-id',str(wol_board))
  wol_script=wol_script.replace('/usr/sbin/ethtool',str(wol_tool))
  for current, expected in [('d','-s eth0 wol g\n'),('g','')]:
   wol_state=f'\tSupports Wake-on: g\n\tWake-on: {current}'
   result=subprocess.run(['/bin/sh','-c',wol_script],check=True,text=True,capture_output=True,
                         env=dict(os.environ,WOL_STATE=wol_state)).stdout
   assert result==expected, (current,result)
  assert (target/'usr/lib/systemd/system/multi-user.target.wants/e900-wol.service').readlink()==Path('../e900-wol.service')
  netconsole=(target/'usr/lib/systemd/system/e900-netconsole.service').read_text()
  assert 'ConditionPathExists=/storage/.config/e900-netconsole.json' in netconsole
  assert 'network-online.target' not in netconsole
  assert (target/'usr/lib/e900-boot/e900-netconsole-service.py').is_file()
  assert (target/'usr/lib/systemd/system/multi-user.target.wants/e900-netconsole.service').readlink()==Path('../e900-netconsole.service')
  modules=(target/'usr/lib/modules-load.d/e900-unisoc.conf').read_text()
  assert [line for line in modules.splitlines() if line and not line.startswith('#')] == ['sprdwl_ng']
  boot=load('image_boot_policy',target/'usr/lib/e900-boot/e900-osd-rdma-boot.py')
  assert json.loads((target/'usr/lib/e900-boot/source-contract.json').read_text())==boot.SOURCE_CONTRACT
  assert all(x not in unit for x in ['/storage/.config/e900-osd-rdma-boot.py','ExecStartPre='])
  # An overlay-only revision must alter restore state but keep all compiled work.
  sentinel=checkout/'build.test/toolchain/keep';sentinel.parent.mkdir(parents=True);sentinel.write_text('compiler')
  linux=checkout/'build.test/build/linux-verified/keep';linux.parent.mkdir(parents=True);linux.write_text('kernel')
  host={'host':'test'};before=cache.identities(port,'decoder',root/'work',host)
  cfg=port/'config/e900-osd-rdma-image.service';cfg.write_text(cfg.read_text()+'\n# image-only revision\n')
  after=cache.identities(port,'decoder',root/'work',host)
  assert before['compat']==after['compat'] and before['state']!=after['state']
  installer.install(checkout,'decoder')
  updated=json.loads((checkout/'.e900-profile.json').read_text())
  assert installer.invalidated_packages(state,updated)==[]
  assert sentinel.read_text()=='compiler' and linux.read_text()=='kernel' and not (checkout/'.e900-invalidate.json').exists()
  managed=checkout/state['image_files'][0]['destination'];managed.write_bytes(managed.read_bytes()+b'\n# user edit\n')
  try:installer.install(checkout,'decoder')
  except RuntimeError as e:assert 'Locally edited image overlay' in str(e)
  else:raise AssertionError('Overwrote a local overlay edit')
 assert not installer.image_overlay_files('identify')
print('PASS: actual CE image copy installs original IR map/selection, helper and Kodi dependency; overlay-only edits retain kernel/toolchain and reject local edits')
print('PENDING: full source image build and physical boot on that new image')
