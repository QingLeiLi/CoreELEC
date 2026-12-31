#!/usr/bin/env python3
"""Check V4L2 streamoff and close ordering against the pinned decoder driver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/amvdec_ports/aml_vcodec_dec.c'
fixture = next(item for item in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if item['repo'] == 'CoreELEC/media_modules-aml' and item['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

with tempfile.TemporaryDirectory(prefix='e900-v4l2-stop-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0049-'):
            break
    source = driver.read_text()
    reset_start = source.index(' aml_vdec_reset(struct aml_vcodec_ctx *ctx)\n{')
    reset_start = source.rindex('\n', 0, reset_start)
    reset = source[reset_start:source.index('void try_to_capture(', reset_start)]
    streamon = source[source.index('static int vidioc_decoder_streamon('):
                      source.index('static int vidioc_decoder_streamoff(')]
    recycle = source[source.index('enum aml_dma_input_state {'):
                     source.index('static void aml_vdec_worker(')]
    stop = source[source.index('static void aml_vdec_stop_input('):
                  source.index('void vdec_device_vf_run(')]
    program = root / 'test.c'
    program.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

enum { AML_STATE_INIT, AML_STATE_PROBE, AML_STATE_RESET, AML_STATE_ACTIVE,
       AML_STATE_FLUSHING, AML_STATE_FLUSHED, AML_STATE_ABORT };
enum { AML_Q_DATA_SRC, TRANS_RUNNING = 1, V4L_RESET_MODE_LIGHT = 2, V4L_RESET_MODE_DROP_INPUT = 4 };
enum { FB_ST_NORMAL, VB2_BUF_STATE_ACTIVE, VB2_BUF_STATE_ERROR, VB2_BUF_STATE_DONE };
enum { VB2_MEMORY_MMAP, VB2_MEMORY_DMABUF };
enum v4l2_buf_type { OUTPUT = 1, CAPTURE };
typedef unsigned int u32;
typedef unsigned char u8;
#define V4L2_BUF_TYPE_VIDEO_OUTPUT OUTPUT
struct vb2_buffer { int state; };
struct vb2_v4l2_buffer { struct vb2_buffer vb2_buf; int flags; };
struct aml_video_dec_buf {
    struct vb2_v4l2_buffer vb;
    struct { int status; } frame_buffer;
    bool que_in_m2m;
    bool error;
    int dma_state;
};
struct vb2_queue {
    enum v4l2_buf_type type;
    unsigned int memory, num_buffers;
    struct vb2_buffer *bufs[32];
};
struct m2m_ctx {
    unsigned int job_flags;
    struct vb2_queue *queue;
    struct vb2_v4l2_buffer *pending;
};
struct aml_vdec_adapt { void *vdec; };
struct aml_vcodec_dev { void *m2m_dev_dec, *decode_workqueue; };
struct aml_vcodec_ctx {
    int state, reset_flag, comp, state_lock, decode_work;
    struct aml_vdec_adapt *ada_ctx;
    struct aml_vcodec_dev *dev;
    struct m2m_ctx *m2m_ctx;
    struct { bool resolution_changed; } q_data[1];
    bool v4l_codec_dpb_ready, is_stream_off, is_out_stream_off, v4l_resolution_change;
    bool output_thread_ready, is_drm_mode;
    int buf_used_count;
    struct { int seq[1], in, out, dec, vpp; } cap_pool;
};
struct v4l2_fh { struct m2m_ctx *m2m_ctx; struct aml_vcodec_ctx *owner; };
struct file { void *private_data; };
static struct aml_vcodec_ctx context;
static struct aml_vcodec_dev dev;
static struct aml_vdec_adapt adapter;
static struct m2m_ctx queues;
static struct aml_video_dec_buf frame;
static struct vb2_queue queue;
static int reset_error, reset_calls, last_mode, resume_calls, release_calls, streamon_calls;
static int thread_stops, work_drains, return_calls, clean_calls, job_queues;
static int borrowed, recycled_index;

#define v4l_dbg(...) ((void)0)
#define ATRACE_COUNTER(...) ((void)0)
#define V4L2_TYPE_IS_OUTPUT(type) ((type) == OUTPUT)
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x, val) ((x) = (val))
static int atomic_cmpxchg(int *state, int from, int to)
{
    int prior = *state;
    if (prior == from)
        *state = to;
    return prior;
}
#define container_of(p, type, member) ((type *)((char *)(p) - offsetof(type, member)))

static int aml_codec_reset(struct aml_vdec_adapt *a, int *mode)
{
    assert(a == &adapter && a->vdec && !return_calls);
    ++reset_calls;
    last_mode = *mode;
    *mode = 0;
    if (!reset_error && last_mode == V4L_RESET_MODE_DROP_INPUT)
        borrowed = 0;
    return reset_error;
}
static void v4l2_m2m_job_resume(void *d, struct m2m_ctx *q)
{
    (void)d;
    assert(q == &queues && !reset_error);
    ++resume_calls;
}
static void complete(int *comp) { ++*comp; }
static void aml_thread_stop(struct aml_vcodec_ctx *ctx)
{
    assert(ctx == &context && ctx->state == AML_STATE_ABORT && !ctx->output_thread_ready);
    assert(!ctx->state_lock);
    ++thread_stops;
}
static void flush_work(int *work)
{
    assert(work == &context.decode_work && (thread_stops || context.is_out_stream_off));
    ++work_drains;
}
static void flush_workqueue(void *q) { (void)q; assert(!context.output_thread_ready); }
static void v4l2_m2m_job_pause(void *d, struct m2m_ctx *q) { (void)d; q->job_flags = 0; }
static int video_decoder_release(struct aml_vdec_adapt *a)
{
    assert(a == &adapter && a->vdec && thread_stops && work_drains);
    assert(!clean_calls && !return_calls && "queue was returned before hardware teardown");
    a->vdec = NULL;
    borrowed = 0;
    ++release_calls;
    return 0;
}
static void mutex_lock(int *mutex) { assert(!(*mutex)++); }
static void mutex_unlock(int *mutex) { assert(!--(*mutex)); }
static struct aml_vcodec_ctx *fh_to_ctx(struct v4l2_fh *fh) { return fh->owner; }
static struct vb2_queue *v4l2_m2m_get_vq(struct m2m_ctx *q, enum v4l2_buf_type type)
{
    assert(q->queue->type == type);
    return q->queue;
}
static int v4l2_m2m_ioctl_streamon(struct file *file, void *priv, enum v4l2_buf_type type)
{
    (void)file; (void)priv; (void)type;
    assert(context.state != AML_STATE_ABORT);
    ++streamon_calls;
    return 0;
}
static struct aml_vcodec_ctx *vb2_get_drv_priv(struct vb2_queue *q)
{
    assert(q == &queue);
    return &context;
}
static void codec_mm_bufs_cnt_clean(struct vb2_queue *q)
{
    assert(q == &queue);
    if (context.state == AML_STATE_ABORT)
        assert(!adapter.vdec && "hardware still active during codec-mm cleanup");
    ++clean_calls;
}
static struct vb2_v4l2_buffer *v4l2_m2m_dst_buf_remove(struct m2m_ctx *q)
{
    struct vb2_v4l2_buffer *buf = q->pending;
    q->pending = NULL;
    return buf;
}
static struct vb2_v4l2_buffer *v4l2_m2m_src_buf_remove(struct m2m_ctx *q)
{
    return v4l2_m2m_dst_buf_remove(q);
}
static void v4l2_m2m_buf_done(struct vb2_v4l2_buffer *vb, int state)
{
    if (state == VB2_BUF_STATE_DONE && !clean_calls) {
        assert(vb->vb2_buf.state == VB2_BUF_STATE_ACTIVE);
        vb->vb2_buf.state = state;
        recycled_index = vb->flags;
        return;
    }
    assert(clean_calls && vb->vb2_buf.state == VB2_BUF_STATE_ACTIVE && state == VB2_BUF_STATE_ERROR);
    assert(!borrowed && "OUTPUT returned a buffer still borrowed by the decoder");
    if (context.state == AML_STATE_ABORT)
        assert(!adapter.vdec && "aborted V4L2 queue returned a buffer before decoder teardown");
    vb->vb2_buf.state = state;
    ++return_calls;
}
static struct vb2_v4l2_buffer *to_vb2_v4l2_buffer(struct vb2_buffer *vb)
{
    return container_of(vb, struct vb2_v4l2_buffer, vb2_buf);
}
static void queue_work(void *q, int *work) { (void)q; (void)work; ++job_queues; }
''' + recycle + reset + streamon + stop + r'''
static void setup(enum v4l2_buf_type type, int mode, int err)
{
    memset(&context, 0, sizeof(context));
    reset_calls = last_mode = resume_calls = release_calls = streamon_calls = 0;
    thread_stops = work_drains = return_calls = clean_calls = job_queues = 0;
    reset_error = err;
    borrowed = 0;
    recycled_index = -1;
    adapter.vdec = &dev;
    context.ada_ctx = &adapter;
    context.dev = &dev;
    context.m2m_ctx = &queues;
    context.state = AML_STATE_ACTIVE;
    context.reset_flag = mode;
    context.output_thread_ready = true;
    queue.type = type;
    queue.memory = VB2_MEMORY_MMAP;
    queue.num_buffers = 1;
    queue.bufs[0] = &frame.vb.vb2_buf;
    queues.queue = &queue;
    queues.pending = &frame.vb;
    queues.job_flags = 0;
    frame.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    frame.que_in_m2m = true;
    frame.frame_buffer.status = 5;
}

static void test_secure_output(int error)
{
    setup(OUTPUT, V4L_RESET_MODE_LIGHT, error);
    context.is_drm_mode = true;
    context.q_data[AML_Q_DATA_SRC].resolution_changed = true;
    queue.memory = VB2_MEMORY_DMABUF;
    borrowed = 1;
    vb2ops_vdec_stop_streaming(&queue);
    assert(last_mode == V4L_RESET_MODE_DROP_INPUT && reset_calls == 1 && return_calls == 1);
    assert(context.is_out_stream_off && !borrowed);
    assert(release_calls == !!error);
    m2mops_vdec_device_run(&context);
    assert(!job_queues);
}

int main(void)
{
    struct v4l2_fh fh = { &queues, &context };
    struct file file = { &fh };
    setup(CAPTURE, 0, -ETIMEDOUT);
    vb2ops_vdec_stop_streaming(&queue);
    assert(context.state == AML_STATE_ABORT && reset_calls == 1 && context.comp == 1);
    assert(release_calls == 1 && return_calls == 1);
    wait_vcodec_ending(&context);
    assert(release_calls == 1);
    m2mops_vdec_device_run(&context);
    assert(!job_queues);

    setup(CAPTURE, 0, 0);
    vb2ops_vdec_stop_streaming(&queue);
    assert(reset_calls == 1 && context.comp == 1 && adapter.vdec && !release_calls && return_calls == 1);
    assert(!frame.que_in_m2m && frame.frame_buffer.status == FB_ST_NORMAL);

    setup(CAPTURE, V4L_RESET_MODE_LIGHT, 0);
    vb2ops_vdec_stop_streaming(&queue);
    assert(last_mode == V4L_RESET_MODE_LIGHT && !release_calls && return_calls == 1);

    setup(OUTPUT, 0, 0);
    context.state = AML_STATE_ABORT;
    vb2ops_vdec_stop_streaming(&queue);
    assert(!reset_calls && release_calls == 1 && return_calls == 1);
    assert(vidioc_decoder_streamon(&file, NULL, OUTPUT) == -EIO && !streamon_calls);

    setup(CAPTURE, V4L_RESET_MODE_LIGHT, -ETIMEDOUT);
    context.is_stream_off = true;
    assert(vidioc_decoder_streamon(&file, NULL, CAPTURE) == -ETIMEDOUT);
    assert(last_mode == V4L_RESET_MODE_LIGHT && release_calls == 1 && !streamon_calls);
    assert(context.is_stream_off && !resume_calls && !context.state_lock);

    setup(CAPTURE, V4L_RESET_MODE_LIGHT, 0);
    context.is_stream_off = true;
    assert(!vidioc_decoder_streamon(&file, NULL, CAPTURE));
    assert(streamon_calls == 1 && resume_calls == 1 && !release_calls && !context.is_stream_off);

    setup(CAPTURE, 0, -ETIMEDOUT);
    wait_vcodec_ending(&context);
    assert(release_calls == 1 && !clean_calls && !return_calls);
    vb2ops_vdec_stop_streaming(&queue);
    assert(release_calls == 1 && return_calls == 1);

    test_secure_output(0);
    test_secure_output(-ETIMEDOUT);

    setup(OUTPUT, 0, 0);
    context.is_drm_mode = true;
    vb2ops_vdec_stop_streaming(&queue);
    assert(!reset_calls && !release_calls && return_calls == 1);

    setup(OUTPUT, 0, 0);
    queue.num_buffers = 18;
    queue.bufs[17] = &frame.vb.vb2_buf;
    frame.vb.flags = 17;
    frame.dma_state = AML_DMA_INPUT_DETACHED;
    aml_recycle_dma_buffers(&context, 0x497511);
    assert(recycled_index == 17);
    frame.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    frame.dma_state = AML_DMA_INPUT_SUBMITTING;
    recycled_index = -1;
    aml_recycle_dma_buffers(&context, 0x497511);
    assert(recycled_index == -1 && frame.dma_state == AML_DMA_INPUT_RELEASED);
    aml_dma_input_detached(&context, &frame);
    assert(recycled_index == 17 && frame.dma_state == AML_DMA_INPUT_IDLE);
    aml_recycle_dma_buffers(&context, 0x497512);
    aml_recycle_dma_buffers(&context, 0x497510);
    aml_recycle_dma_buffers(&context, 0x497511);
    assert(recycled_index == 17);

    puts("PASS: V4L2 retires aborted hardware before returning buffers and preserves healthy reset");
    puts("PASS: secure OUTPUT drains borrowed DMA during streamoff and recycles the full index");
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror', str(program),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
