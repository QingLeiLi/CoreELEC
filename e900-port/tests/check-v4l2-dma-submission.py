#!/usr/bin/env python3
"""Check secure input ownership through allocation, submission, and ucode failure."""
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
INPUT = 'drivers/frame_provider/decoder/utils/vdec_input.c'
ADAPT = PORTS + 'aml_vcodec_adapt.c'
V4L2 = PORTS + 'aml_vcodec_dec.c'
HEVC = PORTS + 'decoder/vdec_hevc_if.c'
UTIL = PORTS + 'aml_vcodec_util.h'
SOURCES = (INPUT, ADAPT, V4L2, HEVC, UTIL)
fixtures = {row['path']: row['sha256']
            for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
            if row['repo'] == 'CoreELEC/media_modules-aml'}

with tempfile.TemporaryDirectory(prefix='e900-v4l2-dma-submit-') as folder:
    root = Path(folder)
    for name in SOURCES:
        data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[name]
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if any(f'+++ b/{name}\n' in patch.read_text() for name in SOURCES):
            subprocess.run(['git', 'apply', *[f'--include={name}' for name in SOURCES],
                            str(patch)], cwd=root, check=True)
        if patch.name.startswith('0049-'):
            break

    source = (root / INPUT).read_text()
    secure = source[source.index('int vdec_input_add_chunk('):source.index('\n\tif ((vdec->hdr10p_data_valid')]
    # Omit the non-secure allocation branch from this fault injection.
    secure, count = re.subn(r'\tif \(!secure\) \{.*?\n\t\}\n\n(?=\tchunk =)', '', secure, flags=re.S)
    assert count == 1
    dma_entry = source[source.index('int vdec_input_add_frame_with_dma('):
                       source.index('EXPORT_SYMBOL(vdec_input_add_frame_with_dma);')]
    adapter = (root / ADAPT).read_text()
    fwrite = adapter[adapter.index('int vdec_vframe_write_with_dma('):
                     adapter.index('void aml_decoder_flush(')]
    hevc = (root / HEVC).read_text()
    parse = hevc[hevc.index('static int parse_stream_ucode_dma('):
                 hevc.index('static int parse_stream_cpu(')]
    v4l = (root / V4L2).read_text()
    worker = v4l[v4l.index('\tsrc_buf_info->error = false;'):
                 v4l.index('\t} else if (res_chg) {')]
    probe = v4l[v4l.index('\tatomic_set(&buf->dma_state, AML_DMA_INPUT_SUBMITTING);'):
                v4l.index('\tif (vdec_if_get_param(ctx, GET_PARAM_PIC_INFO, &ctx->picinfo))')]
    completion = v4l[v4l.index('enum aml_dma_input_state {'):
                     v4l.index('static void aml_vdec_worker(')]
    util = (root / UTIL).read_text()
    handle = util[util.index('#define BUFF_IDX('):util.index('struct aml_vcodec_mem {')]

    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef unsigned long ulong;
typedef uint32_t u32;
typedef uint64_t u64;
typedef uint8_t u8;
typedef void (*chunk_free)(void *, u32);
struct vdec_s { int secure; u64 timestamp; };
struct vdec_input_s { struct vdec_s *vdec; };
struct vframe_chunk_s { int unused; };
struct vframe_block_list_s { u32 handle; };
struct aml_vcodec_mem { ulong addr; u64 timestamp; u32 model; int index; bool dma_submitted; };
struct aml_vcodec_ctx { bool is_drm_mode, param_sets_from_ucode, is_out_stream_off; void *m2m_ctx; };
struct aml_vdec_adapt { struct vdec_s *vdec; struct aml_vcodec_ctx *ctx; };
struct vdec_hevc_inst {
    struct aml_vdec_adapt vdec;
    struct { struct { int dpb_sz; } dec; } *vsi;
    int comp;
};
enum { VB2_MEMORY_DMABUF = 1 };
enum vb2_buffer_state { VB2_BUF_STATE_ACTIVE, VB2_BUF_STATE_DONE, VB2_BUF_STATE_ERROR };
struct vb2_v4l2_buffer { struct { int state; } vb2_buf; };
struct aml_video_dec_buf { bool error; int dma_state; struct vb2_v4l2_buffer vb; };
struct vb2_queue { unsigned int num_buffers; struct vb2_v4l2_buffer *bufs[18]; };
static struct vb2_queue queue = { .num_buffers = 18 };
static struct vdec_s decoder = { .secure = 1 };
static struct vdec_input_s input = { &decoder };
static struct aml_vcodec_ctx context = { .is_drm_mode = true };
static struct aml_vdec_adapt adapt = { &decoder, &context };
static typeof(*((struct vdec_hevc_inst *)0)->vsi) seq;
static struct vdec_hevc_inst inst = { .vdec = { &decoder, &context }, .vsi = &seq };
static struct vframe_block_list_s block;
static int fail_chunk, fail_block, force_decode_error, fail_parse, blocks, waits, removes;
static int slow_input;
static bool early_callback, in_source_queue;
#define GFP_KERNEL 0
#define HEVC_PADDING_SIZE 32
#define MIN_FRAME_PADDING_SIZE 8
#define PAGE_ALIGN(size) (((size) + 4095) & ~4095UL)
#define pr_err(...) ((void)0)
#define v4l_dbg(...) ((void)0)
#define READ_ONCE(x) (x)
#define V4L2_BUF_TYPE_VIDEO_OUTPUT 0
#define container_of(p, type, member) ((type *)((char *)(p) - offsetof(type, member)))
static void atomic_set(int *state, int to) { *state = to; }
static int atomic_cmpxchg(int *state, int from, int to)
{
    int before = *state;
    if (before == from)
        *state = to;
    return before;
}
static bool vdec_secure(struct vdec_s *v) { return v->secure; }
static void *kzalloc(size_t size, int flags) { (void)flags; return fail_chunk ? NULL : calloc(1, size); }
static void kfree(void *p) { free(p); }
static struct vframe_block_list_s *vdec_input_alloc_new_block(struct vdec_input_s *in,
        ulong address, int size, chunk_free cb, void *priv)
{
    assert(in == &input && address && size && cb && priv == &context);
    if (fail_block)
        return NULL;
    ++blocks;
    return &block;
}
''' + secure + r'''
    (void)flags; (void)need_pading_size;
    assert(secure && block && block->handle == handle);
    kfree(chunk);
    return count;
}
''' + dma_entry + handle + r'''
static void vdec_set_timestamp(struct vdec_s *v, u64 timestamp) { v->timestamp = timestamp; }
void aml_recycle_dma_buffers(struct aml_vcodec_ctx *ctx, u32 handle);
static void vdec_vframe_input_free(void *priv, u32 handle) { aml_recycle_dma_buffers(priv, handle); }
static int vdec_write_vframe_with_dma(struct vdec_s *v, ulong addr, u32 count, u32 id,
                                     chunk_free cb, void *priv)
{
    assert(v == &decoder);
    int ret = vdec_input_add_frame_with_dma(&input, addr, count, id, cb, priv);
    if (early_callback && ret > 0)
        cb(priv, id);
    return ret;
}
static void msleep(int ms) { (void)ms; }
#define msecs_to_jiffies(ms) (ms)
static void wait_for_completion_timeout(int *comp, int timeout)
{
    assert(comp == &inst.comp && timeout == 1000);
    ++waits;
    seq.dec.dpb_sz = !fail_parse;
}
''' + fwrite + parse + r'''
static void v4l2_m2m_src_buf_remove(void *q) { (void)q; in_source_queue = false; ++removes; }
static struct vb2_queue *v4l2_m2m_get_vq(void *q, int type) { (void)q; (void)type; return &queue; }
static struct vb2_v4l2_buffer *to_vb2_v4l2_buffer(struct vb2_v4l2_buffer *vb) { return vb; }
static void v4l2_m2m_buf_done(struct vb2_v4l2_buffer *vb, int state)
{
    assert(!in_source_queue && "DMA completed before source queue removal");
    assert(vb->vb2_buf.state == VB2_BUF_STATE_ACTIVE);
    vb->vb2_buf.state = state;
}
''' + completion + r'''
static int vdec_if_decode(struct aml_vcodec_ctx *ctx, struct aml_vcodec_mem *bs, bool *changed)
{
    assert(ctx == &context && !*changed);
    return force_decode_error ? force_decode_error : vdec_vframe_write_with_dma(&adapt, bs, 128);
}
static int vdec_if_probe(struct aml_vcodec_ctx *ctx, struct aml_vcodec_mem *bs, void *out)
{
    assert(ctx == &context && !out);
    return parse_stream_ucode_dma(&inst, bs, 128);
}
static int submit(struct aml_vcodec_ctx *ctx, struct aml_vcodec_mem buf, struct aml_video_dec_buf *src_buf_info)
{
    bool res_chg = false;
    int ret;
    in_source_queue = true;
''' + worker + r'''
    }
    return ret;
}
static void probe_input(struct aml_vcodec_ctx *ctx, struct aml_vcodec_mem src_mem, struct vb2_v4l2_buffer *vb)
{
    struct aml_video_dec_buf *buf = container_of(vb, struct aml_video_dec_buf, vb);
    int ret;
    in_source_queue = true;
''' + probe + r'''
}

int main(void)
{
    struct aml_vcodec_mem buffer = { .addr = 4096, .model = VB2_MEMORY_DMABUF, .index = 17 };
    struct aml_video_dec_buf src = {0};
    queue.bufs[17] = &src.vb;
    fail_chunk = 1;
    assert(submit(&context, buffer, &src) == -ENOMEM);
    assert(!blocks && src.vb.vb2_buf.state == VB2_BUF_STATE_ERROR && removes == 1);
    fail_chunk = 0;
    fail_block = 1;
    src.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    probe_input(&context, buffer, &src.vb);
    assert(!blocks && !waits && src.vb.vb2_buf.state == VB2_BUF_STATE_ERROR && removes == 2);
    fail_block = 0;
    force_decode_error = -EAGAIN;
    src.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    assert(submit(&context, buffer, &src) == -EAGAIN);
    assert(!blocks && src.vb.vb2_buf.state == VB2_BUF_STATE_ACTIVE && removes == 2);
    force_decode_error = 0;
    assert(submit(&context, buffer, &src) == 128);
    assert(blocks == 1 && (u8)block.handle == 17 && src.vb.vb2_buf.state == VB2_BUF_STATE_ACTIVE && removes == 3);
    vdec_vframe_input_free(&context, block.handle);
    assert(src.vb.vb2_buf.state == VB2_BUF_STATE_DONE);
    src.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    early_callback = true;
    fail_parse = 1;
    probe_input(&context, buffer, &src.vb);
    assert(blocks == 2 && waits == 1 && src.vb.vb2_buf.state == VB2_BUF_STATE_DONE && removes == 4);
    src.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    fail_parse = 0;
    probe_input(&context, buffer, &src.vb);
    assert(blocks == 3 && waits == 2 && src.vb.vb2_buf.state == VB2_BUF_STATE_DONE && removes == 5);
    src.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    assert(submit(&context, buffer, &src) == 128);
    assert(blocks == 4 && src.vb.vb2_buf.state == VB2_BUF_STATE_DONE && removes == 6);
    src.vb.vb2_buf.state = VB2_BUF_STATE_ACTIVE;
    buffer.addr = 0;
    assert(submit(&context, buffer, &src) == -EINVAL);
    assert(blocks == 4 && src.vb.vb2_buf.state == VB2_BUF_STATE_ERROR && removes == 7);
    puts("PASS: DMA rejection returns the buffer; accepted input completes after queue removal in either order");
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
