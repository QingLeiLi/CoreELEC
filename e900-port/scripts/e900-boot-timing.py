#!/usr/bin/env python3
"""Bounded boot trace collector. EGL success is not proof of HDMI pixels."""
import argparse
import json
import os
from pathlib import Path
import re
import select
import subprocess
import time

STAGE = re.compile(r'\be900-boot: stage=([a-zA-Z0-9_.-]+)\b(.*)')
DMESG_STAMP = re.compile(r'^\[\s*(\d+)\.(\d{1,6})(?:@\d+)?\](?:[\s-]|[A-Za-z] )+(.*)$')
HPD_WORKER = {
    'hdmitx: system: plugin': 'hdmi.hpd_plugin_worker',
    'hdmitx: system: plugout': 'hdmi.hpd_plugout_worker',
    'hdmitx: system: e900 BL33 HDMI handoff: keeping VIC 31 PHY': 'hdmi.bl33_link_kept',
}

def parse_record(line):
    # Native /dev/kmsg format: priority,sequence,timestamp_usec,flags;message.
    head, sep, msg = line.partition(';')
    if not sep:
        return None
    values = head.split(',')
    if len(values) < 3 or not values[1].isdigit() or not values[2].isdigit():
        return None
    mark = STAGE.search(msg)
    if not mark:
        message = msg.strip()
        if message in HPD_WORKER:
            return {'stage': HPD_WORKER[message], 'kernel_printk_s': int(values[2])/1000000,
                    'sequence': int(values[1]), 'pid': None, 'rc': 0, 'message': message}
        native = (
            ('Booting Linux on physical CPU', 'linux.first_printk'),
            ('Freeing unused kernel memory:', 'linux.init_memory_freed'),
            ('e900-hw-init: complete ', 'media.fixed_init_complete'),
            ('e900-osd-rearm: replay ', 'osd.kernel_rearm_submitted'),
            ('hdmitx: mode name ', 'hdmi.detected_mode'),
            ('hdmitx: hw: alread display in uboot 0x', 'hdmi.bl_output_detected'),
            ('hdmitx: hw: hdmitx_get_isaformat:', 'hdmi.output_probe_isa_format'),
            ('hdmitx: hw: P_HHI_HDMI_CLK_CNTL :', 'hdmi.output_probe_clock'),
            ('hdmitx: hw: P_HHI_HDMI_PLL_CNTL :', 'hdmi.output_probe_pll'),
            ('hdmitx: alread display in uboot', 'hdmi.vout_init_skip_modeset'),
            ('hdmitx: system: get current mode:', 'hdmi.mode_request'),
            ('e900 BL33 HDMI candidate:', 'hdmi.bl33_candidate'),
            ('e900 BL33 HDMI cancel:', 'hdmi.bl33_cancel'),
            ('e900 BL33 HDMI fallback:', 'hdmi.bl33_fallback'),
            ('e900 BL33 HDMI format:', 'hdmi.bl33_format'),
            ('e900 HDMI plugin result:', 'hdmi.plugin_result'),
            ('hdmitx: hw: avmute set to ', 'hdmi.avmute_request'),
            ('hdmitx: video: already init VIC =', 'hdmi.vic_before_config'),
            ('config hdmitx IP vic =', 'hdmi.hw_config_entry'),
        )
        for text, stage in native:
            if text in msg:
                event = {'stage':stage,'kernel_printk_s':int(values[2])/1000000,
                         'sequence':int(values[1]),'pid':None,'rc':0,'message':msg.strip()[:256]}
                if stage == 'hdmi.avmute_request':
                    # hdmi_tx_module.h MISC_AVMUTE_OP values, not the sysfs write values.
                    action = msg.split(text, 1)[1].strip()
                    event['action'] = {'0':'off','1':'clear','2':'set'}.get(action, 'unknown')
                return event
        return None
    fields = dict(re.findall(r'([a-z_]+)=([^\s]+)', mark[2]))
    result = {'stage':mark[1], 'kernel_printk_s':int(values[2])/1000000,
              'sequence':int(values[1]), 'pid':int(fields['pid']) if fields.get('pid','').isdigit() else None}
    try:
        result['boottime_s'] = int(fields['boottime_ns'])/1000000000 if 'boottime_ns' in fields else float(fields['uptime'])
        result['rc'] = int(fields.get('rc',0))
    except (KeyError, ValueError):
        return None
    return result


def parse_offline_record(line):
    record = parse_record(line)
    if record is not None:
        return record
    stamp = DMESG_STAMP.match(line)
    if stamp is None:
        return None
    seconds, fraction, message = stamp.groups()
    usec = int(seconds) * 1000000 + int(fraction.ljust(6, '0'))
    record = parse_record('6,0,%d,-;%s' % (usec, message))
    if record is not None:
        record['sequence'] = None
    return record


def summarize(events, boot, status, dropped=0):
    spans=[]; pending={}
    for event in events:
        name=event['stage']
        if name.endswith('.begin'):
            pending[name[:-6]]=event
        elif name.endswith('.end'):
            start=pending.pop(name[:-4],None)
            if start:
                spans.append({'stage':name[:-4], 'begin_s':start['boottime_s'],
                              'elapsed_s':event['boottime_s']-start['boottime_s'], 'rc':event['rc']})
    gui_by_pid={e['pid']:e for e in events if e['stage']=='kodi.gui_render_returned'}
    candidates=[e for e in events if e['stage']=='kodi.first_gui_egl_swap'
                and e['pid'] is not None and e['pid'] in gui_by_pid
                and gui_by_pid[e['pid']]['boottime_s'] <= e['boottime_s']]
    first=min(candidates,key=lambda e:e['boottime_s']) if candidates else None
    required = ['init.special_mounts_ready','platform.begin','platform.end',
                'init.load_modules.begin','init.load_modules.end',
                'init.check_disks.begin','init.check_disks.end',
                'init.mount_flash.begin','init.mount_flash.end',
                'init.mount_sysroot.begin','init.mount_sysroot.end',
                'init.mount_storage.begin','init.mount_storage.end',
                'init.load_splash.begin','init.load_splash.end',
                'init.switch_root.begin','kodi.dispcap_wait.begin','kodi.dispcap_wait.end',
                'kodi.service_start',
                'kodi.gui_render_returned','kodi.first_egl_swap','kodi.first_gui_egl_swap']
    seen = {e['stage'] for e in events}
    return {'schema':1,'boot_id':boot,'status':status,'clock':'CLOCK_BOOTTIME (Linux boot origin)',
            'missing_events':[name for name in required if name not in seen],
            'kernel_to_gui_swap_s':first['boottime_s'] if first else None,
            'soc_power_on_to_visible_pixels_s':None,
            'first_gui_swap_pid':first['pid'] if first else None,
            'missing_or_unmeasured':['ROM/BL2/DDR/BL31/BL33 timing','physical HDMI/TV first visible pixels'],
            'unclosed_spans':sorted(pending),'events_dropped':dropped,'events':events,
            'spans':sorted(spans,key=lambda e:e['elapsed_s'],reverse=True),
            'warning':'GUI render + successful EGL swap is software submission, not a menu/pixel or HDMI delivery guarantee. Nested spans overlap; do not sum them.'}

def watch(timeout=90):
    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    events=[]; dropped=0; status='timeout'; fd=None
    try:
        fd=os.open('/dev/kmsg',os.O_RDONLY|os.O_NONBLOCK|os.O_CLOEXEC)
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            try:
                line=os.read(fd,65536).decode(errors='replace')
            except BlockingIOError:
                select.select([fd],[],[],min(1,max(0,deadline-time.monotonic())));continue
            except OSError as exc:
                # A slow reader can lose records; do not silently call it complete.
                if exc.errno==32:
                    dropped+=1;continue
                raise
            if not line:
                break
            event=parse_record(line)
            if event:
                if len(events)<512:events.append(event)
                else:dropped+=1
                if summarize(events,boot,'pending')['kernel_to_gui_swap_s'] is not None:
                    status='software_gui_swap_observed';break
    except OSError as exc:
        status='collector_error:'+str(exc)
    finally:
        if fd is not None:os.close(fd)
    report=summarize(events,boot,status,dropped)
    report['systemd']={}
    for unit in ['systemd-modules-load.service','systemd-hwdb-update.service','e900-osd-rdma-image.service','kodi.service']:
        try:
            text=subprocess.check_output(['systemctl','show',unit,'-p','ExecMainStartTimestampMonotonic','-p','ExecMainExitTimestampMonotonic','-p','ActiveEnterTimestampMonotonic'],text=True,timeout=2)
            report['systemd'][unit]={'clock':'CLOCK_MONOTONIC usec','properties':dict(line.split('=',1) for line in text.splitlines() if '=' in line)}
        except (OSError,subprocess.SubprocessError) as exc:
            report['systemd'][unit]={'error':str(exc)}
    # Once per boot, after observation/timeout. Failure never blocks Kodi.
    for directory in [Path('/run/e900-boot-timing'),Path('/storage/.cache/e900-boot-timing')]:
        try:
            directory.mkdir(parents=True,exist_ok=True)
            tmp=directory/(boot+'.json.tmp');tmp.write_text(json.dumps(report,indent=2)+'\n');tmp.replace(directory/(boot+'.json'))
        except OSError:
            pass
    print(json.dumps({k:v for k,v in report.items() if k not in {'events','spans','systemd'}}))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,help='Offline native kmsg or timestamped dmesg text')
    args=parser.parse_args()
    if args.input:
        events=[r for line in args.input.read_text().splitlines() if (r:=parse_offline_record(line))]
        print(json.dumps(summarize(events,'offline','offline'),indent=2))
    else:
        watch()
