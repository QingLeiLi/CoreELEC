#!/usr/bin/env python3
"""Exercise a competing capture dequeue at the HEVC and VP9 binding boundary."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
PORTS = 'drivers/amvdec_ports/'
DEC = 'drivers/frame_provider/decoder/'
PATHS = [PORTS + name for name in ('aml_vcodec_dec.c', 'vdec_drv_if.h',
                                   'decoder/vdec_hevc_if.c', 'decoder/vdec_vp9_if.c')]
PATHS += [DEC + name for name in ('utils/vdec_v4l2_buffer_ops.c', 'h265/vh265.c', 'vp9/vvp9.c')]
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())

STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <stdio.h>
typedef unsigned long ulong;
#define AML_STATE_ABORT 9
#define EXPORT_SYMBOL(...)
struct vb2_buffer { unsigned int index; };
struct vdec_v4l2_buffer { unsigned int buf_idx; };
struct aml_vcodec_ctx;
'''

CTX = r'''
struct decoder_if {
    int (*get_param)(unsigned long handle, enum vdec_get_param_type type, void *out);
};
struct aml_vcodec_ctx {
    const struct decoder_if *dec_if;
    unsigned long drv_handle;
    int state, capture_stopped, locked, head, count, marked_used;
    struct aml_vcodec_ctx *m2m_ctx;
    struct vb2_buffer entries[2];
    struct vdec_v4l2_buffer frames[2];
};
static ulong aml_vcodec_ctx_lock(struct aml_vcodec_ctx *ctx)
{
    assert(!ctx->locked);
    ctx->locked = 1;
    return 1;
}
static void aml_vcodec_ctx_unlock(struct aml_vcodec_ctx *ctx, ulong flags)
{
    assert(ctx->locked && flags == 1);
    ctx->locked = 0;
}
static struct vb2_buffer *v4l2_m2m_next_dst_buf(struct aml_vcodec_ctx *ctx)
{
    assert(ctx->locked);
    return ctx->head < ctx->count ? &ctx->entries[ctx->head] : NULL;
}
'''

CHECKS = r'''
typedef int (*acquire)(struct aml_vcodec_ctx *, int, struct vdec_v4l2_buffer **);

static void check(acquire bind, const struct decoder_if *ops)
{
    struct aml_vcodec_ctx ctx = { .dec_if = ops, .count = 2, .entries = {{3}, {7}} };
    struct vdec_v4l2_buffer sentinel = {99}, *out = &sentinel;

    ctx.m2m_ctx = &ctx;
    ctx.drv_handle = (unsigned long)&ctx;

    assert(get_fb_from_queue(&ctx, &out) == 0 && out->buf_idx == 3);
    out = &sentinel;
#ifdef BASELINE
    assert(bind(&ctx, 3, &out) == 0 && out->buf_idx == 7);
    assert(ctx.head == 2 && ctx.marked_used == 2);
#else
    assert(bind(&ctx, 3, &out) == -EAGAIN && out == &sentinel);
    assert(ctx.head == 1 && ctx.marked_used == 1 && !ctx.locked);
    ctx.capture_stopped = 1;
    assert(bind(&ctx, 7, &out) < 0 && out == &sentinel && ctx.head == 1);
    ctx.capture_stopped = 0;
    assert(bind(&ctx, 7, &out) == 0 && out->buf_idx == 7 && ctx.head == 2);
    assert(bind(&ctx, 7, &out) < 0 && ctx.marked_used == 2);
#endif
    assert(!ctx.locked);
}

int main(void)
{
    const struct decoder_if hevc = {hevc_dispatch}, vp9 = {vp9_dispatch};
    check(hevc_bind, &hevc);
    check(vp9_bind, &vp9);
#ifdef BASELINE
    puts("REPRODUCED: a stale HEVC or VP9 selection consumes the next capture buffer");
#else
    puts("PASS: a stale selection leaves the next capture buffer queued for the correct slot");
#endif
    return 0;
}
'''


def extract(sources, baseline):
    core, interface, hevc, vp9, ops, vh265, vvp9 = sources
    first = interface.index('enum vdec_get_param_type {')
    end = interface.index('\n};', first) + 3
    types = interface[first:end]
    if not baseline:
        first = interface.index('struct vdec_capture_request {')
        types += '\n' + interface[first:interface.index('\n};', first) + 3]

    func = 'int get_fb_from_queue(' if baseline else 'static int dequeue_capture_buffer('
    first = core.index(func)
    body = core[first:core.index('\n\tv4l_dbg(ctx, V4L_DEBUG_CODEC_BUFMGR,', first)]
    body = body[:body.index('\n\tstruct vdec_v4l2_buffer *pfb;')] + body[body.index('\n\tflags ='):]

    body += '''
    assert(ctx->locked);
    ctx->frames[ctx->head].buf_idx = dst_buf->index;
    *out_fb = &ctx->frames[ctx->head++];
    ++ctx->marked_used;
    aml_vcodec_ctx_unlock(ctx, flags);
    return 0;
}
'''
    if not baseline:
        first = core.index('int get_fb_from_queue_index(')
        body += core[first:core.index('EXPORT_SYMBOL(get_fb_from_queue);', first)]
    first = ops.index('int vdec_v4l_get_buffer(')
    wrappers = ops[first:ops.index('int vdec_v4l_get_pic_info(', first)]

    code = STUBS + types + CTX + body + wrappers
    for label, driver, codec in [('hevc', hevc, vh265), ('vp9', vp9, vvp9)]:
        first = driver.index('case GET_PARAM_FREE_FRAME_BUFFER:')
        block = driver[first:driver.index('\n\tcase GET_PARAM_PIC_INFO:', first)]
        block = re.sub(r'ret = vdec_(?:hevc|vp9)_get_fb\(inst, out\);',
                       'ret = get_fb_from_queue(inst->ctx, out);', block)
        start = codec.index('static int v4l_alloc_buf(') if label == 'hevc' else (
            codec.rindex('static int v4l_alloc_and_config_pic('))
        first = codec.index('ret = vdec_v4l_get_buffer', start)
        call = codec[first:codec.index('\n', first)]
        code += f'''
static int {label}_dispatch(unsigned long handle, enum vdec_get_param_type type, void *out)
{{
    struct {{ struct aml_vcodec_ctx *ctx; }} instance = {{(void *)handle}}, *inst = &instance;
    int ret = -EINVAL;
    switch (type) {{
''' + block + f'''
    default:
        break;
    }}
    return ret;
}}
static int {label}_bind(struct aml_vcodec_ctx *ctx, int i, struct vdec_v4l2_buffer **out)
{{
    struct {{ void *v4l2_ctx; }} storage = {{ctx}}, *{'hevc' if label == 'hevc' else 'pbi'} = &storage;
    struct vdec_v4l2_buffer *fb = NULL;
    int ret;
    (void)i;
    {call}
    if (!ret)
        *out = fb;
    return ret;
}}
'''
    return code


with tempfile.TemporaryDirectory(prefix='e900-v4l-capture-index-') as folder:
    root = Path(folder)
    for path in PATHS:
        row = next(row for row in fixtures if row['repo'] == 'CoreELEC/media_modules-aml'
                   and row['path'] == path)
        data = (AUDIT / 'sources' / path.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256'], path
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def load():
        return [(root / path).read_text() for path in PATHS]

    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0067-')
        if candidate:
            old = load()
        includes = [f'--include={path}' for path in PATHS if f'+++ b/{path}\n' in patch.read_text()]
        if includes:
            subprocess.run(['git', 'apply', *includes, str(patch)], cwd=root, check=True)
        if candidate:
            new = load()
            break

    for baseline, sources in [(True, old), (False, new)]:
        test = root / 'test.c'
        test.write_text(extract(sources, baseline) + CHECKS)
        binary = root / 'test'
        flags = ['-DBASELINE'] if baseline else []
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags, str(test),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
