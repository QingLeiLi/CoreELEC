#!/usr/bin/env python3
"""Exercise descriptor rollback and dropped HEVC field ownership."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
ROOT = 'drivers/frame_provider/decoder/'
SYNC = ROOT + 'utils/vdec_sync.c'
HEVC = ROOT + 'h265/vh265.c'
fixtures = {item['path']: item for item in json.loads((PORT / 'tests/source-fixtures.json').read_text())
            if item['repo'] == 'CoreELEC/media_modules-aml'}

with tempfile.TemporaryDirectory(prefix='e900-vdec-fence-ownership-') as folder:
    root = Path(folder)
    for path in (SYNC, HEVC):
        data = (AUDIT / 'sources' / path.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[path]['sha256']
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if patch.name.startswith('0071-'):
            old_sync = (root / SYNC).read_text()
        if patch.name.startswith('0072-'):
            old_hevc = (root / HEVC).read_text()
        if any(f'+++ b/{path}\n' in patch.read_text() for path in (SYNC, HEVC)):
            subprocess.run(['git', 'apply', f'--include={SYNC}', f'--include={HEVC}', str(patch)],
                           cwd=root, check=True)
        if patch.name.startswith('0072-'):
            break

    new_sync = (root / SYNC).read_text()
    sync_begin = 'static int timeline_create_fence('
    sync_end = 'struct fence *vdec_fence_get('
    old_create = old_sync[old_sync.index(sync_begin):old_sync.index(sync_end)]
    old_create = old_create.replace('timeline_create_fence(', 'old_timeline_create_fence(')
    create = new_sync[new_sync.index(sync_begin):new_sync.index(sync_end)]
    fd_test = r'''
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>

typedef unsigned int u32;
typedef unsigned long ulong;
struct fence { unsigned int refs; };
struct sync_pt { struct fence fence; unsigned int timestamp; };
struct sync_timeline { int allocated; };
struct sync_file { int file; };
struct vdec_sync { struct sync_timeline *timeline; };
enum { FENCE_USE_FOR_APP = 1, VDEC_DBG_ENABLE_FENCE = 1 };
static int debug;
static struct sync_pt point;
static struct sync_file file = { 7 };
static int fd_result, file_failure, pt_failure, released_fd, invalid_fd;
static int installs, frees, timestamp_at_install;
#define pr_info(...) ((void)0)
static struct sync_pt *sync_pt_create(struct sync_timeline *obj, u32 value)
{
    assert(obj && value == 10 && !obj->allocated);
    if (pt_failure)
        return NULL;
    obj->allocated = 1;
    point.fence.refs = 1;
    point.timestamp = 0;
    return &point;
}
static void sync_pt_free(struct sync_timeline *obj, struct sync_pt *pt)
{
    assert(obj->allocated && pt->fence.refs == 1);
    obj->allocated = 0;
    ++frees;
}
static int get_unused_fd_flags(int flags) { assert(flags == O_CLOEXEC); return fd_result; }
static void put_unused_fd(unsigned int fd)
{
    if (fd_result < 0 || fd != (unsigned int)fd_result)
        ++invalid_fd;
    else
        ++released_fd;
}
static struct sync_file *sync_file_create(struct fence *fence)
{
    assert(fence == &point.fence && fence->refs == 1);
    if (file_failure)
        return NULL;
    ++fence->refs;
    return &file;
}
static void fd_install(int fd, int object)
{
    assert(fd == fd_result && object == file.file);
    timestamp_at_install = point.timestamp;
    ++installs;
}
static void fence_put(struct fence *fence) { assert(fence->refs > 1); --fence->refs; }
static unsigned int local_clock(void) { return 35; }
''' + old_create + create + r'''
int main(void)
{
    struct sync_timeline timeline = { 0 };
    struct vdec_sync sync = { &timeline };
    struct fence sentinel, *result = &sentinel;
    int fd = 8;

    fd_result = -EMFILE;
    assert(old_timeline_create_fence(&sync, 1, &result, &fd, 10) == -EBADF);
    assert(invalid_fd == 1 && !timeline.allocated);
    fd_result = 0;
    assert(!old_timeline_create_fence(&sync, 1, &result, &fd, 10));
    assert(installs == 1 && !timestamp_at_install);
    timeline.allocated = installs = frees = invalid_fd = 0;
    fd = 8;
    result = &sentinel;
    puts("REPRODUCED: old application fence rolls back an unreserved descriptor and installs before initialization");

    fd_result = -EMFILE;
    assert(timeline_create_fence(&sync, 1, &result, &fd, 10) == -EBADF);
    assert(fd == 8 && result == &sentinel && frees == 1 && !invalid_fd && !released_fd && !installs);
    fd_result = 0;
    file_failure = 1;
    assert(timeline_create_fence(&sync, 1, &result, &fd, 10) == -ENOMEM);
    assert(fd == 8 && result == &sentinel && frees == 2 && released_fd == 1 && !installs);
    pt_failure = 1;
    assert(timeline_create_fence(&sync, 1, &result, &fd, 10) == -ENOMEM);
    assert(released_fd == 1 && frees == 2);
    pt_failure = file_failure = 0;
    assert(!timeline_create_fence(&sync, 1, &result, &fd, 10));
    assert(fd == 0 && result == &point.fence && timestamp_at_install == 35 && installs == 1);
    assert(point.fence.refs == 1);
    timeline.allocated = 0;
    assert(!timeline_create_fence(&sync, 0, &result, &fd, 10));
    assert(installs == 1 && point.fence.refs == 1 && result == &point.fence && fd == 0);
    puts("PASS: only reserved descriptors are rolled back and successful fences are initialized before publication");
    return 0;
}
'''

    new_hevc = (root / HEVC).read_text()
    overflow_start = '\tif (kfifo_len(&hevc->pending_q) > 1) {'
    overflow_end = '\n\tif (kfifo_peek(&hevc->pending_q, &vf))'
    old_overflow = old_hevc[old_hevc.index(overflow_start):old_hevc.index(overflow_end)]
    overflow = new_hevc[new_hevc.index(overflow_start):new_hevc.index(overflow_end)]
    put = new_hevc[new_hevc.index('static void vh265_put_frame('):
                   new_hevc.index('static void vh265_provider_put(struct vframe_s *vf, void *op_arg)\n{')]
    pending_test = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

enum { MAX_REF_PIC_NUM = 4, VF_POOL_SIZE = 4, VIDTYPE_COMPRESS = 1, VIDTYPE_SCATTER = 2 };
struct fence { int signaled, refs; };
struct vframe_s { unsigned int index, width, height, type; struct fence *fence;
                  void *hdr10p_data_buf; unsigned int hdr10p_data_size; };
struct PIC_s { int double_write_mode, vf_ref, output_ready, show_frame, vframe_bound; };
struct fifo { unsigned int count; struct vframe_s *frame; };
struct hevc_state_s {
    struct vframe_s vframe_dummy;
    struct fifo pending_q, newframe_q;
    struct PIC_s *m_PIC[MAX_REF_PIC_NUM];
    struct { struct vframe_s *fence_vf[VF_POOL_SIZE]; int used_size; } fence_vf_s;
    int wait_buf, enable_fence, mmu_enable, fence_mutex, is_used_v4l;
    int vf_get_count, vf_put_count, vf_pre_count;
};
struct vdec_s { struct hevc_state_s *private; };
#ifdef MULTI_INSTANCE_SUPPORT
static struct vdec_s decoder;
static struct vdec_s *hw_to_vdec(struct hevc_state_s *hevc) { assert(hevc == decoder.private); return &decoder; }
#endif
static bool locked, fence_locked;
static unsigned int releases, metadata_releases, wakeups;
#define hevc_print(...) ((void)0)
#define ATRACE_COUNTER(...) ((void)0)
#define IS_8K_SIZE(width, height) (false)
#define get_dbg_flag(state) (0)
#define H265_DEBUG_PIC_STRUCT 0
#define atomic_add(n, ptr) (*(ptr) += (n))
#define WRITE_VREG(reg, value) do { assert(locked && (value) == 1); ++wakeups; } while (0)
#define spin_lock_irqsave(lock, flags) do { assert(!locked); locked = true; (flags) = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(locked && (flags)); locked = false; } while (0)
static void mutex_lock(int *unused) { assert(unused && !fence_locked); fence_locked = true; }
static void mutex_unlock(int *unused) { assert(unused && fence_locked); fence_locked = false; }
static int fence_get_status(struct fence *fence) { assert(fence_locked); return fence->signaled; }
static void vdec_fence_put(struct fence *fence) { assert(fence->refs > 0); --fence->refs; ++releases; }
static void vfree(void *ptr) { assert(ptr); ++metadata_releases; }
static bool e900_hevc_trace_active(struct hevc_state_s *hevc) { assert(hevc); return false; }
enum { E900_HEVC_PROVIDER_PUT };
#define e900_hevc_note(...) ((void)0)
static bool vf_valid_check(struct vframe_s *vf, struct hevc_state_s *hevc)
{
    return vf && hevc;
}
static unsigned int kfifo_len(struct fifo *fifo) { return fifo->count; }
static unsigned int kfifo_get(struct fifo *fifo, struct vframe_s **frame)
{
    if (!fifo->count)
        return 0;
    --fifo->count;
    *frame = fifo->frame;
    return 1;
}
static void kfifo_put(struct fifo *fifo, const struct vframe_s *frame)
{
    assert(locked && frame);
    ++fifo->count;
}
''' + put + r'''
static int old_drop(struct hevc_state_s *hevc, struct PIC_s *pair_pic)
{
    struct vframe_s *vf;
''' + old_overflow + r'''
    return 0;
}
static int drop(struct hevc_state_s *hevc)
{
    struct vframe_s *vf;
''' + overflow + r'''
    return 0;
}
int main(void)
{
    struct PIC_s pic = { .vf_ref = 2, .show_frame = 1, .output_ready = 1 };
    struct fence fence = { .refs = 1 };
    struct vframe_s frame = { .index = 0xff00, .fence = &fence, .hdr10p_data_buf = &pic };
    struct vframe_s last = { .index = 0xff00 };
    struct hevc_state_s hevc = { .pending_q = { 2, &frame }, .m_PIC = { &pic },
                                 .enable_fence = 1, .wait_buf = 1 };
#ifdef MULTI_INSTANCE_SUPPORT
    decoder.private = &hevc;
#endif

    assert(!old_drop(&hevc, &pic));
    assert(!pic.vf_ref && !pic.output_ready && hevc.newframe_q.count == 1 && !releases);
    puts("REPRODUCED: an old dropped field bypasses fence release and clears other field claims");
    hevc.pending_q.count = pic.vf_ref = 2;
    hevc.newframe_q.count = wakeups = 0;
    pic.output_ready = 1;
    assert(!drop(&hevc) && hevc.fence_vf_s.used_size == 1);
    assert(hevc.fence_vf_s.fence_vf[0] == &frame && hevc.pending_q.count == 1);
    assert(pic.vf_ref == 2 && pic.output_ready && !hevc.newframe_q.count && !releases && !wakeups);

    fence.signaled = 1;
    hevc.fence_vf_s.used_size = 0;
    hevc.fence_vf_s.fence_vf[0] = NULL;
#ifdef MULTI_INSTANCE_SUPPORT
    vh265_vf_put(&frame, &decoder);
#else
    vh265_vf_put(&frame, &hevc);
#endif
    assert(pic.vf_ref == 1 && pic.output_ready && hevc.newframe_q.count == 1);
    assert(!frame.fence && !frame.hdr10p_data_buf && releases == 1 && metadata_releases == 1 && !wakeups);
    hevc.pending_q.count = 2;
    hevc.pending_q.frame = &last;
    assert(!drop(&hevc) && !pic.vf_ref && !pic.output_ready && !pic.show_frame);
    assert(wakeups == 1 && hevc.newframe_q.count == 2 && releases == 1);
    puts("PASS: dropped fields defer unsignaled fences and release only their own picture and metadata");
    return 0;
}
'''
    for name, code, variants in (('fd', fd_test, ([],)),
                                 ('pending', pending_test, ([], ['-DMULTI_INSTANCE_SUPPORT']))):
        test = root / f'{name}.c'
        test.write_text(code)
        binary = root / name
        for options in variants:
            subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *options,
                            str(test), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
