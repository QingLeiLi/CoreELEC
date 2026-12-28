#!/usr/bin/env python3
"""Exercise startup buffer matching and flash context without UDP sockets."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

observer = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/e900-iptv-events.py'))
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    process = root / '123'
    (process / 'fd').mkdir(parents=True)
    log = root / 'kodi.log'
    log.write_text('E900 UDP receive buffer inode=1234 port=6500 requested=8388608 actual=16777216\n'
                   'RTP: missed 50 packets\n')
    observer['LogCursor'].read.__globals__['KODI_LOG'] = log
    cursor = observer['LogCursor']()
    assert cursor.read(process) == ({}, None, {})
    fd = process / 'fd' / '11'
    fd.symlink_to(log)
    logs, queue, buffers = cursor.read(process)
    assert logs == {} and queue is None
    events = observer['Events']()
    sockets = {'1234': dict(port=6500, queue_bytes=32768, drops=5)}
    events.sample(10, sockets, {}, logs, queue, buffers=buffers)
    assert events.buffers['1234']['actual'] == 16777216
    assert events.pending['drops_already_present']['1234']['count'] == 5

    with log.open('a') as stream:
        stream.write('RTP: missed 2 packets\n')
    assert cursor.read(process) == ({'rtp_gap': 2}, None, {})

    retired_log = root / 'kodi.old.log'
    log.rename(retired_log)
    fd.unlink()
    fd.symlink_to(retired_log)
    log.write_text('RTP: missed 3 packets\n')
    assert cursor.read(process) == ({}, None, {})
    fd.unlink()
    fd.symlink_to(log)
    assert cursor.read(process) == ({'rtp_gap': 3}, None, {})
print('PASS: first socket buffer recovered from owned log; historical anomalies and unowned rotation excluded')

# Opening a socket during /proc enumeration can leave more than one sample
# between the log read and the first observation of the matching inode.
buffer_info = dict(port=6500, requested=8388608, actual=16777216)
events = observer['Events']()
events.sample(1, {}, {}, {}, buffers={'1234': buffer_info})
events.sample(2, {}, {}, {})
sockets = {'1234': dict(port=6500, queue_bytes=32768, drops=5)}
events.sample(3, sockets, {}, {})
assert events.buffers == {'1234': buffer_info}
assert events.pending['drops_already_present']['1234']['count'] == 5
assert 'udp_drops' not in events.pending

events = observer['Events']()
events.sample(1, {}, {}, {}, buffers={'1234': buffer_info, '5678': buffer_info})
events.sample(2, {'1234': dict(sockets['1234'], port=6600)}, {}, {})
events.sample(3, sockets, {}, {})
assert events.buffers == {}
events.sample(1 + observer['REPORT_INTERVAL'], {'5678': sockets['1234']}, {}, {})
assert events.unmatched_buffers == {} and events.buffers == {}
print('PASS: delayed buffer matching expires and rejects a mismatched endpoint')

with tempfile.TemporaryDirectory() as directory:
    proc = Path(directory)
    boot = proc / 'sys/kernel/random/boot_id'
    boot.parent.mkdir(parents=True)
    boot.write_text('test-boot\n')
    (proc / '123').mkdir()
    (proc / '123/stat').write_text('123 (kodi.bin) S ' + '0 ' * 18 + '42\n')
    now = 0
    handler = None

    def register(_signal, callback):
        global handler
        handler = callback

    def sleep(seconds):
        global now
        now += seconds
        if now == 15:
            handler(None, None)
        if now == 16:
            raise StopIteration

    main = observer['main']
    display = dict(mode='1080p50hz', hpd='1', ready='1')
    mocks = dict(PROC=proc, DECODER=proc/'absent', kodi_sockets=lambda _: {},
                 display_state=lambda: dict(display, ready='0' if now == 9 else '1'),
                 signal=SimpleNamespace(SIGUSR1=10, signal=register),
                 time=SimpleNamespace(CLOCK_BOOTTIME=7, clock_gettime=lambda _: now, sleep=sleep),
                 subprocess=SimpleNamespace(check_output=lambda *a, **k: '123', DEVNULL=None,
                                            CalledProcessError=RuntimeError))
    output = StringIO()
    with patch.dict(main.__globals__, mocks), patch.object(observer['LogCursor'], 'read',
            return_value=({}, None, {})) as read_log, redirect_stdout(output):
        try:
            main()
        except StopIteration:
            pass
    read_log.assert_called_once()
    records = [json.loads(line.removeprefix('E900 IPTV ')) for line in output.getvalue().splitlines()]
    event, = [record for record in records if 'visual_report_boottime' in record]
    assert event['boot'] == 'test-boot' and event['process_start_ticks'] == '42'
    assert event['visual_report_boottime'] == 15
    assert [sample['boottime'] for sample in event['context']] == list(range(4, 16))
    assert all(sample['sockets'] == {} for sample in event['context'])
    assert [sample['boottime'] for sample in event['context'] if sample['display']['ready'] == '0'] == [9]
    assert all(sample['decoders'] is None and sample['kodi_events'] is None for sample in event['context'][:-1])
print('PASS: idle menu flash marker preserves preceding HDMI samples without polling the idle Kodi log')
