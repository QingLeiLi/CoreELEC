#!/usr/bin/env python3
"""Exercise startup buffer matching and flash context without UDP sockets."""
from configparser import ConfigParser
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

port = Path(__file__).resolve().parents[1]
observer_unit = 'e900-iptv-events.service'
unit = ConfigParser()
unit.read(port / 'config' / observer_unit)
kodi_dropin = ConfigParser()
kodi_dropin.read(port / 'config/47-e900-iptv-events.conf')
assert observer_unit in kodi_dropin['Unit']['Wants'].split()
assert 'kodi.service' in unit['Unit']['After'].split()
assert 'kodi.service' not in unit['Unit'].get('PartOf', '').split()

observer = runpy.run_path(str(port / 'scripts/e900-iptv-events.py'))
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

# A pressure sample can precede the FFmpeg capacity line and have zero drops.
events = observer['Events']()
half = buffer_info['actual'] // 2
socket = dict(sockets['1234'], drops=0)
events.sample(1, {'1234': dict(socket, queue_bytes=half)}, {}, {})
events.sample(2, {'1234': socket}, {}, {}, buffers={'1234': buffer_info})
report = events.sample(6, {}, {}, {})
assert report['udp_queue_at_least_half_capacity'] == ['1234']
assert report['queue_peak_bytes']['1234'] == half
assert report['receive_buffer']['1234']['actual'] == 2 * half
assert 'udp_drops' not in report and 'drops_already_present' not in report
for peak, capacity in ((half - 1, {'1234': buffer_info}), (half, {})):
    events = observer['Events']()
    events.sample(1, {'1234': dict(socket, queue_bytes=peak)}, {}, {}, buffers=capacity)
    assert events.sample(6, {'1234': socket}, {}, {}) is None
print('PASS: measured UDP queue pressure is reported even with zero drops')

# The decoder device name and its last frame counter can survive a cut.
events = observer['Events']()
decoder = {'hevc': dict.fromkeys(observer['DECODER_FIELDS'], 0)}
old_sockets, new_sockets = {'1234': socket}, {'5678': socket}
events.sample(1, old_sockets, decoder, {})
events.sample(2, old_sockets, decoder, {})
events.sample(3, new_sockets, decoder, {})
events.sample(4, new_sockets, decoder, {})
assert 'decoder_no_progress_seconds' not in events.pending
events.sample(5, new_sockets, decoder, {})
assert events.pending['decoder_no_progress_seconds'] == {'hevc': 2}
advanced = {'hevc': {**decoder['hevc'], 'frame count': 1}}
report = events.sample(6, new_sockets, advanced, {})
assert report['decoder_resumed'] == {'hevc': 6}
print('PASS: decoder stagnation timer starts anew after a UDP flow replacement')

with tempfile.TemporaryDirectory() as directory:
    proc = Path(directory)
    boot = proc / 'sys/kernel/random/boot_id'
    boot.parent.mkdir(parents=True)
    boot.write_text('test-boot\n')
    (proc / '123').mkdir()
    (proc / '123/stat').write_text('123 (kodi.bin) S ' + '0 ' * 18 + '42\n')
    (proc / '456').mkdir()
    (proc / '456/stat').write_text('456 (kodi.bin) S ' + '0 ' * 18 + '87\n')
    now = 0
    handler = None

    def register(_signal, callback):
        global handler
        handler = callback

    def sleep(seconds):
        global now
        now += seconds
        if now in (15, 16):
            handler(None, None)
        if now == 17:
            raise StopIteration

    def pidof(*args, **kwargs):
        if now == 15:
            raise RuntimeError('Kodi restarting')
        return '456' if now >= 16 else '123'

    main = observer['main']
    display = dict(mode='1080p50hz', hpd='1', ready='1')
    mocks = dict(PROC=proc, DECODER=proc/'absent', kodi_sockets=lambda _: {},
                 display_state=lambda: dict(display, ready='0' if now in (9, 15) else '1'),
                 signal=SimpleNamespace(SIGUSR1=10, signal=register),
                 time=SimpleNamespace(CLOCK_BOOTTIME=7, clock_gettime=lambda _: now, sleep=sleep),
                 subprocess=SimpleNamespace(check_output=pidof, DEVNULL=None,
                                            CalledProcessError=RuntimeError))
    output = StringIO()
    with patch.dict(main.__globals__, mocks), patch.object(observer['LogCursor'], 'read',
            side_effect=FileNotFoundError('log rotating')) as read_log, redirect_stdout(output):
        try:
            main()
        except StopIteration:
            pass
    read_log.assert_called_once()
    records = [json.loads(line.removeprefix('E900 IPTV ')) for line in output.getvalue().splitlines()]
    event, restarted = [record for record in records if 'visual_report_boottime' in record]
    assert event['boot'] == 'test-boot' and event['kodi_pid'] is None
    assert event['process_start_ticks'] is None
    assert event['visual_report_boottime'] == 15
    assert [sample['boottime'] for sample in event['context']] == list(range(4, 16))
    assert all(sample['sockets'] == {} and sample['process_start_ticks'] == '42'
               for sample in event['context'][:-1])
    assert event['context'][-1]['sockets'] is None
    assert [sample['boottime'] for sample in event['context'] if sample['display']['ready'] == '0'] == [9, 15]
    assert all(sample['decoders'] is None and sample['kodi_events'] is None for sample in event['context'])
    assert restarted['visual_report_boottime'] == 16 and restarted['process_start_ticks'] == '87'
    assert [sample['process_start_ticks'] for sample in restarted['context'][-3:]] == ['42', None, '87']
print('PASS: idle menu flash markers preserve HDMI context through log rotation and Kodi restart')

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    boot = root / 'sys/kernel/random/boot_id'
    boot.parent.mkdir(parents=True)
    boot.write_text('hevc-boot\n')
    process = root / '123'
    process.mkdir()
    stat = process / 'stat'
    stat.write_text('123 (kodi.bin) S ' + '0 ' * 18 + '42\n')
    status = root / 'vdec_status'
    status.write_text('device name : amvdec_h265\nframe count : 8\ndrop count : 0\n'
                      'fra err count : 0\nhw err count : 0\n')
    params = root / 'parameters'
    params.mkdir()
    (params / 'run_count').write_text('15,0\n')
    (params / 'decode_frame_count').write_text('8,0\n')
    (params / 'display_frame_count').write_text('7,0\n')
    (params / 'not_run_ready').write_text('invalid\n')
    now = 0

    def advance(_seconds):
        global now
        now += 1
        if now == 3:
            stat.write_text('123 (kodi.bin) S ' + '0 ' * 18 + '84\n')
            (params / 'decode_frame_count').write_text('10,0\n')
        if now == 9:
            raise StopIteration

    main = observer['main']
    mocks = dict(PROC=root, DECODER=status, HEVC_PARAMETERS=params,
                 kodi_sockets=lambda _: {'1234': socket}, display_state=lambda: {},
                 signal=SimpleNamespace(SIGUSR1=10, signal=lambda *_: None),
                 time=SimpleNamespace(CLOCK_BOOTTIME=7, clock_gettime=lambda _: now, sleep=advance),
                 subprocess=SimpleNamespace(check_output=lambda *_, **__: '123',
                                            DEVNULL=None, CalledProcessError=RuntimeError))
    output = StringIO()
    with patch.dict(main.__globals__, mocks), patch.object(observer['LogCursor'], 'read',
            return_value=({}, None, {})), redirect_stdout(output):
        try:
            main()
        except StopIteration:
            pass
    records = [json.loads(line.removeprefix('E900 IPTV ')) for line in output.getvalue().splitlines()]
    report, = records
    assert report['process_start_ticks'] == '84'
    samples = report['hevc_progress_samples']
    assert [sample['from_boottime'] for sample in samples] == list(range(3, 9))
    assert all(sample['decoders']['amvdec_h265']['frame count'] == 8 for sample in samples)
    assert all(sample['counters'] == dict(run_count=[15, 0], decode_frame_count=[10, 0],
                                          display_frame_count=[7, 0]) for sample in samples)
print('PASS: HEVC progress samples accompany a stall and exclude the prior Kodi process')
