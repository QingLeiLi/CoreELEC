#!/usr/bin/env python3
"""Exercise the single VDIN session and rollback around the two DI phases."""
import json
from pathlib import Path
import runpy
import tempfile
import tarfile
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[1]/'scripts/e900-di-compare.py'


def exercise(positive_ok, motion_trial=False, fifo_trial=False):
    run = runpy.run_path(str(SCRIPT))['run']
    g = run.__globals__
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key in ('DI', 'HDMI'):
            g[key] = root/key
            g[key].mkdir()
        for key, value in dict(DECODER='No vdec.', VDIN_OPT_IN='N', VDIN_ATTR='',
                               BOOT='boot', UPTIME='12.3 46', KODI_LOG='idle\n',
                               MOUNTS='/dev/sda1 /flash vfat ro\n/dev/sda2 /storage ext4 rw\n').items():
            g[key] = root/key
            g[key].write_text(value)
        di = g['DI']
        for key, value in dict(debug_blend_mode='-1', e900_di_trace='N', e900_di_sample='0',
                               bypass_all='0', e900_di_legacy='Y', e900_di_motion_read_trial='N',
                               post_ctrl='0', e900_di_fifo_trial='N', e900_di_fifo_trial_active='N').items():
            (di/key).write_text(value)
        clip = root/'sample.ts'
        clip.touch()
        events, scan = [], {'status': 0}
        playing, volume = False, 17

        def rpc(method, **kw):
            nonlocal playing, volume
            if method == 'Player.GetActivePlayers':
                return [{'type': 'video', 'playerid': 1}] if playing else []
            if method == 'GUI.GetProperties':
                return {'currentwindow': {'id': 12005 if playing else 10000}}
            if method == 'Application.GetProperties':
                return {'volume': volume}
            if method == 'Application.SetVolume':
                volume = kw['volume']
                return volume
            if method == 'Player.Open':
                assert not playing and volume == 0 and scan['status'] == 1
                assert (di/'e900_di_sample').read_text().strip() == '1'
                playing = True
                with g['KODI_LOG'].open('a') as stream:
                    stream.write('test sample opened\n')
                mode = (di/'debug_blend_mode').read_text().strip()
                trial = motion_trial and events.count('play -1') == 1
                assert (di/'e900_di_motion_read_trial').read_text().strip() == ('Y' if trial else 'N')
                fifo_on = fifo_trial and events.count('play -1') == 1
                assert (di/'e900_di_fifo_trial').read_text().strip() == ('Y' if fifo_on else 'N')
                (di/'e900_di_fifo_trial_active').write_text('Y' if fifo_on else 'N')
                events.append(f'play {mode}')
                (di/'post_blend').write_text('3' if mode == '3' else '5')
                g['DECODER'].write_text('ammvdec_h264')
                return 'OK'
            if method == 'Player.GetItem':
                return {'item': {'file': str(clip)}}
            if method == 'Player.Stop':
                final_phase = 'motion_off' if motion_trial else 'fifo_vendor' if fifo_trial else 'default'
                if events[-1] == final_phase or not positive_ok:
                    assert g['VDIN_ATTR'].read_text().strip() == 'v4l2stop'
                playing = False
                g['DECODER'].write_text('No vdec.')
                return 'OK'
            raise AssertionError(method)

        def frames(label):
            events.append(label)
            if label == 'before':
                payloads = [dict(rgb_min=0, rgb_max=255, colorbar_reference=True, rgb_sha256=str(i))
                            for i in range(2)]
            else:
                payloads = [dict(rgb_min=0, rgb_max=173 if fifo_trial else 0,
                                 colorbar_reference=False, rgb_sha256='static')] * 2
            return {'status': 'fresh_completed_pair' if positive_ok else 'failed',
                    'error': None if positive_ok else 'invalid reference', 'frames': payloads}

        def start(command, **kw):
            assert command[-1].endswith('e900-start-capture.sh')
            assert kw['env']['E900_CAPTURE_FOLDER'] == str(root/'packets')
            events.append('start')

        def submit_write(name, value):
            assert name == 'scan'
            scan['status'] = 1 if value else 2

        def life_arm(folder, phase):
            folder.mkdir(exist_ok=True)
            (folder/(phase+'.owner.json')).write_text('{}')
            events.append(f'arm {phase}')

        def life_freeze(folder, phase):
            (folder/(phase+'.json')).write_text('{"records": [], "state": {"overflow": 0}}')
            events.append(f'freeze {phase}')

        def sparse(timeout):
            assert timeout > 128 / 25
            return {'status': 'collected_uncalibrated'}

        def capture_control():
            return 0x20081165 if (di/'e900_di_motion_read_trial').read_text().strip() == 'Y' else 0x2008117d

        def submit_export():
            return dict(state={'overflow': 0}, batches={'1': {'words': [[0, 0x1701, capture_control()]]}})

        scripts = {'e900-submit-trace.py': dict(state=lambda value: value, read=lambda _: scan,
                                                write=submit_write, export=submit_export),
                   'e900-loopback.py': {'Loopback': lambda *a, **kw: frames},
                   'e900-pixel-probe.py': {'collect': sparse},
                   'e900-debug.py': dict(state=lambda: {'decoder': 'stub'}, kodi_state=lambda: {},
                                         knob=lambda *a: {'status': 'ok'},
                                         canvas_capture=lambda _: {'status': 'ok'}),
                   'e900-playback-audit.py': dict(arm=life_arm, freeze=life_freeze, snapshot=lambda: {},
                                                  hdmi_snapshot=lambda _: {'status': 'collected_status_only'})}
        def fifo_snapshot(active, trial):
            assert playing and (active.read_text().strip() == 'Y') == trial
            return dict(valid=True)

        g.update(rpc=rpc, fifo_snapshot=fifo_snapshot, runpy=SimpleNamespace(run_path=lambda p: scripts[Path(p).name]),
                 subprocess=SimpleNamespace(run=start), read_logs=lambda _: [
                     'E900-DI-FIELD fake', f'E900-DI-POST live call=2 route=00050000 active=1 ctrl={capture_control():08x}'],
                 hdmi_state=lambda: {'mode': '1080p50hz' if playing else '1080p60hz', 'hpd': '1', 'ready': '1'},
                 time=SimpleNamespace(monotonic=__import__('time').monotonic, sleep=lambda _: None))
        try:
            run(SimpleNamespace(sample=clip, motion_trial=motion_trial, fifo_trial=fifo_trial), root)
        except RuntimeError:
            assert not positive_ok
        else:
            assert positive_ok
        result = json.loads((root/'result.json').read_text())
        assert result['status'] == ('paired' if positive_ok else 'incomplete'), result
        assert result['idle_hdmi']['mode'] == '1080p60hz' and result['hdmi']['mode'] == '1080p50hz'
        assert events == ['arm first', 'play 3', 'freeze first', 'start', 'before'] + (
            ['arm replay', 'play -1', 'freeze replay', 'default'] if positive_ok else []) + (
            ['arm replay', 'play -1', 'freeze replay', 'motion_off'] if positive_ok and motion_trial else []) + (
            ['arm replay', 'play -1', 'freeze replay', 'fifo_vendor'] if positive_ok and fifo_trial else [])
        if motion_trial and positive_ok:
            assert result['phases']['default']['motion_gates']['expected'] == 0x18
            assert result['phases']['motion_off']['motion_gates']['valid']
        if fifo_trial and positive_ok:
            assert result['phases']['fifo_vendor']['fifo_before_capture']['valid']
            assert result['phases']['fifo_vendor']['fifo_after_capture']['valid']
            assert result['fifo_restore_pending']
        assert (di/'e900_di_motion_read_trial').read_text().strip() == 'N'
        assert (di/'e900_di_fifo_trial').read_text().strip() == 'N'
        phase = root/'before'
        assert (phase/'idle.json').is_file() and (phase/'steady-before.json').is_file()
        assert json.loads((phase/'steady-after.json').read_text())['hdmi_tx']['status'] == 'collected_status_only'
        assert 'test sample opened' in (phase/'kodi.log').read_text()
        assert 'E900-DI-FIELD' in (phase/'dmesg.txt').read_text()
        assert not playing and volume == 17 and scan['status'] == 2
        assert [(di/p).read_text().strip() for p in ('debug_blend_mode','e900_di_trace','e900_di_sample')] == ['-1','N','0']


mc_evidence = runpy.run_path(str(SCRIPT))['mc_evidence']
submit = 'E900-DI-MC pre stage=submit pre=9 idx=2 cont=5 mode=1bfff7ff req=00000003'
done = 'E900-DI-MC done pre=9 idx=2 irq=00000003 updated=1'
post = 'E900-DI-MC post call=8 pre=9 idx=2 canvas=2a mv=1234000'
live = 'E900-DI-MC live call=9 ctrl=00000402 mv=0031022a'
result = mc_evidence([submit, done, post, live])
assert result['pre_submitted'] == result['pre_updated'] == result['post_correlated'] == [(9, 2)]
assert result['post_live_active'] == 1
result = mc_evidence([submit.replace('00000003', '00000001'),
                      done.replace('updated=1', 'updated=0'),
                      post.replace('idx=2', 'idx=3'),
                      live.replace('0031022a', '0031002a')])
assert not (result['pre_submitted'] or result['pre_updated'] or
            result['post_correlated'] or result['post_live_active'])
assert not mc_evidence([done, post.replace('idx=2', 'idx=3')])['post_correlated']

class KodiStream:
    def __init__(self):
        data = ('{"jsonrpc":"2.0","method":"Player.OnStop","params":{"title":"彩条"}}\n'
                '{"jsonrpc":"2.0","id":1,"result":"OK"}').encode()
        split = data.index('彩'.encode()) + 1
        self.chunks = iter((data[:split], data[split:-3], data[-3:]))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def settimeout(self, timeout):
        assert timeout > 0

    def sendall(self, data):
        assert json.loads(data)['method'] == 'Player.Open'

    def recv(self, count):
        return next(self.chunks, b'')


rpc = runpy.run_path(str(SCRIPT))['rpc']
rpc.__globals__['socket'] = SimpleNamespace(create_connection=lambda *args, **kw: KodiStream())
assert rpc('Player.Open', item={'file': 'test.ts'}) == 'OK'

reference = runpy.run_path(str(SCRIPT))['di_colorbar_reference']
bars = bytes((255, 0, 0, 0, 255, 0, 255, 255, 0, 0, 0, 255, 255, 0, 255, 0, 255, 255))
assert reference(bars * 8, 6, 8)
assert not reference(bytes(len(bars) * 8), 6, 8)
exercise(True)
exercise(False)
exercise(True, motion_trial=True)
exercise(True, fifo_trial=True)
fifo_snapshot = runpy.run_path(str(SCRIPT))['fifo_snapshot']
fifo_active = SimpleNamespace(read_text=lambda: 'Y\n')
dump = ('[0x1701]=0x2008117d\n[0x1701]=0x0008117d\n'
        '[0x170d]=0x81f00000\n[0x170f]=0x82000f0f\n'
        '[0x17f2]=0x015f0120\n[0x201a]=0x015f0120\n')
fifo_snapshot.__globals__['Path'] = lambda _: SimpleNamespace(read_text=lambda: dump)
assert fifo_snapshot(fifo_active, True)['valid']
assert not fifo_snapshot(fifo_active, False)['valid']
dump = dump.replace('[0x201a]=0x015f0120', '[0x201a]=0x015f00c0')
assert not fifo_snapshot(fifo_active, True)['valid']
dump = dump.replace('[0x201a]=0x015f00c0', '')
assert not fifo_snapshot(fifo_active, True)['valid']
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    run = runpy.run_path(str(SCRIPT))['run']
    g = run.__globals__
    g['MOUNTS'] = root/'mounts'
    g['USB_EVIDENCE'] = root/'evidence'
    out = root/'run'
    out.mkdir()
    (out/'snapshot.json').write_text('{}')
    g['MOUNTS'].write_text('/dev/sda1 /flash vfat ro\n/dev/sda2 /storage ext4 rw\n')
    archive = g['archive_usb'](out)
    with tarfile.open(archive, 'r:gz') as bundle:
        assert bundle.extractfile('run/snapshot.json').read() == b'{}'
    g['MOUNTS'].write_text('/dev/mmcblk0p1 /flash vfat ro\n/dev/mmcblk0p2 /storage ext4 rw\n')
    try:
        g['archive_usb'](out)
    except RuntimeError:
        pass
    else:
        raise AssertionError('Allowed an eMMC archive')
print('PASS: one VDIN session, per-phase chain snapshots, USB archive guard and runtime cleanup')
