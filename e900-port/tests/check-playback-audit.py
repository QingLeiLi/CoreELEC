#!/usr/bin/env python3
"""Reject incomplete/raw-tampered replay evidence; preserve repeated writes."""
import copy
import io
import json
from pathlib import Path
import runpy
import tempfile
from unittest.mock import patch

M = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/e900-playback-audit.py'))
def row(index, phase, reg, value, kind=4):
    return dict(zip(M['FIELDS'], [index, phase, 100+index, 4, kind, phase, phase, 1, 1, reg, value, index]))
def doc(phase, values):
    rows = [dict(row(0, phase, 0, phase, 1), source=1)]
    rows += [row(i+1, phase, reg, value) for i, (reg, value) in enumerate(values)]
    state = dict(generation=phase, status=2, count=len(rows), capacity=8192, overflow=0, phase=phase)
    text = '\n'.join(' '.join(str(r[k]) if i<2 else format(r[k], 'x') for i,k in enumerate(M['FIELDS'])) for r in rows)
    return dict(boot_id='boot', state=state, pages=[text], records=rows)
with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root/'manifest.json').write_text(json.dumps({'boot_id':'boot'}))
    docs = {'first':doc(1, [(0x1d04,7),(0x1d04,7),(0x3800,1)]),
            'stop':doc(2, []), 'replay':doc(3, [(0x1d04,7),(0x3801,2)])}
    def save():
        for name, d in docs.items(): (root/(name+'.json')).write_text(json.dumps(d))
    def rejects(key, mutate):
        prior = copy.deepcopy(docs[key]); mutate(docs[key]); save()
        try: M['compare'](root)
        except ValueError: pass
        else: raise AssertionError('Invalid evidence accepted')
        docs[key] = prior
    save(); result=M['compare'](root)
    assert result['changed_ordered_values']['direct_write:1d04'] == {'first':[7,7], 'replay':[7]}
    assert 'direct_write:3800' in result['first_only'] and 'direct_write:3801' in result['replay_only']
    assert result['classification']=='INCOMPLETE_TRANSITION'
    assert result['coverage_gate']['missing']['first']
    rejects('first', lambda d:d['state'].update(overflow=1))
    rejects('replay', lambda d:d.update(boot_id='foreign'))
    rejects('replay', lambda d:d['records'][1].update(value=999))
    rejects('stop', lambda d:d['pages'].clear())
    rejects('first', lambda d:d['state'].update(generation=22))
# Parse the independent table stream, including mutable OSD overwrite order.
rows = [row(0, 1, 0, 0, 3), row(1, 1, 0x1a10, 7), row(2, 1, 0x1a10, 8), row(3, 1, 0, 1, 5)]
for r in rows: r.update(source=3, batch=7, handle=3)
rows[0]['aux'] = 500
rows[1]['aux'] = rows[2]['aux'] = 4
rows[3]['aux'] = 6
st = dict(generation=1, count=4)
def pages(values):
    return ['\n'.join(' '.join(str(r[k]) if i<2 else format(r[k], 'x') for i,k in enumerate(M['FIELDS'])) for r in values)]
assert len(M['decode'](pages(rows), st)) == 4
bad = copy.deepcopy(rows); bad[0]['source'] = 2
for r in bad: r['source'] = 2
try: M['decode'](pages(bad), st)
except ValueError: pass
else: raise AssertionError('Immutable table accepted duplicate item')
bad = copy.deepcopy(rows); bad[1]['batch'] = 99
try: M['decode'](pages(bad), st)
except ValueError: pass
else: raise AssertionError('Orphan word accepted')
print('PASS: raw pages/boot/phase/overflow and batch ownership validated; repeated values/mutable OSD writes and missing baseline preserved; no hardware verdict inferred')

# No source-size transition is required to see both writers, including an
# in-place OSD rewrite and a video batch still pending at freeze.
mixed = [rows[0], dict(rows[0], source=2), rows[1], rows[2],
         row(4, 1, 0x1d26, 0), rows[3], dict(rows[0], source=2, batch=8),
         dict(rows[3], source=2, kind=6)]
mixed = [dict(r, index=i, stamp=100+i) for i, r in enumerate(mixed)]
view = dict(doc(1, []), schema=1, records=mixed, pages=pages(mixed))
view['state']['count'] = len(mixed)
summary = M['submissions'](view)
osd, video, direct, irq, pending, cancel = summary['timeline']
assert (osd['writer'], osd['selected_word_records'], osd['terminal_index']) == ('osd_rdma', 2, 5)
assert (video['writer'], video['terminal_index'], cancel['operation']) == ('normal_rdma', 7, 'cancel')
assert direct['writer'] == 'direct_write' and irq['operation'] == 'irq'
assert pending['terminal_index'] is None
assert M['geometry'](view)['classification'] == 'NO_FRAME_GEOMETRY_RECORDED'
try:
    M['submissions'](dict(view, state=dict(view['state'], overflow=1)))
except ValueError:
    pass
else:
    raise AssertionError('Overflowed submission timeline accepted')
print('PASS: steady capture retains ordered video and OSD submissions without a size transition')

for total, captured in ((14, 14), (40, 32), (14, 4)):
    observed = dict(row(0, 1, 0, 0, 3), source=6, handle=3, aux=total)
    words = [dict(observed, index=i+1, stamp=101+i, kind=4, reg=0x1a3a+i, aux=i)
             for i in range(captured)]
    view = dict(doc(1, []), schema=1, records=[observed, *words], pages=pages([observed, *words]))
    view['state']['count'] = captured+1
    table, = M['submissions'](view)['osd_completion_tables']
    assert table == {'observed': observed, 'words': words, 'complete': captured == total}
    words[0]['aux'] = 1
    try:
        M['decode'](pages([observed, *words]), view['state'])
    except ValueError:
        pass
    else:
        raise AssertionError('Missing leading OSD completion table word accepted')
print('PASS: OSD CPU table, truncation and interrupted export are reported separately')

events = [dict(row(i, 1, code, value, 2), source=7, batch=0, handle=instance, aux=aux)
          for i, (code, value, aux, instance) in enumerate(
              [(1, 2, 0, 9), (2, 8, 2, 9), (5, 0xff03, 9000, 9), (3, 0xff03, 9000, 9),
               (6, 0xff03, 9000, 9), (7, 2, 0, 9), (8, 2, 0, 9), (1, 2, 0, 10)])]
view = dict(doc(1, []), schema=1, records=events, pages=pages(events))
view['state']['count'] = len(events)
handoff = M['submissions'](view)['hevc_handoff']
assert [e['event'] for e in handoff] == list(M['HEVC_EVENTS'].values())[:2] + [
    'provider_get', 'queued', 'provider_put_request', 'reset_request', 'remove_request',
    'probe_ready']
assert (handoff[1]['done_count'], handoff[1]['decoder_index']) == (8, 2)
assert (handoff[2]['frame_index'], handoff[2]['pts']) == (0xff03, 9000)
assert [e['instance'] for e in handoff] == [9] * 7 + [10]
for change in (dict(kind=4), dict(handle=0), dict(batch=1), dict(reg=99)):
    malformed = [dict(events[0], **change), *events[1:]]
    try:
        M['decode'](pages(malformed), view['state'])
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid HEVC event accepted')
print('PASS: HEVC report retains provider event order, distinct instances and reset boundaries')

# Audited TX reads never run config/AVMUTE on an inactive or disconnected output.
context = {'global':'1','disable':'0','decoder':'ammvdec_h264','mode':'1080p60hz'}
calls=[]
def tx_get(name):
    calls.append(name)
    return {'hpd_state':'1','config':'test config','avmute':'0'}[name]
report=M['hdmi_snapshot'](context,tx_get)
assert report['status']=='collected_status_only' and calls==['hpd_state','config','avmute']
calls.clear()
assert M['hdmi_snapshot'](dict(context,disable='1'),tx_get)['status']=='skipped_inactive'
assert calls==['hpd_state']
calls.clear()
assert M['hdmi_snapshot'](context,lambda name:'0')['status']=='skipped_inactive'
print('PASS: TX getters require active H264/global/layer/mode/HPD; status never treated as physical pixel proof')

# Stage-local candidate reports keep dynamic values and missing coverage explicit.
a=[row(0,1,8,1,2),row(1,1,0x3800,0xd05f,7)]
b=[row(0,3,8,1,2),row(1,3,0x3800,0x1c040,7)]
a[0]['source']=b[0]['source']=1
a[1]['source']=b[1]['source']=5
f=M['localization'](a,b)
lead=next(r for r in f['findings'] if r['category']=='live')
assert lead['register']=='VD1_HDR2_CTRL' and lead['classification']=='LIVE_VALUE_DIFFERENCE'
assert not f['coverage']['first']['hdr_submitted']
assert f['readback_provenance']['replay'][0]['matches_last_selected_write'] is None
assert f['status']=='CANDIDATES_REQUIRE_AUDIT'
print('PASS: stage-local differences map to named registers/functions without promoting missing coverage or dynamic state to root cause')

# Software on/off/global/disable differences must not be silently ignored
# together with naturally varying new-frame counts.
a=[row(0,1,5,3,2),row(1,1,5,3,2)]
b=[row(0,3,5,2,2)]
for r in a+b:r['source']=1
a[0]['aux']=1;a[1]['aux']=2;b[0]['aux']=0
finding=next(f for f in M['localization'](a,b)['findings'] if f['code_or_register']=='0x5')
assert finding['classification']=='SOFTWARE_STATE_PATH_DIFFERENCE'
assert finding['evidence']['first'][0]['enabled']==1
assert finding['evidence']['replay'][0]['enabled']==0
b[0]['value']=3;b[0]['aux']=999
assert not any(f['code_or_register']=='0x5' for f in M['localization'](a,b)['findings'])
assert M['blend_state'](b[0])['new_vframe_count']==999
print('PASS: on/off software-state path differences reported; frame-count-only variation retained without a false state fault')

# Frame indexes can restart at the same value across providers. A later IRQ
# needs its writer handle as well as its batch ID to resolve the right word.
rows = [row(0, 1, 19, 1920, 2), row(1, 1, 0, 1, 3),
        row(2, 1, 0, 1, 3), row(3, 1, 0x1da5, 0xf000870),
        row(4, 1, 19, 3840, 2), row(5, 1, 20, 3840, 2),
        row(6, 1, 0x1da5, 0x7800438, 7), row(7, 1, 0, 1, 6)]
rows[0].update(source=1, session=8, handle=0, aux=1080)
for r in rows[4:6]:
    r.update(source=1, session=9, handle=0, aux=2160)
for i in (1, 2, 3, 7):
    rows[i].update(source=2, handle=2 if i == 2 else 1, batch=7, aux=int(i in (1, 2)))
rows[6].update(source=5)
for i in range(8, 12):
    rows.append(dict(rows[4], index=i, stamp=100+i))
rows.append(dict(row(12, 1, 0, 1, 5), source=2, handle=2, batch=7))
capture = dict(schema=1, boot_id='boot', after={'boot_id': 'boot'}, pages=pages(rows),
               state=dict(generation=1, status=2, count=len(rows), capacity=8192, overflow=0, phase=1),
               records=rows)
report = M['geometry'](capture)
assert report['classification'] == 'DIMENSION_TRANSITIONS_RECORDED'
change, = report['transitions']
assert [(f['session'], f['frame_index'], f['width'], f['height'])
        for f in (change['before'], change['after'])] == [(8, 0, 1920, 1080), (9, 0, 3840, 2160)]
assert [r['event'] for r in change['video_events']][:3] == ['frame_geometry', 'frame_geometry', 'dcu_geometry']
assert change['geometry_writes'] == [rows[3]] and change['safe_readbacks'] == [rows[6]]
assert change['normal_rdma_batches'] == [{'prepare': rows[1], 'geometry_words': [rows[3]], 'terminal': rows[7]}]
rows[-1].update(handle=1)
rows[7].update(handle=2)
capture['pages'] = pages(rows)
change, = M['geometry'](capture)['transitions']
assert change['normal_rdma_batches'][0]['terminal']['index'] > change['window_indices'][1]

# The sampler begins before the boundary window and its later reads can
# cross the far edge. Recover the owner and all reads by source and batch.
sample_owner = dict(rows[1], source=5, handle=90000, value=42, aux=27)
sample = [dict(r, index=i, stamp=200+i) for i, r in enumerate(
    [sample_owner, *([rows[0]] * 6), rows[4], dict(rows[6], batch=7),
     *([rows[4]] * 4), dict(rows[6], batch=7, reg=0x1d26)])]
change, = M['geometry'](dict(capture, pages=pages(sample), records=sample,
                            state=dict(capture['state'], count=len(sample))))['transitions']
assert change['window_indices'][0] > sample[0]['index']
assert change['window_indices'][1] < sample[-1]['index']
assert change['safe_readbacks'] == [sample[8]]
assert change['safe_readback_samples'] == [dict(prepare=sample[0], pts=90000, frame_index=42,
                                               expected_reads=27, reads=[sample[8], sample[-1]])]

# Compressed PPS readbacks remain visible beyond the short geometry window.
pps = [dict(row(0, 1, 1, 42, 3), source=5, handle=90000, batch=88,
            session=9, aux=len(M['COMPRESSED_PPS_REGS']))]
pps.extend(dict(row(i, 1, reg, 0, 7), source=5, batch=88, session=9)
           for i, reg in enumerate(M['COMPRESSED_PPS_REGS'], 1))
for samples, complete in ((pps, True), (pps[:-1], False)):
    report = M['geometry'](dict(capture, pages=pages(samples), records=samples,
                                state=dict(capture['state'], count=len(samples))))
    entry, = report['compressed_pps_samples']
    assert entry['complete'] is complete and entry['reads'] == samples[1:]
    assert (entry['frame_index'], entry['pts'], entry['prepare']['session']) == (42, 90000, 9)

# A cut can be armed after the old 1080p frame went away. Preserve the
# observed 4K handoff, distinguishing the two reads at the IRQ's tick.
def pps_set(batch, stamp, width, height):
    result = [dict(pps[0], batch=batch, stamp=stamp)]
    result.extend(dict(r, batch=batch, stamp=stamp,
                       value={0x1d01: width, 0x1d02: height}.get(r['reg'], 0))
                  for r in pps[1:])
    return result


handoff_rows = [dict(rows[5], reg=21, handle=42, stamp=300),
                *pps_set(88, 300, 1920, 1080),
                dict(rows[1], stamp=300, aux=2),
                dict(rows[3], stamp=300, reg=0x1d01, value=3840, aux=0),
                dict(rows[3], stamp=300, reg=0x1d02, value=2160, aux=1),
                *pps_set(89, 305, 3840, 2160), dict(rows[-1], stamp=305),
                *pps_set(90, 310, 3840, 2160)]
handoff_rows = [dict(r, index=i) for i, r in enumerate(handoff_rows)]
report = M['geometry'](dict(capture, pages=pages(handoff_rows), records=handoff_rows,
                            state=dict(capture['state'], count=len(handoff_rows))))
assert report['classification'] == 'NO_DIMENSION_TRANSITION_RECORDED'
handoff = report['first_4k_handoff']
candidate, = handoff['same_tick_rdma_candidates']
before, at_irq, after = handoff['pps_readbacks']
assert [s['pps_input'] for s in (before, at_irq, after)] == [[1920, 1080], [3840, 2160], [3840, 2160]]
assert before['indices'][1] < candidate['prepare']['index']
assert at_irq['ticks_after_mif'] == 5 and at_irq['indices'][1] < candidate['terminal']['index']
assert after['indices'][0] > candidate['terminal']['index']
assert all(s['complete'] and s['same_frame_index_as_mif'] for s in (before, at_irq, after))

kept_post = dict(rows[0], index=0, stamp=500, reg=23, handle=262, value=0, aux=1079)
di_if0 = dict(kept_post, index=1, reg=24, session=0, handle=0xd5, aux=539)
post_rows = [kept_post, di_if0]
report = M['geometry'](dict(capture, pages=pages(post_rows), records=post_rows,
                            state=dict(capture['state'], count=len(post_rows))))
assert not report['transitions']
post, if0 = report['di_post_events']
assert (post['frame_index'], post['y_start'], post['y_end']) == (262, 0, 1079)
assert (if0['canvas'], if0['y_start'], if0['y_end']) == (0xd5, 0, 539)
assert post['index'] < if0['index'] and if0['session'] == 0

# The geometry was queued before several old frames. Its completion can
# still fall at the dimension boundary and must pull in those older words.
selected = dict(rows[5], reg=21, handle=1, value=4096, aux=2304)
prefix = [rows[1], rows[3], *([rows[0]] * 5), rows[4], selected, rows[-1]]
carry = [dict(r, index=i, stamp=200+i) for i, r in enumerate(prefix)]
change, = M['geometry'](dict(capture, pages=pages(carry), records=carry,
                            state=dict(capture['state'], count=len(carry))))['transitions']
assert change['window_indices'][0] > carry[1]['index']
assert change['geometry_writes'] == []
assert change['video_events'][-1]['event'] == 'mif_source_geometry'
assert change['video_events'][-1]['width'] == 4096
assert change['normal_rdma_batches'] == [{'prepare': carry[0], 'geometry_words': [carry[1]],
                                           'terminal': carry[-1]}]
assert change['last_blend_observation_before_window'] is None
blend_on = dict(rows[0], reg=5, value=3, aux=9)
disable = dict(rows[0], reg=2, value=1, aux=0)
switch = dict(rows[4], reg=4, handle=0xff, value=0, aux=1)
blend_off = dict(rows[4], reg=5, value=34, aux=0)
lifecycle = [dict(r, index=i, stamp=300+i) for i, r in enumerate(
    [blend_on, *prefix[:7], disable, switch, blend_off, *prefix[7:]])]
change, = M['geometry'](dict(capture, pages=pages(lifecycle), records=lifecycle,
                            state=dict(capture['state'], count=len(lifecycle))))['transitions']
assert change['last_blend_observation_before_window']['enabled'] == 1
assert [r['event'] for r in change['video_events'] if r['reg'] in (2, 4, 5)] == [
    'disable', 'layer_switch', 'blend_state']
disable_event, switch_event, blend_event = [r for r in change['video_events'] if r['reg'] in (2, 4, 5)]
assert (disable_event['previous_disable'], disable_event['requested_disable']) == (0, 1)
assert (switch_event['target_layer'], switch_event['requested_on']) == (0xff, 0)
assert (blend_event['enabled'], blend_event['global_output'], blend_event['disable_raw']) == (0, 1, 1)
# A phase or blend-window update matters even when no packed size is written.
for reg in (0x1d0e, 0x1d11, 0x1d1c, 0x1d21):
    carry[1]['reg'] = reg
    change, = M['geometry'](dict(capture, pages=pages(carry), records=carry,
                                state=dict(capture['state'], count=len(carry))))['transitions']
    assert change['normal_rdma_batches'][0]['geometry_words'] == [carry[1]]
nominal = rows[0]
old_mif = dict(selected, value=1920, aux=1080)
unchanged_frames = [dict(r, index=i, stamp=300+i) for i, r in enumerate(
    (nominal, old_mif, nominal, selected, nominal))]
report = M['geometry'](dict(capture, pages=pages(unchanged_frames), records=unchanged_frames,
                            state=dict(capture['state'], count=len(unchanged_frames))))
assert report['frame_geometry_count'] == 3 and report['mif_source_geometry_count'] == 2
change, = report['transitions']
assert change['before']['event'] == change['after']['event'] == 'mif_source_geometry'
assert [change['before']['width'], change['after']['width']] == [1920, 4096]
assert M['geometry'](dict(doc(1, []), schema=1))['classification'] == 'NO_FRAME_GEOMETRY_RECORDED'
export = dict(doc(1, []), schema=1, phase='first', arm_boottime_ns=[90000000, 90500000])
clock_anchor = M['geometry'](export)['arm_clock_anchor']
assert clock_anchor['boottime_ns'] == [90000000, 90500000]
assert clock_anchor['marker'] == export['records'][0]
assert M['geometry'](capture)['arm_clock_anchor'] is None
end_marker = dict(export['records'][0], index=1, stamp=102, aux=1)
closed_rows = [*export['records'], end_marker]
closed = dict(export, records=closed_rows, pages=pages(closed_rows),
              state=dict(export['state'], count=2), freeze_boottime_ns=[98000000, 98500000])
for reporter in ('geometry', 'submissions'):
    assert M[reporter](closed)['freeze_clock_anchor'] == {
        'boottime_ns': [98000000, 98500000], 'marker': end_marker}
    assert M[reporter](dict(export, freeze_boottime_ns=[98000000, 98500000]))['freeze_clock_anchor'] is None
    assert M[reporter](export, 250)['clock_alignment']['status'] == 'missing_anchor'
    assert M[reporter](closed, 100)['clock_alignment']['status'] == 'inconsistent_anchors'
    assert M[reporter](closed, 250)['clock_alignment']['status'] == 'compatible_anchors'
    shifted = dict(closed, freeze_boottime_ns=[500000000, 500500000])
    assert M[reporter](shifted, 250)['clock_alignment']['status'] == 'inconsistent_anchors'

event = dict(row(1, 1, 0x1da5, 0x7800438), stamp=101)
timed_rows = [export['records'][0], event, dict(end_marker, index=2)]
timed = dict(closed, pages=pages(timed_rows), records=timed_rows, state=dict(closed['state'], count=3),
             freeze_boottime_ns=[99000000, 99500000])
assert M['submissions'](timed, 250)['timeline'][0]['estimated_boottime_ns'] == [91000000, 98500000]
assert 'estimated_boottime_ns' not in M['submissions'](timed, 100)['timeline'][0]
timed_frames = [export['records'][0], dict(rows[0], index=1, stamp=101),
                dict(rows[4], index=2, stamp=102), dict(end_marker, index=3, stamp=103)]
timed = dict(closed, pages=pages(timed_frames), records=timed_frames,
             state=dict(closed['state'], count=4), freeze_boottime_ns=[102000000, 102500000])
change, = M['geometry'](timed, 250)['transitions']
assert change['before']['estimated_boottime_ns'] == [90000000, 98500000]
assert change['after']['estimated_boottime_ns'] == [94000000, 102500000]
for invalid in (dict(capture, after={'boot_id': 'different'}),
                dict(capture, state=dict(capture['state'], overflow=1)),
                dict(capture, records=rows[:-1]),
                dict(export, arm_boottime_ns=[90500000, 90000000]),
                dict(closed, freeze_boottime_ns=[80000000, 80500000]),
                dict(export, phase='replay')):
    try:
        M['geometry'](invalid)
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid geometry evidence accepted')
print('PASS: half-screen report keeps provider identity, selected writes, delayed IRQs, cancels and readbacks distinct')

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    boot_file = root / 'boot_id'
    boot_file.write_text('boot\n')
    (root / 'first.owner.json').write_text(json.dumps({'boot_id': 'boot', 'generation': 1}))
    scan = dict(export['state'])

    def read_capture(name):
        if name == 'data':
            return export['pages'][0]
        assert name == 'scan'
        return ' '.join(f'{key}={value}' for key, value in scan.items())

    def replace_generation(_context):
        scan['generation'] = 2
        return {'status': 'collected_status_only'}

    freeze = M['freeze']
    with patch.dict(freeze.__globals__, BOOT=boot_file, read=read_capture, write=lambda *_: None,
                    snapshot=lambda: {'boot_id': 'other'}):
        try:
            freeze(root, 'first')
        except RuntimeError:
            pass
        else:
            raise AssertionError('Foreign endpoint boot was accepted')
        assert not (root/'first.json').exists()
    with patch.dict(freeze.__globals__, BOOT=boot_file, read=read_capture, write=lambda *_: None,
                    snapshot=lambda: {'boot_id': 'boot'}, hdmi_snapshot=replace_generation):
        try:
            freeze(root, 'first', hdmi=True)
        except RuntimeError:
            pass
        else:
            raise AssertionError('Replaced recorder was accepted during endpoint collection')
        assert not (root/'first.json').exists()
        scan['generation'] = 1
        freeze(root, 'first')
    assert json.loads((root/'first.json').read_text())['records'] == export['records']
    assert 'freeze_boottime_ns' not in json.loads((root/'first.json').read_text())
    (root/'first.json').unlink()
    scan['status'] = 1

    def freeze_write(name, value):
        if name == 'scan':
            assert value == 0
            scan['status'] = 2

    clock = iter([98000000, 98500000])
    with patch.dict(freeze.__globals__, BOOT=boot_file, read=read_capture, write=freeze_write,
                    snapshot=lambda: {'boot_id': 'boot'}), patch.object(M['time'], 'CLOCK_BOOTTIME', 7, create=True), \
            patch.object(M['time'], 'clock_gettime_ns', side_effect=lambda _: next(clock)):
        freeze(root, 'first')
    assert json.loads((root/'first.json').read_text())['freeze_boottime_ns'] == [98000000, 98500000]
    (root/'first.json').unlink()
    scan['status'] = 1

    def signal_observer(command, **options):
        assert scan['status'] == 2 and scan['generation'] == 1
        assert command[-2:] == ['--signal=SIGUSR1', 'e900-iptv-events.service']
        raise M['subprocess'].TimeoutExpired(command, options['timeout'])

    clock = iter([98000000, 98500000, 98600000, 99500000])
    with patch.dict(freeze.__globals__, BOOT=boot_file, read=read_capture, write=freeze_write,
                    snapshot=lambda: {'boot_id': 'boot'}), patch.object(M['time'], 'CLOCK_BOOTTIME', 7, create=True), \
            patch.object(M['time'], 'clock_gettime_ns', side_effect=lambda _: next(clock)), \
            patch.object(M['subprocess'], 'run', side_effect=signal_observer):
        freeze(root, 'first', visual_report_ns=97500000)
    frozen = json.loads((root/'first.json').read_text())
    assert frozen['records'] == export['records']
    assert frozen['visual_report']['report_boottime_ns'] == 97500000
    assert frozen['visual_report']['observer_status'] == 'signal_failed'
    assert frozen['visual_report']['signal_boottime_ns'] == [98600000, 99500000]
    (root/'first.json').unlink()

    def no_page_read(name):
        assert name == 'scan'
        return read_capture(name)

    with patch.dict(freeze.__globals__, BOOT=boot_file, read=no_page_read,
                    snapshot=lambda: {'boot_id': 'boot'}):
        freeze(root, 'first', prefix_pages=list(export['pages']))
    raw_only = json.loads((root/'first.json').read_text())
    assert raw_only['raw_only'] and 'records' not in raw_only
    assert M['frozen_capture'](raw_only)[2] == export['records']
print('PASS: freeze rejects recorder replacement during endpoint collection')

with tempfile.TemporaryDirectory() as folder:
    watch = M['watch_flash']
    for outcome, ready, line in (('visual_report', True, '\n'), ('time_limit', False, ''),
                                 ('input_closed', True, '')):
        root = Path(folder)/outcome
        root.mkdir()
        (root/'first.owner.json').write_text(json.dumps({'generation': 4, 'arm_boottime_ns': [500, 600]}))
        clock = iter([1000, 1100])
        with patch.dict(watch.__globals__) as namespace, \
                patch.object(M['time'], 'CLOCK_BOOTTIME', 7, create=True), \
                patch.object(M['time'], 'clock_gettime_ns', side_effect=lambda _: next(clock)), \
                patch.object(M['select'], 'select', return_value=([1] if ready else [], [], [])) as poll, \
                patch.object(M['sys'], 'stdin', io.StringIO(line)), \
                patch.object(M['sys'], 'stdout', io.StringIO()):
            called = []
            namespace.update(arm=lambda *args: called.append(args),
                             freeze=lambda *args, **kwargs: called.append((args, kwargs)))
            watch(root, 20)
            poll.assert_called_once_with([M['sys'].stdin], [], [], (20 * 10**9 - 400) / 10**9)
        assert called == [(root, 'first'), ((root, 'first'),
                          {'visual_report_ns': 1100 if outcome == 'visual_report' else None,
                           'prefix_pages': None})]
        assert json.loads((root/'watch.json').read_text())['outcome'] == outcome
print('PASS: mark/freeze ordering, observer failure, watch deadline and closed input')

with tempfile.TemporaryDirectory() as folder:
    watch = M['watch_flash']
    root = Path(folder)/'roll'
    results = iter(('time_limit', 'time_limit', 'visual_report'))
    captured = []

    def capture_window(path, seconds, deadline):
        path.mkdir()
        generation = len(captured) + 1
        mark = generation * 100
        assert seconds == 20 and deadline == 180 * 10**9
        capture = {'recorder': {'generation': generation, 'overflow': 0},
                   'arm_boottime_ns': [mark, mark+1],
                   'freeze_boottime_ns': [mark+20, mark+21]}
        captured.append(path)
        return next(results), capture

    with patch.dict(watch.__globals__, watch_flash_window=capture_window), \
            patch.object(M['time'], 'CLOCK_BOOTTIME', 7, create=True), \
            patch.object(M['time'], 'clock_gettime_ns', return_value=0):
        watch(root, 20, rolling=True)
    assert [p.exists() for p in captured] == [False, True, True]
    windows = json.loads((root/'watch.json').read_text())['retained']
    assert [w['recorder']['generation'] for w in windows] == [2, 3]
    assert windows[1]['gap_bounds_ns'] == [220, 301]
    assert windows[1]['outcome'] == 'visual_report'
print('PASS: rolling flash capture retains the last two generations and reports switch gaps')

poll_flash = M['await_flash']
prefix = []
written = []
with patch.dict(poll_flash.__globals__, read=lambda name:
                'generation=4 status=1 count=9 capacity=65536 overflow=0 phase=1'
                if name == 'scan' else 'full page',
                write=lambda *args: written.append(args)), \
        patch.object(M['select'], 'select', side_effect=[([], [], []), ([1], [], [])]), \
        patch.object(M['sys'], 'stdin', io.StringIO('\n')), \
        patch.object(M['time'], 'CLOCK_BOOTTIME', 7, create=True), \
        patch.object(M['time'], 'clock_gettime_ns', return_value=1):
    assert poll_flash(100_000_000, 4, prefix) == ('visual_report', 1)
assert prefix == ['full page'] and written == [('page', 0)]
print('PASS: live drain prefetches only complete pages and freeze reuses them')
