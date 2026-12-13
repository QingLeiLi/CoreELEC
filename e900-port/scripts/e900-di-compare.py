#!/usr/bin/env python3
"""Compare known 1080i H.264 color bars on USB with one legacy ENCP session."""
import argparse
import codecs
from contextlib import ExitStack, contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
DI = Path('/sys/module/di/parameters')
HDMI = Path('/sys/class/amhdmitx/amhdmitx0')
DISPLAY = Path('/sys/class/display/mode')
DECODER = Path('/sys/class/vdec/vdec_status')
BOOT = Path('/proc/sys/kernel/random/boot_id')
MOUNTS = Path('/proc/mounts')
UPTIME = Path('/proc/uptime')
KODI_LOG = Path('/storage/.kodi/temp/kodi.log')
USB_EVIDENCE = Path('/storage/e900-evidence')
VDIN_OPT_IN = Path('/sys/module/tvin_vdin/parameters/gxlx2_capture')
VDIN_ATTR = Path('/sys/class/vdin/vdin1/attr')


def rpc(method, **params):
    request = dict(jsonrpc='2.0', id=1, method=method, params=params)
    decode_utf8 = codecs.getincrementaldecoder('utf-8')()
    decoder = json.JSONDecoder()
    with socket.create_connection(('127.0.0.1', 9090), timeout=3) as conn:
        conn.settimeout(10)
        conn.sendall(json.dumps(request).encode() + b'\n')
        pending = ''
        received = 0
        while received < 65536:
            chunk = conn.recv(min(8192, 65536 - received))
            if not chunk:
                break
            received += len(chunk)
            pending += decode_utf8.decode(chunk)
            while pending.strip():
                pending = pending.lstrip()
                try:
                    reply, end = decoder.raw_decode(pending)
                except ValueError:
                    break
                pending = pending[end:]
                # Kodi can send player notifications before the matching reply.
                if reply.get('id') != request['id']:
                    continue
                if 'result' not in reply:
                    raise RuntimeError(f'Kodi {method}: {reply}')
                return reply['result']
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


def uptime():
    return float(UPTIME.read_text().split()[0])


def read_logs(since):
    rows = subprocess.check_output(['dmesg'], text=True, timeout=5).splitlines()
    return [line for line in rows if (match := re.match(r'\[\s*(\d+\.\d+)', line))
            and float(match[1]) >= since]


def kodi_log_mark():
    try:
        stat = KODI_LOG.stat()
        return stat.st_ino, stat.st_size
    except OSError:
        return None


def save_kodi_log(folder, mark):
    if mark is None:
        return dict(status='unavailable_at_start')
    try:
        with KODI_LOG.open('rb') as stream:
            stat = os.fstat(stream.fileno())
            if stat.st_ino != mark[0] or stat.st_size < mark[1]:
                return dict(status='rotated_or_truncated')
            stream.seek(mark[1])
            data = stream.read(512 * 1024 + 1)
        (folder/'kodi.log').write_bytes(data[:512 * 1024])
        return dict(status='partial' if len(data) > 512 * 1024 else 'saved')
    except OSError as exc:
        return dict(status='unavailable', error=str(exc))


def chain_snapshot(folder, name, debug, audit, include_tx=False):
    result = dict(start_uptime=uptime(), state=debug['state'](), kodi=debug['kodi_state']())
    if include_tx:
        result['hdmi_tx'] = audit['hdmi_snapshot'](audit['snapshot']())
    result['end_uptime'] = uptime()
    save(folder/name, result)
    return name


@contextmanager
def playback_trace(audit, folder, phase, row):
    owner = folder/(phase+'.owner.json')
    try:
        audit['arm'](folder, phase)
        yield
    finally:
        if owner.is_file() and owner.stat().st_size:
            audit['freeze'](folder, phase)
            timeline = folder/(phase+'.json')
            row['playback_trace'] = str(timeline.relative_to(folder.parent))
            row['playback_state'] = json.loads(timeline.read_text())['state']


def usb_mounts():
    mount = {line.split()[1]: line.split()[0] for line in MOUNTS.read_text().splitlines()}
    return (mount.get('/flash'), mount.get('/storage')) == ('/dev/sda1', '/dev/sda2')


def archive_usb(out):
    if not usb_mounts():
        raise RuntimeError('USB mounts changed; snapshots retained in /run')
    if USB_EVIDENCE.is_symlink():
        raise RuntimeError('USB evidence directory is a symlink')
    USB_EVIDENCE.mkdir(exist_ok=True)
    target = USB_EVIDENCE/(out.name+'.tar.gz')
    partial = target.with_suffix('.partial')
    try:
        with tarfile.open(partial, 'x:gz', compresslevel=3) as archive:
            archive.add(out, arcname=out.name)
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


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


def di_colorbar_reference(rgb, width, height):
    # The interlaced DI clip has six bars and a moving overlay.
    palette = ((255, 0, 0), (0, 255, 0), (255, 255, 0),
               (0, 0, 255), (255, 0, 255), (0, 255, 255))
    for index, expected in enumerate(palette):
        column = width * (2 * index + 1) // (2 * len(palette))
        matches = 0
        for row in (height // 8, height // 4, 3 * height // 8):
            offset = (row * width + column) * 3
            pixel = rgb[offset:offset + 3]
            if len(pixel) == 3 and all(abs(actual - value) <= 32 for actual, value in zip(pixel, expected)):
                matches += 1
        if matches < 2:
            return False
    return True


def motion_gate_evidence(row, logs, disabled):
    expected = 0 if disabled else 0x18
    windows = {}
    for name in ('submit', 'steady_submit'):
        trace = row[name]
        values = [value for batch in trace['batches'].values() for _, reg, value in batch['words']
                  if reg == 0x1701 and value & 0x120 == 0x120]
        windows[name] = dict(count=len(values), gate_bits=sorted({value & 0x18 for value in values}),
                             overflow=trace['state']['overflow'])
    live = [int(m[1], 16) for line in logs
            if (m := re.search(r'E900-DI-POST live .* active=1 ctrl=([0-9a-f]+)', line))]
    active = [value & 0x18 for value in live if value & 0x120 == 0x120]
    valid = (bool(active) and set(active) == {expected}
             and all(w['count'] and not w['overflow'] and w['gate_bits'] == [expected]
                     for w in windows.values()))
    return dict(valid=valid, expected=expected, live=sorted(set(active)),
                live_count=len(active), rdma=windows)


def fifo_snapshot(active, trial):
    dump = Path('/sys/kernel/debug/di/dumpreg').read_text()
    expected = 0x120 if trial else 0xc0
    checks = {0x1701: (0xffff, 0x117d), 0x170d: (0xffffffff, 0x81f00000),
              0x170f: (0xffff, 0x0f0f), 0x17f2: (0xffff, expected), 0x201a: (0xffff, expected)}
    registers = {}
    valid = active.read_text().strip() == ('Y' if trial else 'N')
    for reg, (mask, expected_value) in checks.items():
        values = {int(value, 16) for value in re.findall(rf'\[0x{reg:x}\]=0x([0-9a-f]+)', dump)}
        registers[hex(reg)] = [hex(value) for value in sorted(values)]
        valid = valid and {value & mask for value in values} == {expected_value}
    return dict(valid=valid, registers=registers)


def mc_evidence(logs):
    submitted, updated, post = set(), set(), set()
    live_active = 0
    for line in logs:
        if (match := re.search(r'E900-DI-MC pre stage=submit pre=(\d+) idx=(\d+) .* mode=([0-9a-f]+) req=([0-9a-f]+)', line)):
            if int(match[3], 16) and int(match[4], 16) & 3 == 3:
                submitted.add((int(match[1]), int(match[2])))
        elif (match := re.search(r'E900-DI-MC done pre=(\d+) idx=(\d+) irq=[0-9a-f]+ updated=1', line)):
            updated.add((int(match[1]), int(match[2])))
        elif (match := re.search(r'E900-DI-MC post call=\d+ pre=(\d+) idx=(\d+)', line)):
            post.add((int(match[1]), int(match[2])))
        elif (match := re.search(r'E900-DI-MC live call=\d+ ctrl=([0-9a-f]+) mv=([0-9a-f]+)', line)):
            live_active += bool(int(match[1], 16) & 3 and int(match[2], 16) & (1 << 9))
    return dict(pre_submitted=sorted(submitted), pre_updated=sorted(updated),
                post_requested=sorted(post), post_correlated=sorted(post & updated),
                post_live_active=live_active)


def run(args, out):
    submit = runpy.run_path(str(HERE/'e900-submit-trace.py'))
    env = dict(os.environ, E900_CAPTURE_FOLDER=str(out/'packets'), E900_CAPTURE_SKIP_SYNC='1')
    loopback = runpy.run_path(str(HERE/'e900-loopback.py'))['Loopback'](out, capture_env=env, reference=di_colorbar_reference)
    sparse = runpy.run_path(str(HERE/'e900-pixel-probe.py'))['collect']
    debug = runpy.run_path(str(HERE/'e900-debug.py'))
    audit = runpy.run_path(str(HERE/'e900-playback-audit.py'))
    results = dict(boot=BOOT.read_text().strip(), file=str(args.sample), phases={})
    summary = out/'result.json'
    if not usb_mounts():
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
    requested_mc = getattr(args, 'mc_trial', None)
    mc_mode_path = DI/'e900_di_mc_mode'
    mc_mode = int(mc_mode_path.read_text()) if mc_mode_path.is_file() else None
    if ((requested_mc is not None and requested_mc != mc_mode)
            or (requested_mc is None and mc_mode not in (None, 0))):
        raise RuntimeError(f'Expected explicit MC trial mode {requested_mc}, running {mc_mode}')
    results['mc_mode'] = mc_mode
    motion_trial = getattr(args, 'motion_trial', False)
    motion = DI/'e900_di_motion_read_trial'
    if motion.is_file() and motion.read_text().strip() != 'N':
        raise RuntimeError('Restore the idle motion trial switch first')
    if motion_trial and (not motion.is_file() or (DI/'post_ctrl').read_text().strip() != '0'):
        raise RuntimeError('Motion trial requires patch 0089 and post_ctrl=0')
    phases = [('before', 3, '3', 'first'), ('default', -1, '5', 'replay')]
    if motion_trial:
        phases.append(('motion_off', -1, '5', 'replay'))
    fifo_trial = getattr(args, 'fifo_trial', False)
    fifo = DI/'e900_di_fifo_trial'
    fifo_active = DI/'e900_di_fifo_trial_active'
    if any(knob.is_file() and knob.read_text().strip() != 'N' for knob in (fifo, fifo_active)):
        raise RuntimeError('Need stock FIFO state. Reboot if a prior treatment is still latched.')
    if fifo_trial:
        if not fifo.is_file() or not fifo_active.is_file() or (DI/'post_ctrl').read_text().strip() != '0':
            raise RuntimeError('FIFO trial requires patch 0090 and post_ctrl=0')
        phases.append(('fifo_vendor', -1, '5', 'replay'))
    results['motion_trial'] = motion_trial
    results['fifo_trial'] = fifo_trial
    if (mode.read_text().strip(), trace.read_text().strip(), sample.read_text().strip()) != ('-1', 'N', '0'):
        raise RuntimeError('Restore idle DI diagnostic settings first')
    if (DI/'bypass_all').read_text().strip() != '0' or (DI/'e900_di_legacy').read_text().strip() != 'Y':
        raise RuntimeError('Legacy DI must be active with bypass off')
    idle_hdmi = hdmi_state()
    if idle_hdmi['hpd'] != '1' or idle_hdmi['ready'] != '1':
        raise RuntimeError('HDMI output is unavailable')
    hdmi = None
    results.update(idle_hdmi=idle_hdmi, sample_sha256=sha256(args.sample.read_bytes()).hexdigest(),
                   alignment='same boot and playback interval; collectors are not frame-atomic')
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
            if motion_trial:
                cleanup.callback(write, motion, 'N')
            if fifo_trial:
                cleanup.callback(write, fifo, 'N')
            volume = rpc('Application.GetProperties', properties=['volume'])['volume']
            if volume != 0:
                cleanup.callback(rpc, 'Application.SetVolume', volume=volume)
            cleanup.callback(stop_owned)
            if volume != 0 and rpc('Application.SetVolume', volume=0) != 0:
                raise RuntimeError('Kodi did not confirm zero volume')
            for phase, knob, expected, life in phases:
                phase_dir = out/phase
                phase_dir.mkdir()
                row = results['phases'][phase] = dict(directory=phase_dir.name)
                since = uptime()
                log_start = kodi_log_mark()
                row['start_uptime'] = since
                row['idle_snapshot'] = chain_snapshot(phase_dir, 'idle.json', debug, audit)
                save(summary, results)
                try:
                    if phase == 'motion_off':
                        write(motion, 'Y')
                        if motion.read_text().strip() != 'Y':
                            raise RuntimeError('Motion trial switch did not take effect')
                    write(mode, knob)
                    write(trace, 'Y')
                    write(sample, 1)
                    if phase == 'fifo_vendor':
                        write(fifo, 'Y')
                        if fifo.read_text().strip() != 'Y':
                            raise RuntimeError('FIFO trial switch did not take effect')
                    print(f'{phase}: starting DI policy {expected}', flush=True)
                    trace_name = phase.replace('_', '-')
                    trace_dir = out/('playback' if phase in ('before', 'default') else f'playback-{trace_name}')
                    with playback_trace(audit, trace_dir, life, row):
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

                    def playback_hdmi():
                        current = hdmi_state()
                        if current['mode'] == '1080p50hz' and current['hpd'] == current['ready'] == '1':
                            return current
                        return None

                    active_hdmi = wait_for(playback_hdmi, 'Playback did not settle at calibrated 1080p50')
                    if hdmi is None:
                        hdmi = results['hdmi'] = active_hdmi
                    ensure_scene(hdmi, expected)
                    row['active_snapshot'] = chain_snapshot(phase_dir, 'active.json', debug, audit, include_tx=True)
                    save(summary, results)
                    if not started:
                        subprocess.run(['sh', str(HERE/'e900-start-capture.sh')],
                                       env=env, check=True, timeout=25)
                        started = True
                        cleanup.callback(stop_vdin)
                    if requested_mc is not None:
                        # Keep startup GUI pixels out of the steady ENCP pair.
                        # This delay is identical for all three MC modes.
                        row['mc_settle_seconds'] = 4
                        time.sleep(row['mc_settle_seconds'])
                        ensure_scene(hdmi, expected)
                    row['steady_uptime'] = uptime()
                    row['steady_before'] = chain_snapshot(phase_dir, 'steady-before.json', debug, audit, include_tx=True)
                    arm_submit()
                    try:
                        row['vpp_event_arm'] = debug['knob']('amvideo', 'gxlx2_stage_samples', 4)
                        time.sleep(.35)
                    finally:
                        debug['knob']('amvideo', 'gxlx2_stage_samples', 0)
                        freeze()
                    row['steady_submit'] = submit['export']()
                    if fifo_trial and phase != 'before':
                        row['fifo_before_capture'] = fifo_snapshot(fifo_active, phase == 'fifo_vendor')
                        if not row['fifo_before_capture']['valid']:
                            raise RuntimeError(f'{phase}: FIFO, POST, blend or arbitration readback mismatch')
                    row['encp'] = loopback(phase)
                    ensure_scene(hdmi, expected)
                    row['canvas_start_uptime'] = uptime()
                    row['canvas'] = debug['canvas_capture'](phase_dir)
                    row['canvas_end_uptime'] = uptime()
                    # 128 samples at 25 frames/s need more than five seconds.
                    row['vpp_candidates'] = sparse(timeout=8)
                    if row['vpp_candidates'].get('restore_pending') or row['vpp_candidates'].get('cleanup_error'):
                        raise RuntimeError('Sparse selector cleanup did not complete')
                    ensure_scene(hdmi, expected)
                    row['steady_after'] = chain_snapshot(phase_dir, 'steady-after.json', debug, audit, include_tx=True)
                    if fifo_trial and phase != 'before':
                        row['fifo_after_capture'] = fifo_snapshot(fifo_active, phase == 'fifo_vendor')
                        if not row['fifo_after_capture']['valid']:
                            raise RuntimeError(f'{phase}: FIFO state changed across ENCP capture')
                    if row['encp']['status'] != 'fresh_completed_pair':
                        raise RuntimeError(f'{phase}: {row["encp"].get("error")}')
                finally:
                    write(sample, 0)
                    write(trace, 'N')
                    row['end_uptime'] = uptime()
                    row['kodi_log'] = save_kodi_log(phase_dir, log_start)
                    try:
                        logs = read_logs(since)
                        (phase_dir/'dmesg.txt').write_text('\n'.join(logs)+'\n')
                        row['kernel_coverage'] = {
                            marker: sum(marker in line for line in logs)
                            for marker in ('E900-DI-WR', 'E900-DI-FIELD ready',
                                           'plane=nr row=', 'plane=mtn row=', 'E900-DI-PORT live',
                                           'E900-DI-LUT',
                                           'E900-DI-MIX', 'E900-DI-MC', 'e900-stage ', 'e900-snapshot ')
                        }
                        if requested_mc is not None:
                            row['mc_evidence'] = mc_evidence(logs)
                    except (OSError, subprocess.SubprocessError) as exc:
                        row['dmesg_error'] = str(exc)
                    save(summary, results)
                if requested_mc is not None:
                    frames = row['encp']['frames']
                    if phase == 'before':
                        if (len(frames) != 2 or not all(frame['colorbar_reference'] for frame in frames)
                                or len({frame['rgb_sha256'] for frame in frames}) != 2):
                            raise RuntimeError('MC trial needs two distinct weave reference frames')
                    elif requested_mc == 0:
                        if len(frames) != 2 or any(frame['rgb_max'] > 3 for frame in frames):
                            raise RuntimeError('Stock multi-field black ENCP did not reproduce')
                    else:
                        evidence = row.get('mc_evidence', {})
                        if not evidence.get('pre_submitted') or not evidence.get('pre_updated'):
                            raise RuntimeError('MC vector submit and fourth-or-later IRQ update were not observed')
                        if requested_mc == 1 and (evidence['post_requested'] or evidence['post_live_active']):
                            raise RuntimeError('MC vector post path was active in the pre-only run')
                        if requested_mc == 2 and not (evidence['post_correlated'] and evidence['post_live_active']):
                            raise RuntimeError('MC vector post needs an IRQ-correlated slot and active readback')
                if motion_trial and phase != 'before':
                    evidence = row['motion_gates'] = motion_gate_evidence(
                        row, (phase_dir/'dmesg.txt').read_text().splitlines(), phase == 'motion_off')
                    if not evidence['valid']:
                        raise RuntimeError(f'{phase}: motion gate writes or readback are incomplete or unexpected')
                    if phase == 'default' and not all(
                            frame['rgb_min'] == frame['rgb_max'] == 0 for frame in row['encp']['frames']):
                        raise RuntimeError('Default multi-field playback did not reproduce black ENCP frames')
                if fifo_trial and phase == 'before':
                    frames = row['encp']['frames']
                    if (len(frames) != 2 or not all(frame['colorbar_reference'] for frame in frames)
                            or len({frame['rgb_sha256'] for frame in frames}) != 2):
                        raise RuntimeError('Weave reference did not contain two distinct moving-colorbar frames')
                if fifo_trial and phase == 'default':
                    frames = row['encp']['frames']
                    if (len(frames) != 2 or any(frame['colorbar_reference'] for frame in frames)
                            or len({frame['rgb_sha256'] for frame in frames}) != 1):
                        raise RuntimeError('Default multi-field did not reproduce a static non-reference ENCP pair')
                if phase != phases[-1][0]:
                    stop_owned()
                    wait_for(lambda: DECODER.read_text().strip() == 'No vdec.',
                             'Decoder did not stop between playback windows')
            results['status'] = 'paired'
            results['vpp_taps_calibrated'] = False
            results['physical_hdmi_observed'] = False
    except Exception as exc:
        results.update(status='incomplete', error=str(exc))
        raise
    finally:
        if fifo_trial:
            results['fifo_restore_pending'] = fifo_active.read_text().strip() == 'Y'
        save(summary, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sample', type=lambda p: Path(p).resolve(),
                        help='Known local 1080i50 H.264 moving color-bar clip')
    trial = parser.add_mutually_exclusive_group()
    trial.add_argument('--motion-trial', action='store_true',
                       help='Add a third playback with the paired DI motion gates off')
    trial.add_argument('--fifo-trial', action='store_true',
                       help='Add a third playback with vendor IF1/IF2 FIFO depths')
    trial.add_argument('--mc-trial', type=int, choices=(0, 1, 2),
                       help='Assert the boot-latched MC mode and validate evidence for that boot')
    args = parser.parse_args()
    out = Path('/run')/f'e900-di-{time.time_ns()}'
    out.mkdir(mode=0o700)
    print(out, flush=True)
    with ExitStack() as locks:
        for name in ('e900-submit.lock', 'e900-playback.lock'):
            lock = locks.enter_context((Path('/run')/name).open('a'))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            run(args, out)
        finally:
            if (out/'result.json').is_file():
                try:
                    print(f'USB archive: {archive_usb(out)}', flush=True)
                except (OSError, RuntimeError, tarfile.TarError) as exc:
                    print(f'USB archive failed: {exc}; snapshots remain in {out}', flush=True)


if __name__ == '__main__':
    main()
