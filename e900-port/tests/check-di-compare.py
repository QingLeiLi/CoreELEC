#!/usr/bin/env python3
"""Exercise the single VDIN session and rollback around the two DI phases."""
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[1]/'scripts/e900-di-compare.py'


def exercise(positive_ok):
    run = runpy.run_path(str(SCRIPT))['run']
    g = run.__globals__
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key in ('DI', 'HDMI'):
            g[key] = root/key
            g[key].mkdir()
        for key, value in dict(DECODER='No vdec.', VDIN_OPT_IN='N', VDIN_ATTR='',
                               BOOT='boot', UPTIME='12.3 46',
                               MOUNTS='/dev/sda1 /flash vfat ro\n/dev/sda2 /storage ext4 rw\n').items():
            g[key] = root/key
            g[key].write_text(value)
        di = g['DI']
        for key, value in dict(debug_blend_mode='-1', e900_di_trace='N', e900_di_sample='0',
                               bypass_all='0', e900_di_legacy='Y').items():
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
                mode = (di/'debug_blend_mode').read_text().strip()
                events.append(f'play {mode}')
                (di/'post_blend').write_text('3' if mode == '3' else '5')
                g['DECODER'].write_text('ammvdec_h264')
                return 'OK'
            if method == 'Player.GetItem':
                return {'item': {'file': str(clip)}}
            if method == 'Player.Stop':
                if (di/'debug_blend_mode').read_text().strip() == '-1' or not positive_ok:
                    assert g['VDIN_ATTR'].read_text().strip() == 'v4l2stop'
                playing = False
                g['DECODER'].write_text('No vdec.')
                return 'OK'
            raise AssertionError(method)

        def frames(label):
            events.append(label)
            return {'status': 'fresh_completed_pair' if positive_ok else 'failed',
                    'error': None if positive_ok else 'invalid reference'}

        def start(command, **kw):
            assert command[-1].endswith('e900-start-capture.sh')
            assert kw['env']['E900_CAPTURE_FOLDER'] == str(root/'packets')
            events.append('start')

        def submit_write(name, value):
            assert name == 'scan'
            scan['status'] = 1 if value else 2

        scripts = {'e900-submit-trace.py': dict(state=lambda value: value, read=lambda _: scan,
                                                write=submit_write, export=lambda: dict(scan)),
                   'e900-loopback.py': {'Loopback': lambda *a, **kw: frames},
                   'e900-pixel-probe.py': {'collect': lambda **kw: {'status': 'collected_uncalibrated'}}}
        g.update(rpc=rpc, runpy=SimpleNamespace(run_path=lambda p: scripts[Path(p).name]),
                 subprocess=SimpleNamespace(run=start), diag_log=lambda _: ['field'],
                 hdmi_state=lambda: {'mode': '1080p50hz', 'hpd': '1', 'ready': '1'},
                 time=SimpleNamespace(monotonic=__import__('time').monotonic, sleep=lambda _: None))
        try:
            run(SimpleNamespace(sample=clip), root)
        except RuntimeError:
            assert not positive_ok
        else:
            assert positive_ok
        result = json.loads((root/'result.json').read_text())
        assert result['status'] == ('paired' if positive_ok else 'incomplete'), result
        assert events == ['play 3', 'start', 'before'] + (['play -1', 'default'] if positive_ok else [])
        assert not playing and volume == 17 and scan['status'] == 2
        assert [(di/p).read_text().strip() for p in ('debug_blend_mode','e900_di_trace','e900_di_sample')] == ['-1','N','0']


exercise(True)
exercise(False)
print('PASS: one VDIN session, both DI traces, stop on invalid calibration and runtime cleanup')
