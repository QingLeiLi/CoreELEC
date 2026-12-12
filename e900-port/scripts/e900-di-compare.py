#!/usr/bin/env python3
"""Compare known 1080i H.264 color bars on USB with one legacy ENCP session."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess
import time

HERE = Path(__file__).resolve().parent
DI = Path('/sys/module/di/parameters')
HDMI = Path('/sys/class/amhdmitx/amhdmitx0')
DISPLAY = Path('/sys/class/display/mode')
DECODER = Path('/sys/class/vdec/vdec_status')
BOOT = Path('/proc/sys/kernel/random/boot_id')
MOUNTS = Path('/proc/mounts')
UPTIME = Path('/proc/uptime')
VDIN_OPT_IN = Path('/sys/module/tvin_vdin/parameters/gxlx2_capture')
VDIN_ATTR = Path('/sys/class/vdin/vdin1/attr')


def rpc(method, **params):
    request = dict(jsonrpc='2.0', id=1, method=method, params=params)
    with socket.create_connection(('127.0.0.1', 9090), timeout=3) as conn:
        conn.sendall(json.dumps(request).encode() + b'\n')
        data = bytearray()
        while len(data) < 65536:
            chunk = conn.recv(8192)
            if not chunk:
                break
            data.extend(chunk)
            try:
                result = json.loads(data)
            except (ValueError, UnicodeError):
                continue
            if result.get('id') != 1 or 'result' not in result:
                raise RuntimeError(f'Kodi {method}: {result}')
            return result['result']
    raise RuntimeError(f'Missing Kodi response for {method}')


def wait_for(predicate, message):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(.1)
    raise RuntimeError(message)


def write(path, value):
    path.write_text(str(value) + '\n')


def save(path, document):
    partial = path.with_suffix('.partial')
    partial.write_text(json.dumps(document, indent=2) + '\n')
    partial.replace(path)


def diag_log(since):
    rows = subprocess.check_output(['dmesg'], text=True).splitlines()
    return [line for line in rows if 'E900-DI' in line
            and (match := re.match(r'\[\s*(\d+\.\d+)', line))
            and float(match[1]) >= since]


def hdmi_state():
    fields = dict(line.split(': ', 1) for line in (HDMI/'config').read_text().splitlines()
                  if ': ' in line)
    return dict(mode=DISPLAY.read_text().strip(), hpd=(HDMI/'hpd_state').read_text().strip(),
                ready=(HDMI/'ready').read_text().strip(), depth=fields.get('Colour depth'),
                space=fields.get('Colourspace'), eotf=fields.get('EOTF'))


def ensure_scene(hdmi, expected):
    if hdmi_state() != hdmi:
        raise RuntimeError('HDMI configuration changed during comparison')
    if 'ammvdec_h264' not in DECODER.read_text() or (DI/'post_blend').read_text().strip() != expected:
        raise RuntimeError(f'No active H.264 in expected DI policy {expected}')
    players = rpc('Player.GetActivePlayers')
    if len(players) != 1 or players[0]['type'] != 'video':
        raise RuntimeError('Expected one active video')
    window = rpc('GUI.GetProperties', properties=['currentwindow'])['currentwindow']['id']
    if window != 12005:
        raise RuntimeError(f'Unexpected Kodi window during playback: {window}')


def run(args, out):
    submit = runpy.run_path(str(HERE/'e900-submit-trace.py'))
    env = dict(os.environ, E900_CAPTURE_FOLDER=str(out/'packets'), E900_CAPTURE_SKIP_SYNC='1')
    loopback = runpy.run_path(str(HERE/'e900-loopback.py'))['Loopback'](out, capture_env=env)
    sparse = runpy.run_path(str(HERE/'e900-pixel-probe.py'))['collect']
    results = dict(boot=BOOT.read_text().strip(), file=str(args.sample), phases={})
    summary = out/'result.json'
    mount = {line.split()[1]: line.split()[0] for line in MOUNTS.read_text().splitlines()}
    if (mount.get('/flash'), mount.get('/storage')) != ('/dev/sda1', '/dev/sda2'):
        raise RuntimeError('Expected /flash and /storage on the USB test disk')
    if not VDIN_OPT_IN.is_file() or VDIN_OPT_IN.read_text().strip() not in ('N', '0'):
        raise RuntimeError('Need the diagnostic VDIN build and a fresh, unused VDIN boot')
    if not args.sample.is_file() or rpc('Player.GetActivePlayers'):
        raise RuntimeError('Need a local color-bar sample and idle Kodi')
    if rpc('GUI.GetProperties', properties=['currentwindow'])['currentwindow']['id'] != 10000:
        raise RuntimeError('Clear modal windows and return to Kodi home')
    mode = DI/'debug_blend_mode'
    trace = DI/'e900_di_trace'
    sample = DI/'e900_di_sample'
    if (mode.read_text().strip(), trace.read_text().strip(), sample.read_text().strip()) != ('-1', 'N', '0'):
        raise RuntimeError('Restore idle DI diagnostic settings first')
    if (DI/'bypass_all').read_text().strip() != '0' or (DI/'e900_di_legacy').read_text().strip() != 'Y':
        raise RuntimeError('Legacy DI must be active with bypass off')
    hdmi = hdmi_state()
    if hdmi['mode'] != '1080p50hz' or hdmi['hpd'] != '1' or hdmi['ready'] != '1':
        raise RuntimeError('Use the calibrated 1080p50 HDMI configuration')
    results['hdmi'] = hdmi
    started = False

    def stop_owned():
        for player in rpc('Player.GetActivePlayers'):
            item = rpc('Player.GetItem', playerid=player['playerid'], properties=['file'])
            if item['item'].get('file') == str(args.sample):
                rpc('Player.Stop', playerid=player['playerid'])

    def stop_vdin():
        write(VDIN_ATTR, 'v4l2stop')

    def freeze():
        submit['write']('scan', 0)

    def arm_submit():
        if submit['state'](submit['read']('scan'))['status'] == 1:
            raise RuntimeError('Another RDMA trace is active')
        submit['write']('scan', 1)

    try:
        with ExitStack() as cleanup:
            cleanup.callback(write, mode, -1)
            cleanup.callback(write, trace, 'N')
            cleanup.callback(write, sample, 0)
            volume = rpc('Application.GetProperties', properties=['volume'])['volume']
            cleanup.callback(rpc, 'Application.SetVolume', volume=volume)
            cleanup.callback(stop_owned)
            rpc('Application.SetVolume', volume=0)
            for phase, knob, expected in (('before', 3, '3'), ('default', -1, '5')):
                row = results['phases'][phase] = {}
                since = float(UPTIME.read_text().split()[0])
                row['start_uptime'] = since
                save(summary, results)
                try:
                    write(mode, knob)
                    write(trace, 'Y')
                    write(sample, 1)
                    print(f'{phase}: starting DI policy {expected}', flush=True)
                    arm_submit()
                    try:
                        rpc('Player.Open', item={'file': str(args.sample)}, options={'resume': False})
                        def ready():
                            return ('ammvdec_h264' in DECODER.read_text()
                                    and (DI/'post_blend').read_text().strip() == expected)
                        wait_for(ready, f'DI policy {expected} did not become active')
                        time.sleep(.35)
                    finally:
                        freeze()
                    row['submit'] = submit['export']()
                    row['decoder'] = DECODER.read_text()
                    ensure_scene(hdmi, expected)
                    if not started:
                        subprocess.run(['sh', str(HERE/'e900-start-capture.sh')],
                                       env=env, check=True, timeout=25)
                        started = True
                        cleanup.callback(stop_vdin)
                    row['steady_uptime'] = float(UPTIME.read_text().split()[0])
                    arm_submit()
                    try:
                        time.sleep(.35)
                    finally:
                        freeze()
                    row['steady_submit'] = submit['export']()
                    row['encp'] = loopback(phase)
                    ensure_scene(hdmi, expected)
                    row['vpp_candidates'] = sparse(timeout=5)
                    if row['vpp_candidates'].get('restore_pending') or row['vpp_candidates'].get('cleanup_error'):
                        raise RuntimeError('Sparse selector cleanup did not complete')
                    ensure_scene(hdmi, expected)
                    if row['encp']['status'] != 'fresh_completed_pair':
                        raise RuntimeError(f'{phase}: {row["encp"].get("error")}')
                finally:
                    write(sample, 0)
                    write(trace, 'N')
                    row['logs'] = diag_log(since)
                    save(summary, results)
                if phase == 'before':
                    # Keep a single VDIN session across the two playback windows.
                    stop_owned()
                    wait_for(lambda: DECODER.read_text().strip() == 'No vdec.',
                             'First decoder did not stop')
            results['status'] = 'paired'
            results['vpp_taps_calibrated'] = False
            results['physical_hdmi_observed'] = False
    except Exception as exc:
        results.update(status='incomplete', error=str(exc))
        raise
    finally:
        save(summary, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sample', type=lambda p: Path(p).resolve(),
                        help='Known local 1080i50 H.264 moving color-bar clip')
    args = parser.parse_args()
    out = Path('/run')/f'e900-di-{time.time_ns()}'
    out.mkdir(mode=0o700)
    print(out, flush=True)
    with open('/run/e900-submit.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args, out)


if __name__ == '__main__':
    main()
