#!/usr/bin/env python3
"""Check capture ownership when HEVC header setup or dequeue fails."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
HEVC = 'drivers/frame_provider/decoder/h265/vh265.c'
V4L = 'drivers/amvdec_ports/aml_vcodec_dec.c'
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())


def pinned(name):
    fixture = next(row for row in fixtures if row['repo'] == 'CoreELEC/media_modules-aml'
                   and row['path'] == name)
    data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == fixture['sha256'], name
    return data


STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

typedef unsigned long ulong;
typedef unsigned int u32;

#define AM_MESON_CPU_MAJOR_ID_SM1 0x2b
#define IS_8K_SIZE(w, h) ((w) > 4096 && (h) > 2160)
#define ALIGN(size, n) (((size) + (n) - 1) & ~((n) - 1))
#define MMU_COMPRESS_HEADER_SIZE_4K 0x10000
#define MMU_COMPRESS_HEADER_SIZE_8K 0x20000
#define VF_BUFFER_IDX(i) (i)
#define DRIVER_NAME "hevc"
#define hevc_print(...) ((void)0)
#define DECODER_FATAL_ERROR_NO_MEM 1
#define V4L_CAP_BUFF_IN_M2M 1
#define V4L_CAP_BUFF_IN_DEC 2
#define container_of(ptr, type, member) ((type *)((char *)(ptr) - offsetof(type, member)))

struct vdec_v4l2_buffer {
    int num_planes, buf_idx;
    struct { struct { ulong addr, offset, size, bytes_used; } mem[2]; } m;
};
struct vb2_buffer { unsigned int index; };
struct aml_video_dec_buf { bool used; struct vdec_v4l2_buffer frame_buffer; };
struct v4l_buff_pool { int in, out, dec; u32 seq[2]; };
struct aml_vcodec_ctx {
    int id, buf_used_count, head;
    struct aml_video_dec_buf buffers[2];
    struct vb2_buffer indices[2];
    struct v4l_buff_pool cap_pool;
    struct aml_vcodec_ctx *m2m_ctx;
};
struct PIC_s { int index, width, height; ulong cma_alloc_addr, dw_y_adr, dw_u_v_adr; };
struct header_box { ulong address[2]; unsigned int size[2]; };
struct hevc_state_s {
    int fatal_error, mmu_enable, pic_w, pic_h;
    struct header_box *bmmu_box;
    struct aml_vcodec_ctx *v4l2_ctx;
    struct PIC_s *m_PIC[2];
    struct {
        int used_flag;
        ulong header_addr, header_size, v4l_ref_buf_addr, start_adr;
        ulong luma_size, chroma_addr, chroma_size, size;
    } m_BUF[2];
};
static int fail_header, attempts, frees, configured;
static int get_cpu_major_id(void) { return AM_MESON_CPU_MAJOR_ID_SM1; }

#ifndef BASELINE
static ulong decoder_bmmu_box_get_phy_addr(struct header_box *box, int slot)
{
    return box->address[slot];
}
static void decoder_bmmu_box_free_idx(struct header_box *box, int slot)
{
    assert(box->address[slot]);
    ++frees;
    box->address[slot] = box->size[slot] = 0;
}
#endif
static int decoder_bmmu_box_alloc_buf_phy(struct header_box *box, int slot,
                                          unsigned int size, const char *driver, ulong *out)
{
    assert(driver && size);
    ++attempts;
    if (size > box->size[slot])
        box->address[slot] = box->size[slot] = 0;
    if (fail_header == slot)
        return -ENOMEM;
    if (!box->address[slot])
        box->address[slot] = 0x20000 + size + slot * 0x20000;
    box->size[slot] = size;
    *out = box->address[slot];
    return 0;
}
static void v4l2_m2m_dst_buf_remove(struct aml_vcodec_ctx *ctx)
{
    assert(ctx->head < ctx->cap_pool.in);
    ++ctx->head;
}
static void aml_vcodec_ctx_unlock(struct aml_vcodec_ctx *ctx, ulong flags)
{
    assert(ctx && flags == 1);
}
static void v4l_config_pic(struct hevc_state_s *hevc, struct PIC_s *pic)
{
    assert(pic->cma_alloc_addr);
    assert(!hevc->mmu_enable || hevc->m_BUF[pic->index].header_addr);
    ++configured;
}
static void init_pic_list_hw(struct hevc_state_s *hevc) { assert(hevc); }
'''

CHECKS = r'''
static void start(struct aml_vcodec_ctx *ctx, int ready)
{
    int i;
    fail_header = -1;
    attempts = frees = configured = 0;
    ctx->m2m_ctx = ctx;
    ctx->cap_pool.in = ready;
    for (i = 0; i < 2; ++i) {
        ctx->indices[i].index = i;
        ctx->cap_pool.seq[i] = V4L_CAP_BUFF_IN_M2M << 16 | i;
        ctx->buffers[i].frame_buffer = (struct vdec_v4l2_buffer){
            .buf_idx = i, .num_planes = i + 1,
            .m = {.mem = {{.addr = 100, .offset = 25, .size = 50},
                          {.addr = 200, .size = 25}}},
        };
    }
}

static void check_queued(void)
{
    struct aml_vcodec_ctx ctx = {0};
    struct header_box box = {{0}, {0}};
    struct PIC_s pics[2] = {{.index = 0}, {.index = 1}};
    struct hevc_state_s hevc = {
        .mmu_enable = 1, .pic_w = 3840, .pic_h = 2160,
        .bmmu_box = &box, .v4l2_ctx = &ctx, .m_PIC = {&pics[0], &pics[1]},
    };
    start(&ctx, 2);
    fail_header = 0;
#ifdef BASELINE
    assert(acquire(&hevc) == &pics[1]);
    assert(ctx.head == 2 && ctx.buf_used_count == 2);
    assert(ctx.buffers[0].used && !pics[0].cma_alloc_addr);
#else
    assert(!acquire(&hevc));
    assert(!ctx.head && !ctx.buf_used_count && !ctx.cap_pool.out && !ctx.cap_pool.dec);
    assert(!ctx.buffers[0].used && !ctx.buffers[1].used && !configured && attempts == 1);
    assert(!pics[0].cma_alloc_addr && !box.address[0]);

    fail_header = -1;
    assert(acquire(&hevc) == &pics[0]);
    assert(ctx.head == 1 && ctx.buf_used_count == 1 && ctx.cap_pool.out == 1 && ctx.cap_pool.dec == 1);
    assert(ctx.buffers[0].used && !ctx.buffers[1].used && configured == 1);
    assert(pics[0].cma_alloc_addr == (ulong)&ctx.buffers[0].frame_buffer);
    assert(hevc.m_BUF[0].header_addr && hevc.m_BUF[0].header_size == MMU_COMPRESS_HEADER_SIZE_4K);
    assert(pics[0].dw_y_adr == 100 && pics[0].dw_u_v_adr == 125);
#endif
}

#ifndef BASELINE
static void check_dequeue(int old, int resize, int fail, int mmu)
{
    struct aml_vcodec_ctx ctx = {0};
    struct header_box box = {{0}, {0}};
    struct PIC_s pic = {.index = 1};
    struct hevc_state_s hevc = {
        .mmu_enable = mmu, .pic_w = resize ? 7680 : 3840, .pic_h = resize ? 4320 : 2160,
        .bmmu_box = &box, .v4l2_ctx = &ctx,
    };

    start(&ctx, 0);
    if (old) {
        hevc.m_BUF[1].header_addr = box.address[1] = 0x40000;
        hevc.m_BUF[1].header_size = box.size[1] = MMU_COMPRESS_HEADER_SIZE_4K;
    }
    if (fail)
        fail_header = 1;
    assert(v4l_alloc_buf(&hevc, &pic) == (fail ? -ENOMEM : -EAGAIN));
    assert(!ctx.buf_used_count && !ctx.head && !pic.cma_alloc_addr);
    assert(attempts == mmu);
    assert(frees == (mmu && !fail && (!old || resize)));
    assert(!!box.address[1] == (old && !resize));
    assert(hevc.m_BUF[1].header_addr == box.address[1]);
    assert(hevc.m_BUF[1].header_size == box.size[1]);

    ctx.head = 1;
    ctx.cap_pool.in = 2;
    fail_header = -1;
    assert(!v4l_alloc_buf(&hevc, &pic));
    assert(ctx.head == 2 && ctx.buf_used_count == 1 && ctx.buffers[1].used);
    assert(pic.cma_alloc_addr == (ulong)&ctx.buffers[1].frame_buffer);
    assert(pic.dw_y_adr == 100 && pic.dw_u_v_adr == 200);
    assert(!!hevc.m_BUF[1].header_addr == mmu);
}
#endif

int main(void)
{
    check_queued();
#ifdef BASELINE
    puts("REPRODUCED: HEVC loses the capture buffer when the compression header fails");
#else
    check_dequeue(0, 0, 0, 1);
    check_dequeue(1, 0, 0, 1);
    check_dequeue(1, 1, 0, 1);
    check_dequeue(1, 1, 1, 1);
    check_dequeue(0, 0, 0, 0);
    puts("PASS: HEVC capture ownership is preserved on allocation failure and empty dequeue");
#endif
    return 0;
}
'''


def extract(hevc, v4l):
    start = v4l.index('\tdst_buf_info->used = true;', v4l.index('int get_fb_from_queue('))
    end = v4l.index('EXPORT_SYMBOL(get_fb_from_queue);', start)
    handoff = r'''
static int vdec_v4l_get_buffer(struct aml_vcodec_ctx *ctx, struct vdec_v4l2_buffer **out_fb)
{
    struct vb2_buffer *dst_buf;
    struct aml_video_dec_buf *dst_buf_info, *info;
    struct vdec_v4l2_buffer *pfb;
    ulong flags = 1;

    if (ctx->head == ctx->cap_pool.in)
        return -EAGAIN;
    dst_buf_info = &ctx->buffers[ctx->head];
    dst_buf = &ctx->indices[ctx->head];
    pfb = &dst_buf_info->frame_buffer;
''' + v4l[start:end].replace('\n\tctx->cap_pool.dec++;',
                            '\n\tassert(info == dst_buf_info);\n\tctx->cap_pool.dec++;', 1)
    start = hevc.index('static int v4l_alloc_buf(')
    alloc = hevc[start:hevc.index('static int alloc_buf(', start)]
    start = hevc.index('\n\t\tcase V4L_CAP_BUFF_IN_M2M:', hevc.index('static struct PIC_s *v4l_get_new_pic('))
    end = hevc.index('\n\t\tdefault:', start)
    choice = r'''
static struct PIC_s *acquire(struct hevc_state_s *hevc)
{
    struct v4l_buff_pool *pool = &hevc->v4l2_ctx->cap_pool;
    struct PIC_s *new_pic = NULL, *pic;
    int i;
    for (i = 0; i < pool->in; ++i) {
        u32 index = pool->seq[i] & 0xffff;

        switch (pool->seq[i] >> 16) {
''' + hevc[start:end] + r'''
        default:
            break;
        }
        if (new_pic)
            break;
    }
    return new_pic;
}
'''
    return handoff + alloc + choice


with tempfile.TemporaryDirectory(prefix='e900-hevc-capture-header-') as folder:
    root = Path(folder)
    hevc = root / HEVC
    hevc.parent.mkdir(parents=True)
    hevc.write_bytes(pinned(HEVC))
    v4l = pinned(V4L).decode()
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0063-')
        if candidate:
            old = hevc.read_text()
        if f'+++ b/{HEVC}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={HEVC}', str(patch)], cwd=root, check=True)
        if candidate:
            new = hevc.read_text()
            break
    for baseline, source in [(True, old), (False, new)]:
        test = root / 'test.c'
        test.write_text(STUBS + extract(source, v4l) + CHECKS)
        flags = ['-DBASELINE'] if baseline else []
        binary = root / 'test'
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
