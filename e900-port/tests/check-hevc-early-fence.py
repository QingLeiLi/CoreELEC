#!/usr/bin/env python3
"""Run the actual HEVC fence and queue ownership code on a host model."""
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

with tempfile.TemporaryDirectory(prefix='e900-hevc-early-fence-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if patch.name.startswith('0070-'):
            baseline = driver.read_text()
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0070-'):
            break
    source = driver.read_text()
    early = 'static int post_picture_early(struct vdec_s *vdec, int index)\n{'
    complete = 'static int prepare_display_buf(struct vdec_s *vdec, struct PIC_s *frame)\n{'
    old = baseline[baseline.index(early):baseline.index(complete)]
    old = old.replace('post_picture_early(', 'old_post_picture_early(')
    old = old.replace('post_video_frame(vdec, pic);', 'post_video_frame(vdec, pic, false);')
    helpers = source[source.index('static unsigned int display_vframe_count('):
                     source.index('static int post_video_frame(')]
    post_start = source.index('static int post_video_frame(')
    prefix = source[post_start:source.index('\tif (vf) {', post_start)]
    copies = re.findall(r'\t{3}memcpy\(vf[23], vf, sizeof\(struct vframe_s\)\);\n'
                        r'\t{3}if \(vf[23]->fence\)\n\t{4}fence_get\(vf[23]->fence\);',
                        source[post_start:source.index(early)])
    assert len(copies) == 3 and copies[0] == copies[1]
    assert source.count('new_pic->early_fence_pending = false;') == 2
    tail = source[source.index(early):source.index('static int notify_v4l_eos(', source.index(complete))]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

typedef unsigned int u32;
typedef unsigned long ulong;
enum { VF_POOL_SIZE = 32, HEVC_SHIFT_BYTE_COUNT, VIDTYPE_VIU_NV21, VIDTYPE_VIU_NV12,
       V4L2_PIX_FMT_NV12, V4L2_PIX_FMT_NV12M, FENCE_USE_FOR_DRIVER = 0, FENCE_USE_FOR_APP = 1 };
#define HEVC_PIC_STRUCT_SUPPORT
struct fence { unsigned int refs; };
struct vframe_s { struct fence *fence; };
struct vdec_sync { struct fence *fence; };
struct PIC_s {
    struct fence *fence;
    bool early_fence_pending, show_frame;
    int pic_struct, stream_offset, pts, pts64, timestamp, vf_ref, output_ready;
    unsigned short slice_type;
};
struct chunk { int pts, pts64, timestamp; };
struct fifo { struct vframe_s *entries[3]; unsigned int count; };
struct aml_vcodec_ctx { int cap_pix_fmt; };
struct vdec_info { int unused; };
struct hevc_state_s {
    struct fifo newframe_q;
    bool enable_fence, is_used_v4l;
    struct aml_vcodec_ctx *v4l2_ctx;
    int index, fence_usage, fence_mutex;
    struct PIC_s *m_PIC[1];
    struct chunk *chunk;
    struct { int used_size; struct vframe_s *fence_vf[VF_POOL_SIZE]; } fence_vf_s;
};
struct vdec_s { void *private; struct vdec_sync *sync; };
static bool locked, fence_mutex_locked, failed;
static unsigned int display_frame_count[1], creates, signals, publishes, held_puts;
static struct vframe_s *published[3];

#define spin_lock_irqsave(lock, flags) do { assert(!locked); locked = true; (flags) = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(locked && (flags)); locked = false; } while (0)
#define READ_VREG(reg) 1234
#define hevc_print(...) ((void)0)
#define pr_info(...) ((void)0)
static unsigned int kfifo_len(struct fifo *queue) { assert(locked); return queue->count; }
static unsigned int kfifo_out(struct fifo *queue, struct vframe_s **out, unsigned int count)
{
    assert(locked && count <= queue->count);
    memcpy(out, queue->entries, count * sizeof(*out));
    queue->count -= count;
    memmove(queue->entries, queue->entries + count, queue->count * sizeof(*out));
    return count;
}
static unsigned int kfifo_in(struct fifo *queue, struct vframe_s **in, unsigned int count)
{
    assert(locked && count + queue->count <= 3);
    memcpy(queue->entries + queue->count, in, count * sizeof(*in));
    queue->count += count;
    return count;
}
static int vdec_timeline_create_fence(struct vdec_sync *sync)
{
    assert(sync && !locked && !fence_mutex_locked);
    ++creates;
    if (failed)
        return -ENOMEM;
    sync->fence->refs = 1;
    return 0;
}
static void vdec_timeline_increase(struct vdec_sync *sync, unsigned int n)
{
    assert(sync && !locked && !fence_mutex_locked && n == 1);
    ++signals;
}
static void mutex_lock(int *mutex) { assert(mutex && !fence_mutex_locked); fence_mutex_locked = true; }
static void mutex_unlock(int *mutex) { assert(mutex && fence_mutex_locked); fence_mutex_locked = false; }
static void fence_get(struct fence *fence) { assert(fence->refs); ++fence->refs; }
static int fence_get_status(struct fence *fence) { assert(fence->refs); return signals ? 1 : 0; }
static void vh265_vf_put(struct vframe_s *vf, struct vdec_s *vdec)
{
    assert(vdec && vf->fence->refs && !fence_mutex_locked);
    --vf->fence->refs;
    ++held_puts;
}
static int post_prepare_process(struct vdec_s *vdec, struct PIC_s *pic)
{
    assert(vdec);
    pic->show_frame = true;
    return 0;
}
''' + helpers + prefix + r'''
    {
        struct vframe_s *vf2, *vf3;
        (void)slice_type;
        (void)nv_order;
        (void)frame_size;
        (void)tmp4x;
        (void)index;
        (void)stream_offset;
        vf->fence = fence;
        if (count >= 2) {
            vf2 = frames[1];
''' + copies[0] + r'''
        }
        if (count == 3) {
            vf3 = frames[2];
''' + copies[2] + r'''
        }
        memcpy(published, frames, count * sizeof(*frames));
        pic->vf_ref = count;
        ++publishes;
    }
    return 0;
}
''' + old + tail + r'''
int main(void)
{
    struct PIC_s pic = { .pic_struct = 6, .output_ready = 1 };
    struct hevc_state_s hevc = { .enable_fence = true, .m_PIC = { &pic } };
    struct fence fence = { 0 };
    struct vdec_sync sync = { &fence };
    struct vdec_s vdec = { &hevc, &sync };
    struct vframe_s a, b, c;

    assert(!old_post_picture_early(&vdec, 0));
    assert(creates == 1 && fence.refs == 1 && display_frame_count[0] == 1 && !publishes);
    puts("REPRODUCED: old HEVC makes a fence and credits output despite an empty free queue");
    creates = display_frame_count[0] = fence.refs = 0;

    assert(!post_picture_early(&vdec, 0));
    assert(!creates && !publishes && !display_frame_count[0] && !pic.early_fence_pending);
    hevc.newframe_q = (struct fifo){ { &a, &b, &c }, 3 };
    assert(!prepare_display_buf(&vdec, &pic));
    assert(!creates && !signals && publishes == 1 && display_frame_count[0] == 1);
    assert(!a.fence && !b.fence && !c.fence && pic.vf_ref == 3);

    pic.vf_ref = 0;
    hevc.newframe_q = (struct fifo){ { &a, &b, &c }, 3 };
    failed = true;
    assert(post_picture_early(&vdec, 0) == -ENOMEM);
    assert(creates == 1 && hevc.newframe_q.count == 3 && !pic.early_fence_pending);
    assert(hevc.newframe_q.entries[0] == &a && !locked && publishes == 1);
    failed = false;
    assert(!post_picture_early(&vdec, 0) && pic.early_fence_pending);
    assert(fence.refs == 3 && creates == 2 && publishes == 2 && display_frame_count[0] == 2);
    assert(!post_picture_early(&vdec, 0) && creates == 2 && publishes == 2);
    hevc.fence_vf_s.used_size = 1;
    hevc.fence_vf_s.fence_vf[0] = &a;
    assert(!prepare_display_buf(&vdec, &pic));
    assert(!pic.early_fence_pending && signals == 1 && pic.vf_ref == 3 && fence.refs == 2);
    assert(held_puts == 1 && !hevc.fence_vf_s.used_size && publishes == 2);

    hevc.fence_usage = FENCE_USE_FOR_APP;
    hevc.newframe_q = (struct fifo){ { &a, &b, &c }, 3 };
    assert(!post_picture_early(&vdec, 0) && pic.early_fence_pending);
    assert(!a.fence && !b.fence && !c.fence);
    pic.vf_ref = 0;
    assert(!prepare_display_buf(&vdec, &pic) && !pic.output_ready && signals == 2);
    puts("PASS: shortages defer output, fence failures return slots, and completion preserves field ownership");
    return 0;
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
