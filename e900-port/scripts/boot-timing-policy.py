#!/usr/bin/env python3
"""Managed, pinned CE initramfs timing instrumentation. No device access."""
import hashlib
import re
from pathlib import Path

PATHS = ('packages/sysutils/busybox/scripts/init',
         'projects/Amlogic-ce/devices/Amlogic-ng/initramfs/platform_init',
         'projects/Amlogic-ce/packages/mediacenter/kodi/scripts/aml-wait-for-dispcap.sh')
# Filled from the pinned CoreELEC fc61125 source, not a running installation.
BASE_HASHES = {'packages/sysutils/busybox/scripts/init': 'fb0291817a8a7739a1493d7b61483bcedd1e15fdf005aa6dba5422418890a4d7', 'projects/Amlogic-ce/devices/Amlogic-ng/initramfs/platform_init': '244cca78fc36974df002cb7e0f803f3ea39f7314cdd0753a9aec1743b10c04da'}
BASE_HASHES['projects/Amlogic-ce/packages/mediacenter/kodi/scripts/aml-wait-for-dispcap.sh'] = '1b3572b4fda39eb2c01a0ebaf7f0e98ed6614501baa56f5cbe58bd9ce2d703eb'
KODI_RECIPE = "projects/Amlogic-ce/packages/mediacenter/kodi/package.mk"
KODI_RECIPE_SHA256 = 'd828a24ec0809cefd477369eb9706c8dbd6f10456e25db6dcebbd1fe2e32ee7e'
COMMON = '''E900_BT_ON=1
case " $(cat /proc/cmdline) " in *" e900_boot_timing=0 "*) E900_BT_ON=0;; esac
e900_bt_mark() {
  [ "$E900_BT_ON" = 1 ] || return "${2:-0}"
  if [ -r /proc/uptime ]; then
    read -r e900_bt_up e900_bt_idle < /proc/uptime
    e900_bt_kmsg=/dev/kmsg
  else
    read -r e900_bt_up e900_bt_idle < /sysroot/proc/uptime || return "${2:-0}"
    e900_bt_kmsg=/sysroot/dev/kmsg
  fi
  echo "<6>e900-boot: stage=$1 uptime=$e900_bt_up rc=${2:-0}" > "$e900_bt_kmsg" 2>/dev/null || :
  return "${2:-0}"
}
'''
HEADLESS_WAIT = '''    # Give a sink time to assert HPD before shortening an explicit headless startup.
    if [ -f /run/e900-fast-headless-kodi ] && [ "$TIMEWAITED" -ge 2 ] &&
       grep -q '^[[:space:]]*0[[:space:]]*$' /sys/class/amhdmitx/amhdmitx0/hpd_state 2>/dev/null &&
       grep -q '^[[:space:]]*0[[:space:]]*$' /sys/class/amhdmitx/amhdmitx0/ready 2>/dev/null; then
      echo "HDMI disconnected. Proceeding with explicit headless Kodi startup."
      TIMEOUT=$TIMEWAITED
      break
    fi
'''

def block(code):
    return '# E900_BT_BEGIN\n'+code+'# E900_BT_END\n'
def insert(s, anchor, addition, after=False):
    if s.count(anchor) != 1:
        raise RuntimeError('Boot timing source anchor drift: '+anchor[:70])
    return s.replace(anchor, anchor+block(addition) if after else block(addition)+anchor)
def instrument(path, base):
    if path == PATHS[2]:
        s = insert(base, '# SPDX-License-Identifier: GPL-2.0-or-later\n',
                   COMMON + "e900_bt_mark kodi.dispcap_wait.begin\ntrap 'e900_bt_mark kodi.dispcap_wait.end \"$?\"' EXIT\n", True)
        return insert(s, '    sleep "$WAIT"\n', HEADLESS_WAIT)
    if path == PATHS[0]:
        anchor='/usr/bin/busybox mount -t tmpfs -o mode=755,size=20%,nr_inodes=800k,nosuid,nodev,strictatime tmpfs /run\n'
        s=insert(base, anchor, COMMON+'e900_bt_mark init.special_mounts_ready\n', True)
        s=insert(s, '  ./platform_init\n', '  e900_bt_mark platform.begin\n')
        s=insert(s, '  ./platform_init\n', '  e900_bt_mark platform.end "$?"\n', True)
        s=insert(s, '  $BOOT_STEP\n', '  e900_bt_mark "init.$BOOT_STEP.begin"\n')
        s=insert(s, '  $BOOT_STEP\n', '  e900_bt_mark "init.$BOOT_STEP.end" "$?"\n', True)
        s=insert(s, 'exec /usr/bin/busybox switch_root /sysroot /usr/lib/systemd/systemd $INIT_ARGS $INIT_UNIT\n', 'e900_bt_mark init.switch_root.begin\n')
        return s
    s=insert(base, '# SPDX-License-Identifier: GPL-2.0-or-later\n', COMMON, True)
    # Mark only real existing operations, never substitute their return value
    # for a timing measurement or swallow an error from a boot step.
    for name, line in (
        ('hdmi.mode_null', '    echo "${display_mode}" > /sys/class/display/mode\n'),
        ('hdmi.frac_policy', '    echo "${frac_rate_policy_user}" > /sys/devices/virtual/amhdmitx/amhdmitx0/frac_rate_policy\n'),
        ('hdmi.mode_set', '    echo "${display_mode_user}" > /sys/class/display/mode\n'),
        ('fb0.geometry','fbset -fb /dev/fb0 -g $X $Y $X $Y_VIRT 32\n'),
        ('fb1.geometry','fbset -fb /dev/fb1 -g 32 32 32 32 32\n'),
        ('fb0.free_scale','echo 0 > /sys/class/graphics/fb0/free_scale\n'),
        ('fb1.free_scale','echo 0 > /sys/class/graphics/fb1/free_scale\n'),
        ('video.disable','echo 1 > /sys/class/video/disable_video\n'),
        ('fb0.unblank','echo 0 > /sys/class/graphics/fb0/blank\n'),
        ('fb1.blank','echo 1 > /sys/class/graphics/fb1/blank\n')):
        s=insert(s,line,'e900_bt_mark '+name+'.begin\n')
        s=insert(s,line,'e900_bt_mark '+name+'.end "$?"\n',True)
    return s

def plan(port, repo, enabled, previous):
    if not enabled:
        return []
    if hashlib.sha256((repo/KODI_RECIPE).read_bytes()).hexdigest()!=KODI_RECIPE_SHA256:
        raise RuntimeError('Unpinned Amlogic Kodi package override')
    old={e['destination']:e for e in previous or []}
    result=[]
    for path in PATHS:
        raw=(repo/path).read_text()
        if path in old and hashlib.sha256(raw.encode()).hexdigest()!=old[path]['sha256']:
            raise RuntimeError('Locally edited boot timing source: '+path)
        base=re.sub(r'^# E900_BT_BEGIN\n.*?^# E900_BT_END\n','',raw,flags=re.M|re.S)
        if hashlib.sha256(base.encode()).hexdigest()!=BASE_HASHES[path]:
            raise RuntimeError('Unpinned boot timing source: '+path)
        content=instrument(path,base)
        result.append((path, content, dict(destination=path,sha256=hashlib.sha256(content.encode()).hexdigest(),packages=['kodi'] if path == PATHS[2] else ['busybox','linux','media_modules-aml'])))
    path='projects/Amlogic-ce/devices/Amlogic-ng/patches/kodi/9000-e900-boot-timing.patch'
    f=repo/path
    if f.exists() and (path not in old or hashlib.sha256(f.read_bytes()).hexdigest()!=old[path]['sha256']):
        raise RuntimeError('Locally edited or unmanaged Kodi timing patch')
    content=(port/'patches/kodi/0001-e900-boot-timing.patch').read_text()
    result.append((path,content,dict(destination=path,sha256=hashlib.sha256(content.encode()).hexdigest(),packages=['kodi'])))
    return result
