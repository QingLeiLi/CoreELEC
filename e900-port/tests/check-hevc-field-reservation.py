#!/usr/bin/env python3
"""Check that a field split obtains all HEVC vframes or leaves the queue intact."""
import hashlib
import json
import os
from pathlib import Path
import re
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

with tempfile.TemporaryDirectory(prefix='e900-hevc-field-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if patch.name.startswith('0069-'):
            baseline = driver.read_text()
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0069-'):
            break

    candidate = driver.read_text()
    post = 'static int post_video_frame('
    reserve = candidate[candidate.index('static bool reserve_display_vframes('):candidate.index(post)]
    old = baseline[baseline.index(post):baseline.index('static int post_picture_early(', baseline.index(post))]
    new = candidate[candidate.index(post):candidate.index('static int post_picture_early(', candidate.index(post))]
    assert new.index('reserve_display_vframes(hevc, pic->pic_struct, frames)') < new.index('vf->fence')
    assert 'kfifo_get(&hevc->newframe_q' not in new
    assert new.count('struct vframe_s *vf2 = frames[1];') == 2
    assert new.count('struct vframe_s *vf3 = frames[2];') == 1
    old_reads = re.findall(r'if \((kfifo_get\(&hevc->newframe_q, &vf[23]?\) == 0)\) \{', old)
    assert len(old_reads) == 4 and old_reads[1] == old_reads[2]
    old_reserve = f'''
static bool old_reserve(struct hevc_state_s *hevc, int pic_struct)
{{
    struct vframe_s *vf, *vf2, *vf3;
    if ({old_reads[0]})
        return false;
    if (pic_struct == 3 || pic_struct == 4) {{
        if ({old_reads[1]})
            return false;
    }} else if (pic_struct == 5 || pic_struct == 6) {{
        if ({old_reads[2]})
            return false;
        if ({old_reads[3]})
            return false;
    }}
    return true;
}}
'''
    prepare = candidate[candidate.index('static int prepare_display_buf(', candidate.index(post)):
                        candidate.index('static int notify_v4l_eos(', candidate.index(post))]
    prepare = prepare[prepare.index('\tif (post_prepare_process(vdec, frame))'):]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>

struct vframe_s { int id; };
struct fifo { struct vframe_s *entries[3]; unsigned int count, head; };
struct hevc_state_s { struct fifo newframe_q; unsigned int index; };
struct vdec_s { struct hevc_state_s *private; };
struct PIC_s { int vf_ref, output_ready, referenced; };
static unsigned int display_frame_count[1];
static int post_result;
static bool locked;
static unsigned int ops;

#define spin_lock_irqsave(lock, flags) do { assert(!locked); locked = true; (flags) = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(locked && (flags)); locked = false; } while (0)
static unsigned int kfifo_len(struct fifo *queue)
{
    assert(locked);
    return queue->count;
}
static unsigned int kfifo_out(struct fifo *queue, struct vframe_s **out, unsigned int count)
{
    unsigned int i;
    assert(locked && count <= queue->count);
    for (i = 0; i < count; ++i)
        out[i] = queue->entries[queue->head++];
    queue->count -= count;
    ++ops;
    return count;
}
static unsigned int kfifo_get(struct fifo *queue, struct vframe_s **out)
{
    if (!queue->count)
        return 0;
    *out = queue->entries[queue->head++];
    --queue->count;
    return 1;
}
static int post_prepare_process(struct vdec_s *vdec, struct PIC_s *frame)
{
    assert(vdec && frame && !locked);
    return 0;
}
static int post_video_frame(struct vdec_s *vdec, struct PIC_s *frame)
{
    assert(vdec && frame && !locked);
    return post_result;
}
static int prepare_without_fence(struct vdec_s *vdec, struct PIC_s *frame)
{
    struct hevc_state_s *hevc = vdec->private;
''' + prepare + old_reserve + reserve + r'''
static void check(int pic_struct, unsigned int needed)
{
    struct vframe_s a, b, c;
    struct hevc_state_s hevc = { .newframe_q = { { &a, &b, &c }, needed - 1, 0 } };
    struct vframe_s *frames[] = { &c, &c, &c };

    ops = 0;
    assert(!reserve_display_vframes(&hevc, pic_struct, frames));
    assert(!locked && !ops && !hevc.newframe_q.head && hevc.newframe_q.count == needed - 1);
    assert(frames[0] == &c && frames[1] == &c && frames[2] == &c);
    ++hevc.newframe_q.count;
    assert(reserve_display_vframes(&hevc, pic_struct, frames));
    assert(!locked && ops == 1 && hevc.newframe_q.head == needed && !hevc.newframe_q.count);
    assert(frames[0] == &a && frames[1] == (needed >= 2 ? &b : &c) && frames[2] == &c);
}

int main(void)
{
    struct vframe_s a, b;
    struct hevc_state_s hevc = { .newframe_q = { { &a, &b }, 1, 0 } };
    struct vdec_s vdec = { &hevc };
    struct PIC_s frame = { .output_ready = 1, .referenced = 1 };

    assert(!old_reserve(&hevc, 3) && hevc.newframe_q.head == 1 && !hevc.newframe_q.count);
    hevc.newframe_q.head = 0;
    hevc.newframe_q.count = 2;
    assert(!old_reserve(&hevc, 6) && hevc.newframe_q.head == 2 && !hevc.newframe_q.count);
    puts("REPRODUCED: a split picture can lose one or two free vframes");
    check(0, 1);
    check(9, 1);
#ifdef HEVC_PIC_STRUCT_SUPPORT
    check(3, 2);
    check(4, 2);
    check(5, 3);
    check(6, 3);
#else
    check(3, 1);
    check(6, 1);
#endif
    post_result = -1;
    assert(prepare_without_fence(&vdec, &frame) == -1 && !locked);
    assert(!frame.output_ready && frame.referenced && !display_frame_count[0]);
    frame.vf_ref = frame.output_ready = 1;
    assert(prepare_without_fence(&vdec, &frame) == -1 && !locked);
    assert(frame.output_ready && frame.vf_ref == 1 && frame.referenced && !display_frame_count[0]);
    post_result = 0;
    assert(prepare_without_fence(&vdec, &frame) == 0 && display_frame_count[0] == 1);
    puts("PASS: shortages preserve FIFO slots, release unowned output, and keep existing references");
    return 0;
}
''')
    binary = root / 'test'
    for options in ([], ['-DHEVC_PIC_STRUCT_SUPPORT']):
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *options,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
