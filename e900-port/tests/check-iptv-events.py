#!/usr/bin/env python3
"""Exercise the startup race between FFmpeg's socket log and the observer."""
from pathlib import Path
import runpy
import tempfile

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
