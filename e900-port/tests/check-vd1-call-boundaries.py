#!/usr/bin/env python3
"""Compile the patched VD1 wrappers and verify dispatch and diagnostic payloads."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
VIDEO_HW = 'drivers/amlogic/media/video_sink/video_hw.c'
DEBUG_HEADER = 'include/linux/amlogic/media/registers/e900_debug.h'

with tempfile.TemporaryDirectory(prefix='e900-calls-') as folder:
    root = Path(folder)
    manifest = json.loads((PORT / 'tests/source-fixtures.json').read_text())
    fixture, = (row for row in manifest if row['repo'] == 'CoreELEC/linux-amlogic'
                and row['path'] == VIDEO_HW)
    data = (AUDIT / 'sources' / VIDEO_HW.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == fixture['sha256']
    source = root / VIDEO_HW
    source.parent.mkdir(parents=True)
    source.write_bytes(data)
    for patch in sorted((PORT / 'patches/linux').glob('*.patch')):
        subprocess.run(['git', 'apply', '--include=' + VIDEO_HW, '--include=' + DEBUG_HEADER,
                        str(patch)], cwd=root, check=True)

    src = source.read_text()

    def function(name):
        start = src.index('void ' + name + '(')
        end = src.index('{', start) + 1
        depth = 1
        while depth:
            depth += (src[end] == '{') - (src[end] == '}')
            end += 1
        return src[start:end]

    event_names = {'E900_PB_LIFE', 'E900_PB_STATE', 'E900_PB_DCU_GEOMETRY'}
    event_defines = [line for line in (root / DEBUG_HEADER).read_text().splitlines()
                     if line.startswith('#define ') and line.split()[1] in event_names]
    assert len(event_defines) == len(event_names)
    c = r'''
#include <assert.h>
#include <stdbool.h>
typedef unsigned char u8;
struct video_layer_s { int unused; };
struct vpp_frame_par_s { int unused; };
struct vframe_s { unsigned flag, index, width, height; };
struct scaler_setting_s { bool support; };
#define VFRAME_FLAG_FAKE_FRAME 0x1000
''' + '\n'.join(event_defines) + r'''

static unsigned events[16], n, dcu1, dcu2, pps1, pps2;
static unsigned frame_index, frame_width, frame_height;
static bool recording;

static bool e900_playback_active(void) { return recording; }
static unsigned e900_hdr_recovery_video_session(void) { return 1; }

static void e900_playback_note(unsigned source, unsigned kind, unsigned session,
                              unsigned batch, unsigned handle, unsigned code,
                              unsigned value, unsigned aux)
{
    assert(source == E900_PB_LIFE && kind == E900_PB_STATE && session == 1 && batch == 0);
    assert(n < sizeof(events) / sizeof(events[0]));
    events[n++] = code;
    if (code == E900_PB_DCU_GEOMETRY) {
        frame_index = handle;
        frame_width = value;
        frame_height = aux;
    }
}
#define DCU(name, counter) \
    static void name(struct video_layer_s *l, struct vpp_frame_par_s *p, struct vframe_s *v) \
    { (void)l; (void)p; (void)v; counter++; }
DCU(vd1_set_dcu, dcu1)
DCU(vd2_set_dcu, dcu2)
static void vd1_scaler_setting(struct scaler_setting_s *s) { (void)s; pps1++; }
static void vd2_scaler_setting(struct scaler_setting_s *s) { (void)s; pps2++; }
''' + function('vd_set_dcu') + '\n' + function('vd_scaler_setting') + r'''

int main(void)
{
    struct scaler_setting_s setting = { false };
    struct vframe_s frame = { 0, 19, 3840, 2160 };

    vd_set_dcu(0, 0, 0, &frame);
    assert(dcu1 == 1 && n == 2 && events[0] == 11 && events[1] == 12);

    recording = true;
    n = 0;
    vd_set_dcu(0, 0, 0, &frame);
    assert(dcu1 == 2 && n == 3);
    assert(events[0] == 11 && events[1] == E900_PB_DCU_GEOMETRY && events[2] == 12);
    assert(frame_index == 19 && frame_width == 3840 && frame_height == 2160);

    n = 0;
    vd_set_dcu(0, 0, 0, 0);
    assert(dcu1 == 3 && n == 2 && events[0] == 11 && events[1] == 12);
    n = 0;
    frame.flag = VFRAME_FLAG_FAKE_FRAME;
    vd_set_dcu(0, 0, 0, &frame);
    assert(dcu1 == 4 && n == 2 && events[0] == 11 && events[1] == 12);
    n = 0;
    frame.flag = 0;
    vd_set_dcu(1, 0, 0, &frame);
    assert(dcu2 == 1 && n == 0);

    vd_scaler_setting(0, &setting);
    assert(pps1 == 0 && n == 2 && events[0] == 13 && events[1] == 15);
    n = 0;
    setting.support = true;
    vd_scaler_setting(0, &setting);
    assert(pps1 == 1 && n == 2 && events[1] == 14);
    n = 0;
    vd_scaler_setting(1, &setting);
    assert(pps2 == 1 && n == 0);
    vd_scaler_setting(0, 0);
    assert(pps1 == 2);
    return 0;
}
'''
    (root / 'test.c').write_text(c)
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', str(root / 'test.c'),
                    '-o', str(root / 'test')], check=True)
    subprocess.run([str(root / 'test')], check=True)

print('PASS: real DCU/PPS dispatch and VD1 frame geometry, including null, fake and disabled recording')
