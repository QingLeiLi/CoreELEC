#!/usr/bin/env python3
"""Exercise the patched native HEVC queue and provider trace hooks."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/h265/vh265.c'
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())
fixture = next(row for row in fixtures
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

with tempfile.TemporaryDirectory(prefix='e900-hevc-handoff-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0068-'):
            break
    source = driver.read_text()
    assert '.get = vh265_provider_get,' in source and '.put = vh265_provider_put,' in source
    schema = source[source.index('#define E900_PB_HEVC '):source.index('static unsigned int display_frame_count')]
    get = source[source.index('static bool e900_hevc_trace_active('):
                 source.index('static bool vf_valid_check(')]
    put_start = source.index('static void vh265_put_frame(')
    put = source[put_start:source.index('\n\tif (hevc->enable_fence && vf->fence) {', put_start)]
    wrappers = source[source.index('static void vh265_vf_put(struct vframe_s *vf, void *op_arg)'):
                      source.index('static int vh265_event_cb(int type, void *data, void *op_arg)\n{')]
    queue = source[source.index('static void put_vf_to_display_q('):source.index('static int post_prepare_process(')]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

typedef uint32_t u32;
struct vframe_s { u32 index, pts; };
struct vdec_s { void *private; };
struct hevc_state_s {
    struct vframe_s vframe_dummy;
    bool is_used_v4l;
    u32 e900_hevc_instance;
    unsigned int vf_pre_count;
    unsigned int display_q;
};
static bool e900_hevc_handoff_trace, recorder_armed, queue_accepts;
static struct vframe_s *get_result, *valid_frame;
static unsigned int notes, last_event, last_index, last_pts, pushes, releases;
#define E900_PB_STATE 2
#define READ_ONCE(value) (value)
#define ATRACE_COUNTER(name, value) ((void)0)
static bool e900_playback_active(void) { return recorder_armed; }
static void e900_playback_note(u32 source, u32 kind, u32 session, u32 batch,
                               u32 handle, u32 event, u32 value, u32 aux)
{
    assert(source == 7 && kind == 2 && !session && !batch && handle == 42);
    ++notes;
    last_event = event;
    last_index = value;
    last_pts = aux;
}
static struct vframe_s *vh265_vf_get(void *arg) { assert(arg); return get_result; }
static bool vf_valid_check(struct vframe_s *vf, struct hevc_state_s *hevc)
{
    return vf == valid_frame || vf == &hevc->vframe_dummy;
}
static struct hevc_state_s *hw_to_vdec(struct hevc_state_s *hevc) { return hevc; }
static void decoder_do_frame_check(struct hevc_state_s *hevc, struct vframe_s *vf)
{
    assert(hevc && vf == valid_frame);
}
static void vdec_vframe_ready(struct hevc_state_s *hevc, struct vframe_s *vf)
{
    assert(hevc && vf == valid_frame);
}
static bool kfifo_put(unsigned int *queue, const struct vframe_s *vf)
{
    assert(queue && vf == valid_frame);
    ++pushes;
    if (queue_accepts) {
        /* Model a consumer reusing the frame before the enqueue note. */
        valid_frame->index = 5;
        valid_frame->pts = 99;
    }
    return queue_accepts;
}
''' + schema + get + put + r'''
    (void)flags;
    (void)index_top;
    (void)index_bot;
    ++releases;
}
''' + wrappers + queue + r'''
int main(void)
{
    struct hevc_state_s hevc = { .e900_hevc_instance = 42 };
    struct vframe_s frame = { 3, 9000 }, foreign = { 0, 0 };
#ifdef MULTI_INSTANCE_SUPPORT
    struct vdec_s vdec = { &hevc };
    void *arg = &vdec;
#else
    void *arg = &hevc;
#endif

    valid_frame = &frame;
    get_result = &frame;
    recorder_armed = true;
    put_vf_to_display_q(&hevc, &frame);
    assert(vh265_provider_get(arg) == &frame);
    vh265_provider_put(&frame, arg);
    assert(notes == 0 && pushes == 1 && releases == 1);

    e900_hevc_handoff_trace = true;
    queue_accepts = true;
    put_vf_to_display_q(&hevc, &frame);
    assert(notes == 1 && last_event == E900_HEVC_QUEUED && last_index == 3 && last_pts == 9000);
    assert(frame.index == 5 && frame.pts == 99);
    queue_accepts = false;
    put_vf_to_display_q(&hevc, &frame);
    assert(notes == 2 && last_event == E900_HEVC_QUEUE_FULL && last_index == 5 && last_pts == 99);
    assert(pushes == 3 && hevc.vf_pre_count == 3);

    assert(vh265_vf_get(arg) == &frame && notes == 2);
    assert(vh265_provider_get(arg) == &frame && notes == 3 && last_event == E900_HEVC_PROVIDER_GET);
    vh265_vf_put(&frame, arg);
    assert(notes == 3 && releases == 2);
    vh265_provider_put(&frame, arg);
    assert(notes == 4 && releases == 3 && last_event == E900_HEVC_PROVIDER_PUT);
    vh265_provider_put(NULL, arg);
    vh265_provider_put(&foreign, arg);
    vh265_provider_put(&hevc.vframe_dummy, arg);
    get_result = &hevc.vframe_dummy;
    assert(vh265_provider_get(arg) == get_result);
    get_result = NULL;
    assert(vh265_provider_get(arg) == NULL && notes == 4 && releases == 3);

    get_result = &frame;
    hevc.is_used_v4l = true;
    assert(vh265_provider_get(arg) == &frame && notes == 4);
    hevc.is_used_v4l = false;
    hevc.e900_hevc_instance = 0;
    assert(vh265_provider_get(arg) == &frame && notes == 4);
    hevc.e900_hevc_instance = 42;
    recorder_armed = false;
    assert(vh265_provider_get(arg) == &frame && notes == 4);
    puts("PASS: native HEVC handoff logs actual enqueue and provider boundaries only when armed");
    return 0;
}
''')
    binary = root / 'test'
    for options in ([], ['-DMULTI_INSTANCE_SUPPORT']):
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *options,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
