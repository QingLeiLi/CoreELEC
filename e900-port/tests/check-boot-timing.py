#!/usr/bin/env python3
"""Pinned boot hooks, real Kodi swap/once state, timing reports and cache scopes."""
from pathlib import Path
import hashlib, importlib.util, json, os, re, shutil, subprocess, tempfile
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
R=Path(os.environ.get('E900_CE_REFERENCE',P.parent))
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
policy=load('timing_policy',P/'scripts/boot-timing-policy.py')
collector=load('timing_collector',P/'scripts/e900-boot-timing.py')
installer=load('timing_installer',P/'scripts/install-patches.py')
def function(s,name):
    a=s.index(name+'(');a=s.rfind('\n',0,a)+1;b=s.index('{',a);i=b+1;d=1
    while d:
        d+=(s[i]=='{')-(s[i]=='}');i+=1
    return s[a:i]
# CI's reference worktree has already run build.sh prepare. Its managed
# scripts contain timing blocks, so it cannot serve as the pristine oracle.
# Read immutable blobs from the pinned CE commit, independently of the stripper.
originals = {}
for path in (*policy.PATHS, policy.KODI_RECIPE):
    data = subprocess.check_output(['git', '-C', str(R), 'show',
                                    installer.PINS['coreelec'] + ':' + path])
    expected = policy.BASE_HASHES[path] if path in policy.PATHS else policy.KODI_RECIPE_SHA256
    assert hashlib.sha256(data).hexdigest() == expected, 'Unpinned original blob: ' + path
    originals[path] = data.decode()

with tempfile.TemporaryDirectory(prefix='e900-boot-timing-') as tmp:
    root=Path(tmp);repo=root/'repo';repo.mkdir()
    for path in (*policy.PATHS,policy.KODI_RECIPE):
        f=repo/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((R/path).read_bytes())
    fixes=policy.plan(P,repo,True,None)
    for path,content,_ in fixes:
        f=repo/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(content)
        if path in policy.PATHS:
            subprocess.run(['sh','-n',str(f)],check=True)
            stripped=re.sub(r'^# E900_BT_BEGIN\n.*?^# E900_BT_END\n','',content,flags=re.M|re.S)
            assert stripped==originals[path], 'Altered original boot commands: ' + path
    assert fixes==policy.plan(P,repo,True,[f[2] for f in fixes])
    display_wait = (repo/policy.PATHS[2]).read_text()
    for name, enabled, hpd, ready, user_cap, late_cap, expected in (
        ('default', False, '0', '0', False, None, 61),
        ('headless', True, '0', '0\r\n', False, None, 2),
        ('connected', True, '1', '0', False, 4, 4),
        ('ready-with-low-hpd', True, '0', '1', False, 4, 4),
        ('unknown-hpd', True, None, '0', False, 4, 4),
        ('user-override', True, '0', '0', True, None, 0),
    ):
        case = root/name
        case.mkdir()
        (case/'cap').touch()
        if enabled:
            (case/'headless').touch()
        if hpd is not None:
            (case/'hpd').write_text(hpd)
        (case/'ready').write_text(ready)
        if user_cap:
            (case/'disp_cap').write_text('1080p50hz\n')
        substitutions = {
            '/storage/.kodi/userdata': str(case),
            '/sys/class/amhdmitx/amhdmitx0/disp_cap': str(case/'cap'),
            '/sys/class/amhdmitx/amhdmitx0/hpd_state': str(case/'hpd'),
            '/sys/class/amhdmitx/amhdmitx0/ready': str(case/'ready'),
            '/run/e900-fast-headless-kodi': str(case/'headless'),
            '/run/disp_add': str(case/'fallback'),
            '/dev/kmsg': str(case/'kmsg'),
        }
        source = display_wait
        for before, after in substitutions.items():
            source = source.replace(before, after)
        fake_sleep = f'    printf s >> "{case/"waits"}"\n'
        if late_cap is not None:
            fake_sleep += f'    [ "$TIMEWAITED" -ne {late_cap-1} ] || printf "1080p50hz\\n" > "$SYSTEMDISPCAP"\n'
        if name == 'connected':
            # HPD asserts during the initial grace period, before the branch may short-circuit.
            (case/'hpd').write_text('0')
            fake_sleep += f'    [ "$TIMEWAITED" -ne 0 ] || printf 1 > "{case/"hpd"}"\n'
        source = source.replace('    sleep "$WAIT"\n', fake_sleep)
        result = subprocess.run(['sh', '-c', source], capture_output=True, text=True, check=True)
        waits = case/'waits'
        assert (len(waits.read_text()) if waits.exists() else 0) == expected, (name, result.stdout)
        assert ('Proceeding with explicit headless' in result.stdout) == (name == 'headless'), name
        assert (case/'fallback').exists() == (name in ('headless', 'default')), name

    # Exercise both supported reference states even when a developer runs this
    # against an untouched checkout: CI starts from already-managed scripts.
    managed = {path:content for path,content,_ in fixes}
    for mode in ['pristine', 'prepared']:
        reference = root/mode
        for path, original in originals.items():
            f = reference/path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(managed.get(path, original) if mode == 'prepared' else original)
        result = policy.plan(P,reference,True,None)
        assert result == fixes, 'Reference-state dependent instrumentation: ' + mode
        for path,content,_ in result:
            if path in policy.PATHS:
                stripped = re.sub(r'^# E900_BT_BEGIN\n.*?^# E900_BT_END\n', '', content,
                                  flags=re.M|re.S)
                assert stripped == originals[path], 'Changed pinned commands: ' + mode + ':' + path
    f=repo/policy.PATHS[0];f.write_text(f.read_text()+'# local edit\n')
    try:policy.plan(P,repo,True,[f[2] for f in fixes])
    except RuntimeError as e:assert 'Locally edited' in str(e)
    else:raise AssertionError('Clobbered a local edit')
    # Execute the real shell marker; logging must preserve the wrapped status.
    for filename,text in [('cmdline','e900_boot_timing=0'),('uptime','12.34 4.00\n'),('kmsg','untouched')]:
        (root/filename).write_text(text)
    common=policy.COMMON.replace('/proc/cmdline',str(root/'cmdline')).replace('/proc/uptime',str(root/'uptime')).replace('/dev/kmsg',str(root/'kmsg'))
    shell=root/'common.sh';shell.write_text(common+'\ne900_bt_mark test.end 7\nexit $?\n')
    assert subprocess.run(['sh',str(shell)]).returncode==7
    assert (root/'kmsg').read_text()=='untouched'
    (root/'cmdline').write_text('e900_boot_timing=1')
    assert subprocess.run(['sh',str(shell)]).returncode==7
    assert 'stage=test.end uptime=12.34 rc=7' in (root/'kmsg').read_text()
    # Apply the relevant pinned CE Kodi patches before our patch.
    kodi=root/'kodi';kodi.mkdir();subprocess.run(['git','init','-q',str(kodi)],check=True)
    for row in json.loads((P/'tests/kodi-boot-fixtures.json').read_text()):
        data=(A/'sources'/row['path'].replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
        f=kodi/row['path'];f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
    includes=['--include=xbmc/utils/EGLUtils.cpp','--include=xbmc/application/Application.cpp']
    for patch in sorted((R/'projects/Amlogic-ce/packages/mediacenter/kodi/patches').glob('*.patch')) + sorted((R/'projects/Amlogic-ce/patches/kodi').glob('*.patch')):
        subprocess.run(['git','-C',str(kodi),'apply',*includes,str(patch)],check=True,stderr=subprocess.PIPE)
    subprocess.run(['git','-C',str(kodi),'apply',str(P/'patches/kodi/0001-e900-boot-timing.patch')],check=True)
    actual=(kodi/'xbmc/windowing/amlogic/WinSystemAmlogicGLESContext.cpp').read_text()
    assert 'm_pGLContext.TrySwapBuffers();' in function(actual,'CWinSystemAmlogicGLESContext::PresentRenderImpl')
    header=(kodi/'xbmc/utils/E900BootTiming.h').read_text()
    # Syntax-check the complete production header too, including its writer.
    # macOS lacks CLOCK_BOOTTIME: alias only for this host syntax check.
    import sys
    full=root/'full.cpp';full.write_text('#include "'+str(kodi/'xbmc/utils/E900BootTiming.h')+'"\nint main(){return 0;}\n')
    flags=['-DCLOCK_BOOTTIME=CLOCK_MONOTONIC'] if sys.platform=='darwin' else []
    subprocess.run([shutil.which('clang++') or 'c++','-std=c++17','-Wall','-Wextra','-Werror',*flags,'-fsyntax-only',str(full)],check=True)
    # Replace only OS-dependent writer/enable check; run real once/GUI state.
    for name in ['E900BootTimingEnabled','E900BootMark']:
        header=header.replace(function(header,name),'')
    header=header.replace('#pragma once','#pragma once\n#include <string>\n#include <vector>\nextern std::vector<std::string> marks;\ninline void E900BootMark(const char* stage){marks.emplace_back(stage);}')
    (root/'hook.h').write_text(header)
    swap=function((kodi/'xbmc/utils/EGLUtils.cpp').read_text(),'CEGLContextUtils::TrySwapBuffers')
    prefix='''#include "hook.h"
#include <cassert>
std::vector<std::string> marks;
#define EGL_NO_DISPLAY 0
#define EGL_NO_SURFACE 0
#define EGL_TRUE 1
static int swaps, result=1;
int eglSwapBuffers(int,int){++swaps;return result;}
struct CEGLContextUtils {int m_eglDisplay=1,m_eglSurface=1;bool TrySwapBuffers();};
extern void gui();
'''
    test=r'''
int main(int argc,char** argv){
 assert(argc==2);CEGLContextUtils c;
 if(argv[1][0]=='a'){
  c.m_eglSurface=0;assert(!c.TrySwapBuffers()&&swaps==0&&marks.empty());c.m_eglSurface=1;
  result=0;assert(!c.TrySwapBuffers()&&swaps==1&&marks.empty());result=1;
  assert(c.TrySwapBuffers()&&marks.size()==1&&marks[0]=="kodi.first_egl_swap");
  gui();assert(marks.size()==2&&marks[1]=="kodi.gui_render_returned");
  assert(c.TrySwapBuffers()&&marks.size()==3&&marks[2]=="kodi.first_gui_egl_swap");
 }else{
  gui();result=0;assert(!c.TrySwapBuffers()&&marks.size()==1);result=1;
  assert(c.TrySwapBuffers()&&marks.size()==3&&marks[1]=="kodi.first_egl_swap"&&marks[2]=="kodi.first_gui_egl_swap");
 }
 for(int i=0;i<30;i++){gui();assert(c.TrySwapBuffers());}assert(marks.size()==3);
 return 0;
}
'''
    (root/'swap.cpp').write_text(prefix+swap+test)
    (root/'gui.cpp').write_text('#include "hook.h"\nvoid gui(){E900BootGuiSubmitted();}\n')
    subprocess.run([shutil.which('clang++') or 'c++','-std=c++17','-Wall','-Wextra','-Werror',str(root/'swap.cpp'),str(root/'gui.cpp'),'-o',str(root/'swap')],check=True)
    for case in ['a','b']:subprocess.run([str(root/'swap'),case],check=True)
    # Boot origin, rc, unmatched spans and same-process GUI qualification.
    raw=['6,1,1000000,-;e900-boot: stage=init.mount_flash.begin uptime=1.0 rc=0',
         '6,2,1250000,-;e900-boot: stage=init.mount_flash.end uptime=1.25 rc=7',
         '6,3,2000000,-;e900-boot: stage=init.mount_storage.begin uptime=2.0 rc=0',
         '6,4,10000000,-;e900-boot: stage=kodi.gui_render_returned boottime_ns=10000000000 pid=20 rc=0',
         '6,5,11000000,-;e900-boot: stage=kodi.first_gui_egl_swap boottime_ns=11000000000 pid=21 rc=0']
    events=[collector.parse_record(x) for x in raw];r=collector.summarize(events,'test','timeout')
    assert r['kernel_to_gui_swap_s'] is None and r['soc_power_on_to_visible_pixels_s'] is None
    assert r['spans']==[{'stage':'init.mount_flash','begin_s':1.0,'elapsed_s':0.25,'rc':7}]
    assert r['unclosed_spans']==['init.mount_storage']
    events.append(collector.parse_record(raw[-1].replace('pid=21','pid=20')))
    r=collector.summarize(events,'test','done');assert r['kernel_to_gui_swap_s']==11
    assert collector.parse_record('garbage') is None
    native=collector.parse_record('6,1,3,-;Booting Linux on physical CPU 0x0')
    assert native['stage']=='linux.first_printk' and 'boottime_s' not in native
    assert collector.summarize([native],'test','pending')['kernel_to_gui_swap_s'] is None
    mute=collector.parse_offline_record('[    0.535954@2]- hdmitx: hw: avmute set to 1')
    assert mute['stage']=='hdmi.avmute_request' and mute['kernel_printk_s']==0.535954
    assert mute['sequence'] is None and 'boottime_s' not in mute
    assert mute['action']=='clear'
    assert collector.parse_record('6,2,535955,-;hdmitx: hw: avmute set to 2')['action']=='set'
    assert collector.parse_record('6,3,535956,-;hdmitx: hw: avmute set to 0')['action']=='off'
    bl=collector.parse_offline_record('[    0.535908@2]- hdmitx: hw: alread display in uboot 0x1f')
    assert bl['stage']=='hdmi.bl_output_detected'
    plugin=collector.parse_offline_record('[    1.142264@0]- hdmitx: system: plugin')
    assert plugin['stage']=='hdmi.hpd_plugin_worker' and plugin['kernel_printk_s']==1.142264
    plugout=collector.parse_record('6,24,1845068368,-;hdmitx: system: plugout')
    assert plugout['stage']=='hdmi.hpd_plugout_worker' and plugout['sequence']==24
    assert collector.parse_record('6,24,1845068368,-;hdmitx: system: plugin ignored') is None
    handoff=collector.parse_offline_record('[    1.287000@0]- hdmitx: system: e900 BL33 HDMI handoff: keeping VIC 31 PHY')
    assert handoff['stage']=='hdmi.bl33_link_kept' and handoff['kernel_printk_s']==1.287
    for detail, stage in (
        ('candidate: armed=0 hpd=0 ready=0 vic=0 hdmi=-1 drm=0', 'hdmi.bl33_candidate'),
        ('cancel: HPD falling irq=6', 'hdmi.bl33_cancel'),
        ('fallback: hpd_gpio=0', 'hdmi.bl33_fallback'),
        ('format: hw_cs=0 hw_depth_code=4 target_cd=5 match=0', 'hdmi.bl33_format'),
    ):
        msg = f'hdmitx: system: e900 BL33 HDMI {detail}'
        event = collector.parse_offline_record(f'[    1.000000@0]- {msg}')
        assert event['stage'] == stage and event['message'] == msg
    result = collector.parse_offline_record(
        '[    1.020000@0]- hdmitx: system: e900 HDMI plugin result: rc=0 ready=1 vic=31 encp=1')
    assert result['stage'] == 'hdmi.plugin_result' and 'encp=1' in result['message']
    for message, stage in [
        ('hdmitx_get_isaformat:0x0', 'hdmi.output_probe_isa_format'),
        ('P_HHI_HDMI_CLK_CNTL :0x100', 'hdmi.output_probe_clock'),
        ('P_HHI_HDMI_PLL_CNTL :0xc000027b', 'hdmi.output_probe_pll'),
    ]:
        event=collector.parse_offline_record('[    0.522494@3]- hdmitx: hw: '+message)
        assert event['stage']==stage and event['message'].endswith(message)
    mode=collector.parse_offline_record('6,25,1287144,-;hdmitx: system: get current mode: 1080p60hz')
    assert mode['stage']=='hdmi.mode_request' and mode['sequence']==25
    assert collector.parse_offline_record('[    1.287144@0]- switch to normal input') is None
    old=dict(pins=installer.PINS,profile='decoder',patches=[],host_codegen=installer.HOST_CODEGEN)
    new=dict(old,boot_timing=[fix[2] for fix in fixes])
    assert installer.invalidated_packages(old,new)==['busybox','kodi','linux','media_modules-aml']
    assert installer.invalidated_packages(new,dict(new))==[]
print('PASS: immutable pinned baselines work with pristine/prepared references; shell hooks preserve commands/status and off switch; real Kodi EGL path + cross-TU once state; reports reject mixed PIDs; initramfs/Kodi invalidate selectively')
print('PENDING: ARM/Kodi build, boot instrumentation on device, physical HDMI first visible pixel and pre-Linux stage timing')
