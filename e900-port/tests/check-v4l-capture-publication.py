#!/usr/bin/env python3
"""Exercise enqueue publication and capture restart against attempted dequeue."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/amvdec_ports/aml_vcodec_dec.c'
fixture = next(row for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

STUBS = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

typedef unsigned long ulong;
#define AML_STATE_INIT 1
#define AML_STATE_ABORT 9
#define V4L_CAP_BUFF_IN_DEC 1u
#define V4L_CAP_BUFF_IN_M2M 2u
#define V4L2_TYPE_IS_OUTPUT(type) ((type) == 1)
#define v4l_dbg(...) ((void)0)
#define vb2_get_drv_priv(q) ((q)->ctx)

struct vdec_v4l2_buffer { unsigned int index; };
struct vb2_v4l2_buffer { struct vdec_v4l2_buffer frame; };
struct vb2_buffer { unsigned int index; };
struct aml_video_dec_buf {
    int used, que_in_m2m, queued_in_vb2, queued_in_v4l2, ready_to_display;
};
struct aml_vcodec_ctx {
    int state, locked, capture_stopped, has_receive_eos;
    int buf_used_count;
    struct { unsigned int in, out, dec, seq[2]; } cap_pool;
    struct { void *m2m_ctx; } fh;
    void *m2m_ctx;
    struct vb2_v4l2_buffer *pending;
};
struct vb2_queue { int type; struct aml_vcodec_ctx *ctx; };

static int interrupt_dequeue, dequeue_on_unlock, stop_probe, ready_checks;
static int get_fb_from_queue(struct aml_vcodec_ctx *ctx, struct vdec_v4l2_buffer **out);

static ulong aml_vcodec_ctx_lock(struct aml_vcodec_ctx *ctx)
{
    assert(!ctx->locked);
    ctx->locked = 1;
    return 3;
}
static void aml_vcodec_ctx_unlock(struct aml_vcodec_ctx *ctx, ulong flags)
{
    struct vdec_v4l2_buffer *out;
    assert(ctx->locked && flags == 3);
    ctx->locked = 0;
    if (dequeue_on_unlock) {
        dequeue_on_unlock = 0;
        assert(get_fb_from_queue(ctx, &out) == 0);
    }
}
static void v4l2_m2m_buf_queue(struct aml_vcodec_ctx *ctx, struct vb2_v4l2_buffer *buf)
{
    struct vdec_v4l2_buffer *out;
    assert(!ctx->pending);
    ctx->pending = buf;
    if (!interrupt_dequeue)
        return;
    interrupt_dequeue = 0;
    if (ctx->locked)
        dequeue_on_unlock = 1;
    else
        assert(get_fb_from_queue(ctx, &out) == 0);
}
static void v4l2_m2m_set_dst_buffered(void *ctx, int buffered)
{
    assert(ctx && buffered);
}
static void aml_check_dpb_ready(struct aml_vcodec_ctx *ctx)
{
    assert(!ctx->locked && ctx->cap_pool.in >= 1);
    ++ready_checks;
}
static void aml_vdec_stop_input(struct aml_vcodec_ctx *ctx, struct vb2_queue *q)
{
    assert(ctx == q->ctx && q->type == 1);
}
static void aml_vdec_reset(struct aml_vcodec_ctx *ctx)
{
    struct vdec_v4l2_buffer *out;
    assert(!ctx->locked);
    stop_probe = get_fb_from_queue(ctx, &out);
}
'''

CHECKS = r'''
int main(void)
{
    struct aml_vcodec_ctx ctx = {0};
    struct vb2_v4l2_buffer buf = {{1}};
    struct vb2_buffer vb = {1};
    struct aml_video_dec_buf private_buf = {0};
    struct vb2_queue capture = {2, &ctx}, output = {1, &ctx};
    struct vdec_v4l2_buffer *out;
    ctx.fh.m2m_ctx = ctx.m2m_ctx = &ctx;
    ctx.state = AML_STATE_INIT + 1;

    interrupt_dequeue = 1;
    enqueue(&ctx, &private_buf, &vb, &buf);
    assert(!ctx.locked && ctx.cap_pool.in == 1 && ctx.cap_pool.out == 1 && ready_checks == 1);
#ifdef BASELINE
    assert(ctx.cap_pool.seq[0] == (V4L_CAP_BUFF_IN_M2M << 16 | 1u));
#else
    assert(ctx.cap_pool.seq[0] == (V4L_CAP_BUFF_IN_DEC << 16 | 1u));
#endif

    memset(&ctx.cap_pool, 0, sizeof(ctx.cap_pool));
    enqueue(&ctx, &private_buf, &vb, &buf);
    stop(&capture);
#ifdef BASELINE
    assert(stop_probe == 0 && !ctx.pending);
    (void)out;
    assert(start(&output, 1) == 0);
    puts("REPRODUCED: dequeue can precede queue publication and run during capture reset");
#else
    assert(stop_probe < 0 && ctx.pending == &buf && !ctx.cap_pool.out);
    /* Model the old capture queue being drained before a new QBUF. */
    ctx.pending = NULL;
    memset(&ctx.cap_pool, 0, sizeof(ctx.cap_pool));
    enqueue(&ctx, &private_buf, &vb, &buf);
    assert(start(&output, 1) == 0 && get_fb_from_queue(&ctx, &out) < 0);
    assert(start(&capture, 1) == 0 && get_fb_from_queue(&ctx, &out) == 0);
    assert(out == &buf.frame && !ctx.pending && !ctx.locked);
    puts("PASS: capture publication is serialized, and only capture restart reopens dequeue");
#endif
    return 0;
}
'''


def extract(source):
    first = source.index('\tflags = aml_vcodec_ctx_lock(ctx);', source.index('int get_fb_from_queue('))
    last = source.index('\n\tdst_buf = v4l2_m2m_next_dst_buf(', first)
    guard = source[first:last]
    first = source.index('\tctx->cap_pool.dec++;', last)
    last = source.index('\n\tv4l2_m2m_dst_buf_remove(', first)
    handoff = source[first:last]
    fn = source.index('static void vb2ops_vdec_buf_queue(')
    first = source.index('\n\t\t\tv4l2_m2m_buf_queue(', fn)
    if '/* Publish the queue entry' in source[fn:first]:
        first = source.index('\n\t\t\tflags = aml_vcodec_ctx_lock(ctx);', fn)
    last = source.index('\n\t\t} else if', first)
    enqueue = source[first:last].replace('v4l2_m2m_buf_queue(ctx->m2m_ctx, vb2_v4l2);',
                                         'v4l2_m2m_buf_queue(ctx, vb2_v4l2);')
    first = source.index('static int vb2ops_vdec_start_streaming(')
    last = source.index('\nstatic void aml_vdec_stop_input(', first)
    start = source[first:last].replace('vb2ops_vdec_start_streaming', 'start').replace(
        '\n\tctx->has_receive_eos = false;', '\n\t(void)count;\n\tctx->has_receive_eos = 0;')
    first = source.index('\tif (V4L2_TYPE_IS_OUTPUT(q->type))', source.index('static void vb2ops_vdec_stop_streaming('))
    last = source.index('\n\tif (ctx->state == AML_STATE_ABORT)', first)
    return r'''
static int get_fb_from_queue(struct aml_vcodec_ctx *ctx, struct vdec_v4l2_buffer **out)
{
    ulong flags;
    struct vb2_buffer *dst_buf, index;
''' + guard + r'''
    if (!ctx->pending) {
        aml_vcodec_ctx_unlock(ctx, flags);
        return -1;
    }
    *out = &ctx->pending->frame;
    index.index = (*out)->index;
    dst_buf = &index;
''' + handoff + r'''
    ctx->pending = NULL;
    aml_vcodec_ctx_unlock(ctx, flags);
    return 0;
}
static void enqueue(struct aml_vcodec_ctx *ctx, struct aml_video_dec_buf *buf,
                    struct vb2_buffer *vb, struct vb2_v4l2_buffer *vb2_v4l2)
{
    ulong flags;
    (void)flags;
''' + enqueue + '\n}\n' + start + r'''
static void stop(struct vb2_queue *q)
{
    struct aml_vcodec_ctx *ctx = q->ctx;
''' + source[first:last] + '\n}\n'


with tempfile.TemporaryDirectory(prefix='e900-v4l-capture-publication-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0065-')
        if candidate:
            old = driver.read_text()
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if candidate:
            new = driver.read_text()
            break
    for baseline, source in [(True, old), (False, new)]:
        test = root / 'test.c'
        test.write_text(STUBS + extract(source) + CHECKS)
        binary = root / 'test'
        flags = ['-DBASELINE'] if baseline else []
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags, str(test),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
