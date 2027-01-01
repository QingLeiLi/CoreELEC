#!/usr/bin/env python3
"""Explicit bounded first/Stop/replay recording. Never plays or stops media."""
import argparse
from bisect import bisect_left, bisect_right
import collections
import fcntl
import hashlib
import json
import select
import shutil
import subprocess
import sys
from pathlib import Path
import time

ROOT = Path('/sys/module/rdma_mgr/parameters')
BOOT = Path('/proc/sys/kernel/random/boot_id')
FIELDS = 'index generation stamp source kind session phase batch handle reg value aux'.split()
PHASES = {'first': 1, 'stop': 2, 'replay': 3}
FLASH_WATCH_SECONDS = 20
FLASH_ROLL_SECONDS = 180
SOURCES = {1: 'lifecycle', 2: 'normal_rdma', 3: 'osd_rdma', 4: 'direct_write',
           5: 'safe_read', 6: 'osd_completion_table', 7: 'hevc_handoff'}
HEVC_EVENTS = {1: 'probe_ready', 2: 'done_work', 3: 'queued', 4: 'queue_full',
               5: 'provider_get', 6: 'provider_put_request', 7: 'reset_request',
               8: 'remove_request'}
EVENTS = {1: 'provider', 2: 'disable', 3: 'first_frame', 4: 'layer_switch',
          5: 'blend_state', 6: 'pps', 7: 'csc_post', 8: 'hdr_request',
          9: 'hdr_submitted', 10: 'hdr_disabled', 11: 'dcu_entry', 12: 'dcu_exit',
          13: 'pps_entry', 14: 'pps_exit', 15: 'pps_unsupported', 16: 'dcu_skipped', 17: 'pps_skipped',
          18: 'csc_return', 19: 'frame_geometry', 20: 'dcu_geometry', 21: 'mif_source_geometry',
          22: 'safe_read_skipped', 23: 'kept_di_post', 24: 'di_if0_submit'}
READ_SKIP_REASONS = {1: 'legacy_layout_unavailable', 2: 'no_frame',
                     4: 'layer_disabled', 8: 'compressed_frame',
                     16: 'vcbus_unready', 32: 'unexpected_register_bank',
                     64: 'compressed_pps_context_unavailable'}
COMPRESSED_PPS_REGS = (0x1d01, 0x1d02, 0x1da6, 0x1da5, 0x1d19, 0x1d13,
                       0x1d08, 0x1d1a, 0x1d1b, 0x1d1c, 0x1d1d, 0x1d26)
KINDS = {1: 'marker', 2: 'state', 3: 'prepare', 4: 'word', 5: 'irq', 6: 'cancel', 7: 'read'}
GEOMETRY_REGS = {0x1701, 0x1702, 0x17e8,  # DI post control, output size and IF1 control
                 0x1a53, 0x1a54, 0x1a55, 0x1a56, 0x1a68, 0x1a69, 0x1a6a,
                 0x1ae0, 0x1ae2, 0x1ae6, 0x1ae7, 0x1ae8,  # VD1 AFBC enable, size and buffer
                 0x1d01, 0x1d02,  # PPS input length and height
                 0x1d05, 0x1d06, 0x1d07, 0x1d08, 0x1d0d, 0x1d0e,  # Vertical PPS
                 0x1d10, 0x1d11, 0x1d12, 0x1d13, 0x1d15, 0x1d16, 0x1d18,  # Horizontal PPS
                 0x1d19, 0x1d1a, 0x1d1b, 0x1d1c, 0x1d1d, 0x1d21,  # Scaler and blend windows
                 0x1da4, 0x1da5, 0x1da6}


def read(name):
    return (ROOT / ('gxlx2_playback_' + name)).read_text()


def write(name, value):
    (ROOT / ('gxlx2_playback_' + name)).write_text(str(value) + '\n')


def state(text):
    result = {k: int(v) for k, v in (word.split('=') for word in text.split())}
    if set(result) != {'generation', 'status', 'count', 'capacity', 'overflow', 'phase'}:
        raise ValueError('Unknown playback schema')
    if result['status'] not in (0, 1, 2) or not 0 <= result['count'] <= result['capacity'] <= 65536:
        raise ValueError('Invalid playback state')
    return result


def decode(pages, expected):
    rows = []
    batches = {}
    for page in pages:
        for line in page.splitlines():
            words = line.split()
            if not words:
                continue
            if len(words) != len(FIELDS):
                raise ValueError('Unknown row schema')
            row = {key: int(value, 10 if i < 2 else 16)
                   for i, (key, value) in enumerate(zip(FIELDS, words))}
            if any(value < 0 or value > (2**64-1 if key == 'stamp' else 2**32-1)
                   for key, value in row.items()):
                raise ValueError('Out of range row')
            if row['index'] != len(rows) or row['generation'] != expected['generation']:
                raise ValueError('Missing/replaced playback rows')
            if row['source'] not in SOURCES or row['kind'] not in KINDS or row['phase'] not in (0, 1, 2, 3):
                raise ValueError('Invalid source/kind/phase')
            if rows and row['stamp'] < rows[-1]['stamp']:
                raise ValueError('Reversed kernel timestamps')
            if row['source'] == 6 and row['kind'] not in (3, 4):
                raise ValueError('Invalid OSD completion table event')
            if row['source'] == 7 and (row['kind'] != 2 or not row['handle'] or
                                       row['batch'] or row['reg'] not in HEVC_EVENTS):
                raise ValueError('Invalid HEVC handoff event')
            if row['source'] in (2, 3, 6) and row['kind'] in (3, 4, 5, 6):
                key = (row['source'], row['handle'], row['batch'])
                if not row['batch']:
                    raise ValueError('Writer table missing batch identity')
                if row['kind'] == 3:
                    if key in batches or row['aux'] == 0:
                        raise ValueError('Duplicate/empty prepared table')
                    batches[key] = {'total': row['aux'], 'last_item': -1, 'terminal': False,
                                    'mutable': row['source'] == 3 and row['value'] == 0}
                else:
                    batch = batches.get(key)
                    if batch is None or batch['terminal']:
                        raise ValueError('Table record without pending preparation')
                    if row['kind'] == 4:
                        if not (0 <= row['aux'] < batch['total']) or (not batch['mutable'] and row['aux'] <= batch['last_item']):
                            raise ValueError('Out-of-order/invalid table word')
                        if row['source'] == 6 and (row['aux'] != batch['last_item']+1 or row['aux'] >= 32):
                            raise ValueError('Invalid OSD completion table prefix')
                        batch['last_item'] = row['aux']
                    else:
                        batch['terminal'] = True
            rows.append(row)
    if len(rows) != expected['count']:
        raise ValueError('Incomplete export')
    return rows


def new_json(path, value, compact=False):
    with path.open('x') as stream:
        if compact:
            stream.write(json.dumps(value, separators=(',', ':')))
        else:
            json.dump(value, stream, indent=2)
        stream.write('\n')


def snapshot():
    result = {'host_time_ns': time.time_ns(), 'boot_id': BOOT.read_text().strip()}
    for name, path in {'decoder': '/sys/class/vdec/vdec_status', 'mode': '/sys/class/display/mode',
                       'global': '/sys/class/video/video_global_output',
                       'disable': '/sys/class/video/disable_video',
                       'hold': '/sys/module/amvideo/parameters/gxlx2_blend_hold',
                       'keep_di_scope': ROOT / 'gxlx2_keep_di_scope',
                       'hdr_experiment': '/sys/module/am_vecm/parameters/gxlx2_hdr_recovery'}.items():
        try: result[name] = Path(path).read_text().strip()
        except OSError as error: result[name] = {'unavailable': str(error)}
    return result


def hdmi_snapshot(context, getter=None):
    """Only audited existing TX getters; no writes or arbitrary registers."""
    base = Path('/sys/class/amhdmitx/amhdmitx0')
    getter = getter or (lambda name: subprocess.run(
        ['cat', str(base/name)], check=True, capture_output=True,
        text=True, timeout=3).stdout.strip())
    result = {'host_time_ns': time.time_ns(), 'scope': 'TX configuration/AVMUTE status, not pixels on wire',
              'atomic_frame': False, 'values': {}}
    try:
        result['values']['hpd_state'] = getter('hpd_state')
        if (result['values']['hpd_state'] != '1' or context.get('global') != '1' or
            context.get('disable') != '0' or
            not any(codec in context.get('decoder', '') for codec in ('ammvdec_h264','ammvdec_h265','amvdec_h265')) or
            context.get('mode') in (None, '', 'null', 'invalid')):
            result['status'] = 'skipped_inactive'; return result
        # show_config reads TX AVI/input configuration and PLL registers;
        # show_avmute dispatches only MISC_READ_AVMUTE_OP -> read_avmute.
        for name in ('config', 'avmute'):
            result['values'][name] = getter(name)
        result['status'] = 'collected_status_only'
    except (OSError, subprocess.SubprocessError) as error:
        result.update(status='unavailable', error=str(error))
    return result


def arm(run, phase):
    run.mkdir(parents=True, exist_ok=True)
    manifest = run/'manifest.json'
    boot = BOOT.read_text().strip()
    if manifest.exists():
        if json.loads(manifest.read_text())['boot_id'] != boot:
            raise RuntimeError('Boot changed; use a new run')
    else:
        new_json(manifest, {'schema': 1, 'boot_id': boot,
                           'collector_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                           'scope': 'Bounded selected lifecycle/writer/readback records; not complete hardware execution or pixel proof'})
    owner = run/(phase+'.owner.json')
    # Claim this phase once; never overwrite or auto-repeat a failed experiment.
    with owner.open('x') as stream:
        initial = state(read('scan'))
        if initial['status'] == 1:
            raise RuntimeError('Another playback generation is active')
        write('phase', PHASES[phase])
        before_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        write('scan', 1)
        after_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        armed = state(read('scan'))
        if armed['generation'] != (initial['generation']+1) & 0xffffffff or armed['status'] != 1:
            raise RuntimeError('Generation changed during arm; no foreign cleanup')
        json.dump({'boot_id': boot, 'generation': armed['generation'], 'phase': phase,
                   'arm_boottime_ns': [before_ns, after_ns]}, stream)
    new_json(run/(phase+'.before.json'), snapshot())
    print(json.dumps({'phase': phase, 'generation': armed['generation'], 'action': 'armed; perform only the separately authorized media action, then freeze promptly'}))


def freeze(run, phase, hdmi=False, visual_report_ns=None, prefix_pages=None):
    owner = json.loads((run/(phase+'.owner.json')).read_text())
    if owner['boot_id'] != BOOT.read_text().strip():
        raise RuntimeError('Boot changed; do not touch this recorder')
    current = state(read('scan'))
    if current['generation'] != owner['generation']:
        raise RuntimeError('Foreign generation; refusing to freeze')
    freeze_ns = None
    if current['status'] == 1:
        before_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        write('scan', 0)
        freeze_ns = [before_ns, time.clock_gettime_ns(time.CLOCK_BOOTTIME)]
    before = state(read('scan'))
    if before['status'] != 2 or before['generation'] != owner['generation']:
        raise RuntimeError('Recorder not frozen or replaced')
    visual = None
    if visual_report_ns is not None:
        visual = {'report_boottime_ns': visual_report_ns,
                  'service': 'e900-iptv-events.service'}
        signal_start = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        try:
            subprocess.run(['systemctl', 'kill', '--kill-who=main', '--signal=SIGUSR1',
                            visual['service']], capture_output=True, text=True,
                           check=True, timeout=2)
            visual['observer_status'] = 'signal_sent'
        except (OSError, subprocess.SubprocessError) as error:
            visual.update(observer_status='signal_failed', detail=str(error))
        visual['signal_boottime_ns'] = [signal_start, time.clock_gettime_ns(time.CLOCK_BOOTTIME)]
    pages = prefix_pages if prefix_pages is not None else []
    # Kernel page size is 8 rows, matching the existing selected-table exporter.
    for page in range(len(pages), (before['count']+7)//8):
        write('page', page)
        pages.append(read('data'))
    if state(read('scan')) != before:
        raise RuntimeError('State changed during export')
    after = snapshot()
    if after['boot_id'] != owner['boot_id']:
        raise RuntimeError('Boot changed during export')
    report = {'schema': 1, 'boot_id': owner['boot_id'], 'phase': phase,
              'state': before, 'pages': pages, 'after': after}
    if prefix_pages is None:
        report['records'] = decode(pages, before)
    else:
        # Let the offline reports decode and validate the rolling raw export.
        # Parsing every row on the box would extend the gap before re-arm.
        report['raw_only'] = True
    if 'arm_boottime_ns' in owner:
        report['arm_boottime_ns'] = owner['arm_boottime_ns']
    if freeze_ns is not None:
        report['freeze_boottime_ns'] = freeze_ns
    if visual is not None:
        report['visual_report'] = visual
    if hdmi:
        report['hdmi'] = hdmi_snapshot(after) if phase != 'stop' else {'status': 'skipped_real_stop'}
    if state(read('scan')) != before:
        raise RuntimeError('State changed during endpoint collection')
    new_json(run/(phase+'.json'), report, compact=prefix_pages is not None)
    print(json.dumps({'phase': phase, 'rows': before['count'], 'overflow': before['overflow']}))
    return {'recorder': before, 'arm_boottime_ns': report.get('arm_boottime_ns'),
            'freeze_boottime_ns': freeze_ns}


def await_flash(deadline, generation, prefix_pages):
    while True:
        remaining = deadline - time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        if remaining <= 0:
            return 'time_limit', None
        timeout = remaining / 10**9
        if prefix_pages is not None:
            timeout = min(timeout, 0.025)
        if select.select([sys.stdin], [], [], timeout)[0]:
            if not sys.stdin.readline():
                return 'input_closed', None
            return 'visual_report', time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        if prefix_pages is None:
            return 'time_limit', None
        live = state(read('scan'))
        if live['generation'] != generation or live['status'] != 1:
            return 'recorder_inactive', None
        # Full pages are immutable within this generation. Bound each read
        # batch so terminal input gets another chance before the next batch.
        stop = min(deadline, time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 50_000_000)
        while len(prefix_pages) < live['count'] // 8:
            if time.clock_gettime_ns(time.CLOCK_BOOTTIME) >= stop:
                break
            write('page', len(prefix_pages))
            prefix_pages.append(read('data'))


def watch_flash_window(run, seconds, stop_ns=None):
    """Freeze one owned generation on operator input or timeout."""
    arm(run, 'first')
    outcome = 'interrupted'
    visual_report_ns = None
    prefix_pages = [] if stop_ns is not None else None
    try:
        owner = json.loads((run/'first.owner.json').read_text())
        deadline = owner['arm_boottime_ns'][1] + seconds * 10**9
        if stop_ns is not None:
            deadline = min(deadline, stop_ns)
        print('Watching for a visible flash. Press Enter to freeze.', flush=True)
        outcome, visual_report_ns = await_flash(deadline, owner['generation'], prefix_pages)
    except KeyboardInterrupt:
        pass
    finally:
        capture = freeze(run, 'first', visual_report_ns=visual_report_ns, prefix_pages=prefix_pages)
    return outcome, capture


def watch_flash(run, seconds, rolling=False):
    if not rolling:
        outcome, _ = watch_flash_window(run, seconds)
        new_json(run/'watch.json', {'outcome': outcome, 'window_seconds': seconds})
        return
    run.mkdir(parents=True, exist_ok=False)
    stop_ns = time.clock_gettime_ns(time.CLOCK_BOOTTIME) + FLASH_ROLL_SECONDS * 10**9
    retained = collections.deque()
    generation = 0
    while time.clock_gettime_ns(time.CLOCK_BOOTTIME) < stop_ns:
        generation += 1
        window = run / f'window-{generation:03}'
        outcome, capture = watch_flash_window(window, seconds, stop_ns)
        entry = dict(capture, window=window.name, outcome=outcome)
        if retained and retained[-1]['freeze_boottime_ns'] is not None:
            # The exact switch times lie inside the two syscall brackets.
            entry['gap_bounds_ns'] = [retained[-1]['freeze_boottime_ns'][0],
                                      entry['arm_boottime_ns'][1]]
        retained.append(entry)
        if len(retained) > 2:
            shutil.rmtree(run/retained.popleft()['window'])
        if outcome != 'time_limit' or capture['recorder']['overflow']:
            break
    new_json(run/'watch.json', {'window_seconds': seconds, 'session_limit_seconds': FLASH_ROLL_SECONDS,
                                'retained': list(retained)})



# Fixed source map: a changed value is a lead, never a root-cause verdict.
REGISTER_MAP = {
    0x1a6d: ('VD1_IF0_GEN_REG2', 'vd_set_dcu -> vd1_set_dcu', 'VD1 MIF configuration'),
    0x1aa7: ('VD1_IF0_GEN_REG3', 'vd_set_dcu -> vd1_set_dcu', 'raw GEN3; not a standalone enable/fault verdict'),
    0x1a63: ('VD1_IF0_LUMA_FIFO_SIZE', 'vd_set_dcu -> vd1_set_dcu', 'MIF FIFO configuration, not occupancy'),
    0x1d5f: ('VPP_MATRIX_CTRL', 'set_vpp_matrix', 'legacy matrix control'),
    0x1a50: ('VD1_IF0_GEN_REG', 'vd_set_dcu -> vd1_set_dcu', 'VD1 MIF'),
    0x1a51: ('VD1_IF0_CANVAS0', 'set_layer_display_canvas', 'Canvas selection'),
    0x1a68: ('VIU_VD1_FMT_CTRL', 'vd_set_dcu -> vd1_set_dcu', 'formatter'),
    0x1d04: ('VPP_SCALE_COEF', 'vd_scaler_setting', 'PPS coefficient stream'),
    0x1d19: ('VPP_SC_MISC', 'vd_scaler_setting', 'PPS'),
    0x1d25: ('VPP_POSTBLEND_CURRENT_XY', 'vpp_blend_update', 'dynamic status; not a restart control'),
    0x1d26: ('VPP_MISC', 'vpp_blend_update', 'blend'),
    0x1d28: ('VPP_FIFO_STATUS', 'vpp_blend_update', 'dynamic FIFO status'),
    0x3802: ('VD1_HDR2_MATRIXI_COEF00_01', 'set_hdr_matrix', 'HDR input matrix'),
    0x3804: ('VD1_HDR2_MATRIXI_COEF11_12', 'set_hdr_matrix', 'HDR input matrix'),
    0x3806: ('VD1_HDR2_MATRIXI_COEF22', 'set_hdr_matrix', 'HDR input matrix'),
    0x380e: ('VD1_HDR2_MATRIXO_COEF00_01', 'set_hdr_matrix', 'HDR output matrix'),
    0x3800: ('VD1_HDR2_CTRL', 'hdr_func', 'HDR configuration; no bypass bit assumption'),
}
FUNCTION_MAP = {1: 'video_receiver_event_fun', 2: '_video_set_disable',
                3: 'video_toggle_frame', 4: 'safe_switch_videolayer',
                5: 'vpp_blend_update', 6: 'vpp_set_super_scaler_regs',
                7: 'vpp_matrix_update -> video_post_process',
                8: 'hdr_func entry', 9: 'hdr_func submission end',
                10: 'hdr_func disable_flush return', 11: 'vd_set_dcu entry',
                12: 'vd_set_dcu exit', 13: 'vd_scaler_setting entry',
                14: 'vd_scaler_setting exit', 15: 'vd_scaler_setting unsupported return', 16: 'vd1_set_dcu null frame',
                17: 'vd1_scaler_setting missing input', 18: 'vpp_matrix_update return'}



RETURN_REASONS = {
    16: {1: 'vd1_set_dcu: null vf; no DCU configuration'},
    17: {1: 'vd1_scaler_setting: null setting', 2: 'vd1_scaler_setting: null frame_par'},
    18: {1: 'invalid/null vinfo', 2: 'HDR bypass state and layer not ready',
         3: 'Dolby Vision owns processing', 4: 'output mode change deferred',
         5: 'HDMI CSC CHECK_OUTPUT deferral', 6: 'no signal change and no toggle',
         7: 'normal function end; does not alone prove HDR submitted'},
}


def event_detail(row):
    result = dict(row, event=EVENTS.get(row['reg'], 'unknown'))
    if row['reg'] == 2:
        result.update(requested_disable=row['value'], previous_disable=row['aux'])
    if row['reg'] == 4:
        result.update(target_layer=row['handle'], requested_on=row['value'], previous_onoff=row['aux'])
    if row['reg'] == 5:
        result.update(blend_state(row))
    if row['reg'] in RETURN_REASONS:
        result['return_reason'] = RETURN_REASONS[row['reg']].get(row['value'], 'unknown')
    if row['reg'] in (19, 20, 21):
        result.update(frame_index=row['handle'], width=row['value'], height=row['aux'])
    if row['reg'] == 22:
        result.update(frame_index=row['handle'], frame_type=row['aux'],
                      reasons=[name for bit, name in READ_SKIP_REASONS.items() if row['value'] & bit])
    if row['reg'] == 23:
        result.update(frame_index=row['handle'], y_start=row['value'], y_end=row['aux'])
    if row['reg'] == 24:
        result.update(canvas=row['handle'], y_start=row['value'], y_end=row['aux'])
    return result


def readback_provenance(rows):
    writes = collections.defaultdict(list)
    result = []
    for row in rows:
        if row['kind'] == 4:
            writes[row['reg']].append(row)
        elif row['kind'] == 7:
            candidates = writes[row['reg']][-4:]
            result.append({'read': row, 'prior_selected_writes': candidates,
                           'matches_last_selected_write': None if not candidates else candidates[-1]['value'] == row['value'],
                           'limitation': 'Preparation/dispatch precedes hardware latch; mismatch is not a lost-write assertion.'})
    return result

def blend_state(row):
    """Decode only the bit packing defined by 0038, not hardware enable bits."""
    value = row['value']
    return dict(row, enabled=value & 1, global_output=(value >> 1) & 1,
                onoff_raw=(value >> 2) & 7, disable_raw=(value >> 5) & 3,
                switch_vf=(value >> 7) & 1, new_vframe_count=row['aux'])


def localization(first, replay):
    """Align event classes/ordinals; expose unresolved asynchronous writes."""
    def indexed(rows):
        groups = collections.defaultdict(list)
        for row in rows:
            if row['source'] == 1 and row['kind'] == 2:
                groups[('call', row['reg'], row['handle'])].append(row)
            elif row['kind'] == 7:
                groups[('live', row['reg'], 0)].append(row)
        return groups
    left, right = indexed(first), indexed(replay)
    findings = []
    for key in sorted(left.keys() | right.keys()):
        a, b = left.get(key, []), right.get(key, [])
        mode, reg, handle = key
        item = {'category': mode, 'code_or_register': hex(reg), 'handle': handle,
                'first_count': len(a), 'replay_count': len(b)}
        if mode == 'call':
            item['function'] = FUNCTION_MAP.get(reg, 'unmapped')
        else:
            name, function, meaning = REGISTER_MAP.get(reg, ('unmapped', 'unmapped', 'raw configuration'))
            item.update(register=name, function=function, meaning=meaning)
        if not a or not b:
            item.update(classification='MISSING_COVERAGE_OR_CALL',
                        evidence={'first': a[:1], 'replay': b[:1]},
                        limitation='An absent event can be outside the capture window; not proof a call was omitted.')
            findings.append(item); continue
        # Provider event IDs, frame indices/PTS and new-frame counts legitimately
        # differ. Counts/ordering are retained; do not turn those into failures.
        if mode == 'call':
            if reg == 5:
                def path(records):
                    result=[]
                    for r in records:
                        if not result or r['value']!=result[-1]['value']:
                            result.append(blend_state(r))
                    return result
                a_path,b_path=path(a),path(b)
                if [r['value'] for r in a_path] != [r['value'] for r in b_path]:
                    item.update(classification='SOFTWARE_STATE_PATH_DIFFERENCE',
                                evidence={'first':a_path,'replay':b_path},
                                limitation='Software request/state paths, not latched hardware or pixel proof. Repeated frame-count-only notes are collapsed here; raw records remain available.')
                    findings.append(item)
                continue
            signatures = lambda rows: [(r['value'], r['aux']) for r in rows]
            if reg in (1, 2, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18) and signatures(a) != signatures(b):
                i = next((i for i in range(min(len(a), len(b)))
                          if signatures(a)[i] != signatures(b)[i]), min(len(a), len(b)))
                item.update(classification='CALL_ARGUMENT_OR_COUNT_DIFFERENCE',
                            evidence={'first': a[i:i+1], 'replay': b[i:i+1]})
                findings.append(item)
        else:
            i = next((i for i in range(min(len(a),len(b))) if a[i]['value'] != b[i]['value']), None)
            if i is not None:
                item.update(classification='LIVE_VALUE_DIFFERENCE',
                            evidence={'first': a[i], 'replay': b[i]},
                            limitation='Ordinal samples are not synchronized scanlines; dynamic status and frame addresses may differ normally.')
                findings.append(item)
    return {'status': 'CANDIDATES_REQUIRE_AUDIT', 'findings': findings,
            'readback_provenance': {'first': readback_provenance(first), 'replay': readback_provenance(replay)},
            'alignment': 'Same source event/register occurrence; raw index and kernel stamps retained. No claim of earliest physical pixel failure.',
            'coverage': {name: {'provider': any(r['source']==1 and r['reg']==1 for r in rows),
                               'hdr_request': any(r['source']==1 and r['reg']==8 for r in rows),
                               'hdr_submitted': any(r['source']==1 and r['reg']==9 for r in rows),
                               'safe_read': any(r['kind']==7 for r in rows),
                               'osd_window': any(r['source']==3 and r['kind']==3 for r in rows)}
                         for name, rows in [('first',first),('replay',replay)]}}


def compare(run):
    docs = {name: json.loads((run/(name+'.json')).read_text()) for name in PHASES}
    boot = json.loads((run/'manifest.json').read_text())['boot_id']
    parsed = {}
    for name, doc in docs.items():
        if doc['boot_id'] != boot or doc['state']['status'] != 2 or doc['state']['overflow']:
            raise ValueError('Foreign boot/active/overflowed phase: '+name)
        rows = decode(doc['pages'], doc['state'])
        if rows != doc['records'] or not any(r['kind'] == 1 and r['phase'] == PHASES[name] for r in rows):
            raise ValueError('Missing phase marker or altered derived records: '+name)
        if any(r['phase'] != PHASES[name] for r in rows):
            raise ValueError('Unassigned/mixed phase: '+name)
        parsed[name] = rows
    def streams(rows):
        result = collections.defaultdict(list)
        for r in rows:
            if r['kind'] in (4, 7):
                result[f"{SOURCES[r['source']]}:{r['reg']:04x}"].append(r['value'])
        return dict(result)
    a, b = streams(parsed['first']), streams(parsed['replay'])
    # Storage integrity alone is not display/teardown coverage. Historical
    # separate windows remain useful raw data, never a complete transition.
    missing = {}
    for name in ('first', 'replay'):
        codes = {r['reg'] for r in parsed[name] if r['source'] == 1 and r['kind'] == 2}
        missing[name] = [EVENTS[code] for code in (3, 11, 12, 13, 14, 8, 9) if code not in codes]
        if not any(r['source'] == 5 and r['kind'] == 7 for r in parsed[name]):
            missing[name].append('safe_read')
    changes = {key: {'first': a[key], 'replay': b[key]} for key in a.keys() & b.keys() if a[key] != b[key]}
    return {'schema': 1, 'boot_id': boot, 'classification': 'INCOMPLETE_TRANSITION',
            'coverage_gate': {'missing': missing,
                              'reason': 'Separate generations do not cover the Stop-to-replay gap; use continuous session collector'},
            'first_only': {k: a[k] for k in a.keys()-b.keys()},
            'replay_only': {k: b[k] for k in b.keys()-a.keys()}, 'changed_ordered_values': changes,
            'counts': {name: dict(collections.Counter(f"{SOURCES[r['source']]}:{KINDS[r['kind']]}" for r in rows)) for name, rows in parsed.items()},
            'lifecycle': {name: [event_detail(r) for r in rows if r['source'] == 1 and r['kind'] == 2] for name, rows in parsed.items()},
            'endpoint_status': {name: docs[name].get('hdmi', {'status': 'not_requested'}) for name in PHASES},
            'localization': localization(parsed['first'], parsed['replay']),
            'timeline': {name: rows for name, rows in parsed.items()},
            'limitations': ['Missing baseline is unknown, never zero/uninitialized.',
                           'Values retain repetition/order per address; full cross-address order is in timeline.',
                           'Software intent/preparation/IRQ, safe live readback and pixels are separate evidence.',
                           'Manual action/RPC, window coverage, source/session alignment and physical picture require audit.',
                           'Outside fixed register allowlist or unhooked paths are not covered.']}


def frozen_capture(doc):
    scan = state(' '.join(f'{k}={v}' for k, v in doc['state'].items()))
    boot = doc['boot_id']
    if (doc['schema'] != 1 or not boot or doc.get('after', {}).get('boot_id', boot) != boot
            or scan['status'] != 2 or scan['overflow']):
        raise ValueError('Expected a single boot and a complete frozen export')
    rows = decode(doc['pages'], scan)
    if ('records' in doc or doc.get('raw_only') is not True) and rows != doc.get('records'):
        raise ValueError('Altered derived records')
    anchor = None
    if 'arm_boottime_ns' in doc:
        before_ns, after_ns = doc['arm_boottime_ns']
        if (type(before_ns) is not int or type(after_ns) is not int or not 0 <= before_ns <= after_ns
                or not rows or rows[0]['source'] != 1 or rows[0]['kind'] != 1
                or rows[0]['phase'] != PHASES.get(doc.get('phase'))
                or rows[0]['value'] != rows[0]['phase']):
            raise ValueError('Invalid arm clock anchor')
        anchor = {'boottime_ns': [before_ns, after_ns], 'marker': rows[0]}
    freeze_anchor = None
    if 'freeze_boottime_ns' in doc:
        before_ns, after_ns = doc['freeze_boottime_ns']
        if (type(before_ns) is not int or type(after_ns) is not int or not 0 <= before_ns <= after_ns
                or (anchor and before_ns < anchor['boottime_ns'][1])):
            raise ValueError('Invalid freeze clock interval')
        terminal = rows[-1] if rows else None
        if (terminal and terminal['source'] == 1 and terminal['kind'] == 1
                and terminal['phase'] == scan['phase'] == terminal['value'] and terminal['aux'] == 1):
            freeze_anchor = {'boottime_ns': [before_ns, after_ns], 'marker': terminal}
    return boot, scan['generation'], rows, anchor, freeze_anchor


def clock_alignment(arm, freeze, hz):
    if hz is None:
        return {'status': 'not_requested'}
    if type(hz) is not int or hz <= 0:
        raise ValueError('Jiffies frequency must be a positive integer')
    if arm is None or freeze is None:
        return {'status': 'missing_anchor', 'hz': hz}
    first_stamp = arm['marker']['stamp']
    elapsed_ticks = freeze['marker']['stamp'] - first_stamp
    if elapsed_ticks == 0:
        return {'status': 'no_tick_advance', 'hz': hz}

    # Each sampled jiffy identifies an interval, not a single nanosecond.
    tick_ns = (10**9 + hz - 1) // hz
    elapsed_floor = elapsed_ticks * 10**9 // hz
    elapsed_end = ((elapsed_ticks + 1) * 10**9 + hz - 1) // hz
    origin_lo = max(arm['boottime_ns'][0] - tick_ns, freeze['boottime_ns'][0] - elapsed_end)
    origin_hi = min(arm['boottime_ns'][1], freeze['boottime_ns'][1] - elapsed_floor)
    if origin_lo > origin_hi:
        return {'status': 'inconsistent_anchors', 'hz': hz}
    return {'status': 'compatible_anchors', 'hz': hz, 'first_stamp': first_stamp,
            'first_tick_origin_ns': [origin_lo, origin_hi]}


def estimated_boottime(row, alignment):
    if alignment['status'] != 'compatible_anchors':
        return None
    hz = alignment['hz']
    ticks = row['stamp'] - alignment['first_stamp']
    origin_lo, origin_hi = alignment['first_tick_origin_ns']
    return [origin_lo + ticks * 10**9 // hz,
            origin_hi + ((ticks + 1) * 10**9 + hz - 1) // hz]


def submissions(doc, hz=None):
    boot, generation, rows, anchor, freeze_anchor = frozen_capture(doc)
    batches = {}
    timeline = []
    osd_tables = {}
    hevc_events = []
    for row in rows:
        source, kind = row['source'], row['kind']
        if source in (2, 3) and kind in (3, 4, 5, 6):
            key = (source, row['handle'], row['batch'])
            if kind == 3:
                prepare = dict(row, writer=SOURCES[source], operation=KINDS[kind],
                               selected_word_records=0, terminal_index=None)
                batches[key] = prepare
                timeline.append(prepare)
            elif kind == 4:
                batches[key]['selected_word_records'] += 1
            else:
                batches[key]['terminal_index'] = row['index']
                timeline.append(dict(row, writer=SOURCES[source], operation=KINDS[kind]))
        elif source == 4 and kind in (4, 6):
            timeline.append(dict(row, writer=SOURCES[source], operation=KINDS[kind]))
        elif source == 6:
            key = row['handle'], row['batch']
            if kind == 3:
                osd_tables[key] = {'observed': row, 'words': []}
            else:
                osd_tables[key]['words'].append(row)
        elif source == 7:
            event = dict(row, event=HEVC_EVENTS[row['reg']], instance=row['handle'])
            if row['reg'] in (3, 4, 5, 6):
                event.update(frame_index=row['value'], pts=row['aux'])
            elif row['reg'] == 2:
                event.update(done_count=row['value'], decoder_index=row['aux'])
            else:
                event.update(decoder_index=row['value'])
            hevc_events.append(event)
    for table in osd_tables.values():
        table['complete'] = len(table['words']) == table['observed']['aux']
    alignment = clock_alignment(anchor, freeze_anchor, hz)
    if alignment['status'] == 'compatible_anchors':
        for entry in (*timeline, *hevc_events):
            entry['estimated_boottime_ns'] = estimated_boottime(entry, alignment)
        for table in osd_tables.values():
            table['estimated_boottime_ns'] = estimated_boottime(table['observed'], alignment)
    return {'schema': 1, 'boot_id': boot, 'generation': generation,
            'arm_clock_anchor': anchor, 'freeze_clock_anchor': freeze_anchor,
            'clock_alignment': alignment,
            'endpoint_status': doc.get('hdmi', {'status': 'not_requested'}),
            'visual_report': doc.get('visual_report'),
            'timeline': timeline,
            'osd_completion_tables': list(osd_tables.values()),
            'hevc_handoff': hevc_events,
            'limitations': ['This is the selected submission timeline, in recorder index order.',
                            'Word values and later in-place OSD edits remain in the frozen export.',
                            'OSD completion tables are the CPU view at the IRQ hook, not proof of the DMA stream or pixels.',
                            'A missing terminal means none was recorded in this window.',
                            'Time estimates assume regular jiffies progression between both anchors.',
                            'HEVC instance identifies a probe lifetime within a boot and loaded module. '
                            'Reset can reuse it. Session is the recorder VD1 context.',
                            'HEVC queued is logged after insertion and may appear after a concurrent get. '
                            'Put is a request, and frame index and PTS can repeat.',
                            'Preparation, IRQ and endpoint state do not establish latch time or displayed pixels.']}


def first_4k_handoff(mif_sources, batches, compressed_pps, alignment):
    # A capture armed near a cut can miss the last old frame and still record
    # the first 4K MIF, its selected writes and the initial PPS readbacks.
    mif = next((r for r in mif_sources if (r['value'], r['aux']) == (3840, 2160)), None)
    if mif is None:
        return None

    event = event_detail(mif)
    if alignment['status'] == 'compatible_anchors':
        event['estimated_boottime_ns'] = estimated_boottime(mif, alignment)
    samples = [s for s in compressed_pps if s['prepare']['index'] > mif['index']
               and s['prepare']['session'] == mif['session']
               and s['prepare']['phase'] == mif['phase']]
    candidates = []
    for events in batches.values():
        prepare = events[0]
        if not (prepare['kind'] == 3 and prepare['phase'] == mif['phase']
                and prepare['stamp'] == mif['stamp'] and prepare['index'] > mif['index']):
            continue
        geometry_words = [r for r in events if r['kind'] == 4]
        words = {r['reg']: r['value'] for r in geometry_words}
        if (words.get(0x1d01), words.get(0x1d02)) != (3840, 2160):
            continue
        terminal = events[-1] if events[-1]['kind'] in (5, 6) else None
        candidates.append({'prepare': prepare, 'geometry_words': geometry_words, 'terminal': terminal})

    readbacks = []
    for sample in samples:
        prepare = sample['prepare']
        reads = sample['reads']
        values = {r['reg']: r['value'] for r in reads}
        readbacks.append({'batch': prepare['batch'],
                          'indices': [prepare['index'], (reads or [prepare])[-1]['index']],
                          'ticks_after_mif': prepare['stamp'] - mif['stamp'],
                          'same_frame_index_as_mif': sample['frame_index'] == mif['handle'],
                          'complete': sample['complete'],
                          'pps_input': [values.get(0x1d01), values.get(0x1d02)]})
    return {'mif': event, 'same_tick_rdma_candidates': candidates, 'pps_readbacks': readbacks}


def geometry(doc, hz=None):
    boot, generation, rows, anchor, freeze_anchor = frozen_capture(doc)
    alignment = clock_alignment(anchor, freeze_anchor, hz)

    calls = [r for r in rows if r['source'] == 1 and r['kind'] == 2]
    frames = [r for r in calls if r['reg'] == 19 and r['value'] and r['aux']]
    mif_sources = [r for r in calls if r['reg'] == 21 and r['value'] and r['aux']]
    frame_indices = [r['index'] for r in frames]
    blend_indices = [r['index'] for r in calls if r['reg'] == 5]
    batches = collections.defaultdict(list)
    read_samples = collections.defaultdict(list)
    for r in rows:
        if r['source'] == 2 and (r['kind'] in (3, 5, 6)
                                 or (r['kind'] == 4 and r['reg'] in GEOMETRY_REGS)):
            batches[r['handle'], r['batch']].append(r)
        if r['source'] == 5 and r['batch'] and r['kind'] in (3, 7):
            read_samples[r['batch']].append(r)

    boundaries = [(old, new) for events in (frames, mif_sources)
                  for old, new in zip(events, events[1:])
                  if (old['value'], old['aux']) != (new['value'], new['aux'])]
    transitions = []
    for old, new in sorted(boundaries, key=lambda pair: pair[1]['index']):
        # Include adjacent toggles so delayed scaler setup and commits can be
        # inspected around the boundary, even if several rows share a jiffy.
        first = bisect_right(frame_indices, old['index']) - 4
        last = bisect_left(frame_indices, new['index']) + 3
        start = frame_indices[first] if first >= 0 else 0
        end = frame_indices[last] + 1 if last < len(frames) else len(rows)
        window = rows[start:end]
        prior_blend = bisect_left(blend_indices, start) - 1
        writes = [r for r in window if r['source'] in (2, 4) and r['kind'] == 4
                  and r['reg'] in GEOMETRY_REGS]
        seen = dict.fromkeys((r['handle'], r['batch']) for r in writes if r['source'] == 2)
        # A terminal inside the window can belong to geometry queued before
        # the first neighboring toggle. Keep the earlier words with that batch.
        seen.update(dict.fromkeys((r['handle'], r['batch']) for r in window
                                  if r['source'] == 2 and r['kind'] in (5, 6)))
        geometry_batches = []
        for key in seen:
            events = batches[key]
            words = [r for r in events if r['kind'] == 4]
            if words:
                geometry_batches.append({'prepare': events[0], 'geometry_words': words,
                                         'terminal': events[-1] if events[-1]['kind'] in (5, 6) else None})
        geometry_batches.sort(key=lambda b: b['prepare']['index'])
        sample_keys = dict.fromkeys(r['batch'] for r in window
                                    if r['source'] == 5 and r['batch'] and r['kind'] in (3, 7))
        safe_samples = []
        for key in sample_keys:
            prepare, *reads = read_samples[key]
            if prepare['kind'] == 3:
                safe_samples.append(dict(prepare=prepare, pts=prepare['handle'],
                                         frame_index=prepare['value'], expected_reads=prepare['aux'],
                                         reads=reads))
        transitions.append({
            'before': event_detail(old), 'after': event_detail(new),
            'window_indices': [start, end-1],
            'last_blend_observation_before_window': (
                event_detail(rows[blend_indices[prior_blend]]) if prior_blend >= 0 else None),
            'video_events': [event_detail(r) for r in window if r['source'] == 1 and r['kind'] == 2
                             and r['reg'] in (1, 2, 3, 4, 5, 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 24)],
            'geometry_writes': writes,
            'normal_rdma_batches': geometry_batches,
            'safe_readbacks': [r for r in window if r['source'] == 5 and r['kind'] == 7
                               and r['reg'] in GEOMETRY_REGS],
            'safe_readback_samples': safe_samples,
        })
        if alignment['status'] == 'compatible_anchors':
            transitions[-1]['before']['estimated_boottime_ns'] = estimated_boottime(old, alignment)
            transitions[-1]['after']['estimated_boottime_ns'] = estimated_boottime(new, alignment)
    if transitions:
        outcome = 'DIMENSION_TRANSITIONS_RECORDED'
    elif frames or mif_sources:
        outcome = 'NO_DIMENSION_TRANSITION_RECORDED'
    else:
        outcome = 'NO_FRAME_GEOMETRY_RECORDED'
    compressed_pps = []
    for prepare, *reads in read_samples.values():
        if (prepare['kind'], prepare['reg']) != (3, 1):
            continue
        complete = (prepare['aux'] == len(COMPRESSED_PPS_REGS)
                    and tuple(r['reg'] for r in reads) == COMPRESSED_PPS_REGS
                    and all((r['phase'], r['session']) == (prepare['phase'], prepare['session'])
                            for r in reads))
        sample = dict(prepare=prepare, pts=prepare['handle'], frame_index=prepare['value'],
                      complete=complete, reads=reads)
        if alignment['status'] == 'compatible_anchors':
            sample['estimated_boottime_ns'] = estimated_boottime(prepare, alignment)
        compressed_pps.append(sample)
    return {'schema': 1, 'boot_id': boot, 'generation': generation,
            'classification': outcome, 'frame_geometry_count': len(frames),
            'mif_source_geometry_count': len(mif_sources),
            'safe_read_rejections': [event_detail(r) for r in calls if r['reg'] == 22],
            'di_post_events': [event_detail(r) for r in calls if r['reg'] in (23, 24)],
            'compressed_pps_samples': compressed_pps,
            'first_4k_handoff': first_4k_handoff(mif_sources, batches, compressed_pps, alignment),
            'arm_clock_anchor': anchor, 'freeze_clock_anchor': freeze_anchor,
            'clock_alignment': alignment, 'transitions': transitions,
            'limitations': ['Order is the recorder index; timestamps are raw kernel jiffies.',
                            'Time estimates assume regular jiffies progression between both anchors.',
                            'Toggle/DCU dimensions describe their frame arguments; MIF source dimensions describe the software-selected input.',
                            'The session value is a lifecycle epoch. A new epoch can still carry an old frame.',
                            'Layer requests and blend state describe software. An earlier blend observation does not establish state at the window boundary.',
                            'Window proximity does not associate RDMA batches with a specific frame.',
                            'Prepared writes, IRQ/cancel, and safe readbacks do not establish the displayed picture.',
                            'Safe readback samples group sequential MMIO reads; they are not atomic, and freeze may leave a partial sample.',
                            'Missing entries are gaps in recorded evidence.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('arm', 'freeze', 'watch-flash', 'compare', 'geometry', 'submissions'))
    parser.add_argument('--run', type=Path)
    parser.add_argument('--capture', type=Path, help='Frozen JSON export for geometry or submissions')
    parser.add_argument('--jiffies-hz', type=int, help='Verified CONFIG_HZ of the captured kernel')
    parser.add_argument('--phase', choices=PHASES)
    parser.add_argument('--watch-seconds', type=int,
                        help=f'Steady flash window length, 1–{FLASH_WATCH_SECONDS} seconds (default {FLASH_WATCH_SECONDS})')
    parser.add_argument('--rolling', action='store_true',
                        help='Retain the last two flash windows for up to three minutes')
    parser.add_argument('--hdmi-status', action='store_true', help='Freeze only: audited TX getters on active H264; never read on Stop')
    args = parser.parse_args()
    if args.command != 'watch-flash' and (args.watch_seconds is not None or args.rolling):
        parser.error('--watch-seconds and --rolling are for watch-flash')
    if args.command in ('geometry', 'submissions'):
        if not args.capture or args.run or args.phase or args.hdmi_status:
            parser.error(args.command+' requires --capture and accepts --jiffies-hz')
        if args.jiffies_hz is not None and args.jiffies_hz <= 0:
            parser.error('--jiffies-hz must be positive')
        report = geometry if args.command == 'geometry' else submissions
        print(json.dumps(report(json.loads(args.capture.read_text()), args.jiffies_hz), indent=2))
        return
    if args.jiffies_hz is not None:
        parser.error('--jiffies-hz is for geometry or submissions')
    if not args.run or args.capture:
        parser.error(args.command+' requires --run')
    if args.command == 'compare':
        print(json.dumps(compare(args.run), indent=2)); return
    if args.command == 'watch-flash':
        if args.phase or args.hdmi_status or not sys.stdin.isatty():
            parser.error('watch-flash requires an interactive terminal and --run')
        if args.watch_seconds is not None and not 1 <= args.watch_seconds <= FLASH_WATCH_SECONDS:
            parser.error(f'--watch-seconds must be 1–{FLASH_WATCH_SECONDS}')
    elif not args.phase:
        parser.error('--phase required')
    with open('/run/e900-playback.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command == 'arm': arm(args.run, args.phase)
        elif args.command == 'watch-flash':
            watch_flash(args.run, args.watch_seconds or FLASH_WATCH_SECONDS, args.rolling)
        else: freeze(args.run, args.phase, args.hdmi_status)


if __name__ == '__main__':
    main()
