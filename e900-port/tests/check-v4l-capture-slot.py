#!/usr/bin/env python3
"""Exercise capture buffer lookup with QBUF order different from its index."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
PREFIX = 'drivers/frame_provider/decoder/'
SOURCES = ['h265/vh265.c', 'vp9/vvp9.c', 'vav1/vav1.c']
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())

STUBS = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define FRAME_BUFFERS 4
#define MAX_REF_PIC_NUM FRAME_BUFFERS
#define INVALID_IDX (-1)
#define V4L_CAP_BUFF_IN_DEC 1
#define V4L_CAP_BUFF_IN_M2M 2
#define pr_err(...) ((void)0)
#define lock_buffer_pool(pool, flags) do { assert(!(pool)->locked); (flags) = (pool)->locked = 1; } while (0)
#define unlock_buffer_pool(pool, flags) do { assert((pool)->locked && (flags)); (pool)->locked = 0; } while (0)

typedef unsigned long ulong;
typedef unsigned int u32;
struct PIC_s {
    int index, width, height, cma_alloc_addr, output_mark, referenced, output_ready, vf_ref;
};
typedef struct PIC_BUFFER_CONFIG_s {
    int index, vf_ref, cma_alloc_addr, y_crop_width, y_crop_height;
    int use_external_reference_buffers, y_buffer, u_buffer, v_buffer, store_buf_adr[3];
} PIC_BUFFER_CONFIG;
typedef struct RefCntBuffer_s { int ref_count; PIC_BUFFER_CONFIG buf; } RefCntBuffer;
struct pool { RefCntBuffer frame_bufs[FRAME_BUFFERS]; int locked; };
struct v4l_buff_pool { int in; u32 seq[FRAME_BUFFERS]; };
struct aml_vcodec_ctx { struct v4l_buff_pool cap_pool; };
struct hevc_state_s {
    struct PIC_s *m_PIC[FRAME_BUFFERS];
    struct aml_vcodec_ctx *v4l2_ctx;
    int pic_w, pic_h;
};
struct VP9Decoder_s {
    struct VP9_Common_s { struct pool *buffer_pool; } common;
    struct aml_vcodec_ctx *v4l2_ctx;
    int frame_width, frame_height;
};
typedef struct AV1_Common_s { struct pool *buffer_pool; } AV1_COMMON;
struct AV1HW_s {
    AV1_COMMON common;
    struct aml_vcodec_ctx *v4l2_ctx;
    int frame_width, frame_height, used_buf_num, buffer_wrap[FRAME_BUFFERS];
};
static int alloc_fails, attempts, capture_index;
static int alloc_pic(void *hw, PIC_BUFFER_CONFIG *pic)
{
    assert(hw);
    ++attempts;
    if (alloc_fails)
        return -1;
    pic->cma_alloc_addr = 1;
    return 0;
}
#define v4l_alloc_and_config_pic alloc_pic
static int v4l_alloc_buf(struct hevc_state_s *hw, struct PIC_s *pic)
{
    assert(hw && pic);
    ++attempts;
    return alloc_fails ? -1 : 0;
}
#define v4l_config_pic(hw, pic) ((void)(pic))
#define set_canvas(hw, pic) ((void)(pic))
#define init_pic_list_hw(hw) ((void)(hw))
'''

CHECKS = r'''
static void check_order(int capture, int slot)
{
    struct aml_vcodec_ctx ctx = {{1, {V4L_CAP_BUFF_IN_DEC << 16 | capture}}};
    struct PIC_s pic = {.index = capture, .width = 10, .height = 10, .cma_alloc_addr = 1};
    struct hevc_state_s hevc = {.v4l2_ctx = &ctx, .pic_w = 10, .pic_h = 10};
    struct pool pool = {0};
    struct VP9Decoder_s vp9 = {{&pool}, &ctx, 10, 10};
    struct AV1HW_s av1 = {{&pool}, &ctx, 10, 10, FRAME_BUFFERS, {0}};
    int expect = capture;
#ifdef BASELINE
    expect = capture ? INVALID_IDX : capture;
#endif
    attempts = 0;
    hevc.m_PIC[capture] = &pic;
    assert(find_hevc(&hevc) == (expect < 0 ? NULL : &pic));
    pool.frame_bufs[capture].buf.cma_alloc_addr = 1;
    pool.frame_bufs[capture].buf.index = capture;
    assert(find_vp9(&vp9) == expect);
    assert(!pool.locked && pool.frame_bufs[capture].ref_count == (expect >= 0));

    memset(&pool, 0, sizeof(pool));
    av1.buffer_wrap[slot] = capture;
    pool.frame_bufs[slot].buf = (PIC_BUFFER_CONFIG){
        .index = slot, .cma_alloc_addr = 1, .use_external_reference_buffers = 1,
        .store_buf_adr = {31, 32, 33}
    };
#ifdef BASELINE
    assert(find_av1(&av1) == (slot ? INVALID_IDX : slot));
#else
    assert(find_av1(&av1) == slot);
    assert(pool.frame_bufs[slot].ref_count == 1);
    assert(!pool.frame_bufs[slot].buf.use_external_reference_buffers);
    assert(pool.frame_bufs[slot].buf.y_buffer == 31 && pool.frame_bufs[slot].buf.u_buffer == 32);
    assert(pool.frame_bufs[slot].buf.v_buffer == 33);

    ctx.cap_pool.seq[0] = V4L_CAP_BUFF_IN_DEC << 16 | 0xffff;
    assert(!find_hevc(&hevc) && find_vp9(&vp9) == INVALID_IDX);
#endif
    assert(!attempts && !pool.locked);
}

#ifndef BASELINE
static void check_new_av1(void)
{
    struct aml_vcodec_ctx ctx = {{1, {V4L_CAP_BUFF_IN_M2M << 16 | 3}}};
    struct pool pool = {0};
    struct AV1HW_s av1 = {{&pool}, &ctx, 10, 10, 2, {0, 1, 2, 3}};
    pool.frame_bufs[0].buf.cma_alloc_addr = 1;
    pool.frame_bufs[1].buf.index = 1;
    capture_index = 3;
    attempts = 0;
    alloc_fails = 1;
    assert(find_av1(&av1) == INVALID_IDX && av1.buffer_wrap[1] == 1);
    alloc_fails = 0;
    assert(find_av1(&av1) == 1 && av1.buffer_wrap[1] == 3);
    assert(!pool.frame_bufs[0].ref_count && pool.frame_bufs[1].ref_count == 1);

    assert(find_av1(&av1) == INVALID_IDX && attempts == 2);
    assert(!pool.locked);
}
#endif

int main(void)
{
    check_order(0, 0);
    check_order(3, 2);
#ifdef BASELINE
    puts("REPRODUCED: out-of-order capture entries miss the bound HEVC, VP9 and AV1 slots");
#else
    check_new_av1();
    puts("PASS: HEVC, VP9 and AV1 reuse the bound capture slot and reserve the selected AV1 frame");
#endif
    return 0;
}
'''


def get_function(source, signature):
    start = source.index(signature)
    end = source.index('\n}\n', start) + 3
    return source[start:end]


def extract(hevc, vp9, av1):
    start = hevc.index('\tfor (i = 0; i < pool->in; ++i)', hevc.index('static struct PIC_s *v4l_get_new_pic('))
    end = hevc.index('\n\tif (new_pic == NULL)', start)
    hevc = '''
static struct PIC_s *find_hevc(struct hevc_state_s *hevc)
{
    struct v4l_buff_pool *pool = &hevc->v4l2_ctx->cap_pool;
    struct PIC_s *new_pic = NULL, *pic = NULL;
    int i;
''' + hevc[start:end] + '\n    return new_pic;\n}\n'
    vp9 = get_function(vp9, 'static int v4l_get_free_fb(').replace('v4l_get_free_fb(', 'find_vp9(')
    select = get_function(av1, 'static int v4l_get_free_fb(').replace('v4l_get_free_fb(', 'find_av1(')
    wrap = 'hw->buffer_wrap[i] = fb->buf_idx;'
    publication = ''
    if wrap in av1:
        publication = 'int i = pic->index;\n    struct { int buf_idx; } value = {capture_index}, *fb = &value;\n    '
        publication += av1[av1.index(wrap):av1.index('\n', av1.index(wrap))]
    else:
        publication = '(void)hw;\n    (void)capture_index;'
    return hevc + vp9 + '''
#undef v4l_alloc_and_config_pic
static int v4l_alloc_and_config_pic(struct AV1HW_s *hw, PIC_BUFFER_CONFIG *pic)
{
    if (alloc_pic(hw, pic))
        return -1;
    {
    ''' + publication + '''
    }
    return 0;
}
''' + get_function(av1, 'static int get_free_fb_idx(') + select


with tempfile.TemporaryDirectory(prefix='e900-v4l-capture-slot-') as folder:
    root = Path(folder)
    paths = [PREFIX + source for source in SOURCES]
    for path in paths:
        row = next(row for row in fixtures if row['repo'] == 'CoreELEC/media_modules-aml'
                   and row['path'] == path)
        data = (AUDIT / 'sources' / path.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256'], path
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def load():
        return [(root / path).read_text() for path in paths]

    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0064-')
        if candidate:
            old = load()
        includes = [f'--include={path}' for path in paths if f'+++ b/{path}\n' in patch.read_text()]
        if includes:
            subprocess.run(['git', 'apply', *includes, str(patch)], cwd=root, check=True)
        if candidate:
            new = load()
            break

    for baseline, sources in [(True, old), (False, new)]:
        test = root / 'test.c'
        test.write_text(STUBS + extract(*sources) + CHECKS)
        flags = ['-DBASELINE'] if baseline else []
        binary = root / 'test'
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags, str(test),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
