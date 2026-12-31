#!/usr/bin/env python3
"""Exercise the AV1 submit and reference rollback branches from pinned source."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
PREFIX = 'drivers/frame_provider/decoder/vav1/'
NAMES = ('vav1.c', 'av1_bufmgr.c', 'av1_global.h')
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())

STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#define MV_BUFFER_NUM 2
#define MV_BUFFER_IDX(i) (i)
#define REF_FRAMES 3
#define INTER_REFS_PER_FRAME 2
#define INVALID_IDX (-1)
#define debug 0
#define AV1_DEBUG_BUFMGR_MORE 1
#define av1_print(...) ((void)0)
#define pr_info(...) ((void)0)
#define pr_err(...) ((void)0)
#define ATRACE_COUNTER(...) ((void)0)
#define lock_buffer_pool(pool, flags) ((flags) = lock(pool))
#define unlock_buffer_pool(pool, flags) unlock(pool, flags)
#define AML

enum { HEVC_DEC_STATUS_REG, AOM_AV1_DECODE_SLICE, AOM_AV1_DISCARD_NAL };
typedef struct PIC_BUFFER_CONFIG_s {
    int index, mv_buf_index, y_crop_width, y_crop_height;
    unsigned long mpred_mv_wr_start_addr;
} PIC_BUFFER_CONFIG;
typedef struct frame {
    PIC_BUFFER_CONFIG buf;
    int ref_count;
    struct raw { void *data, *priv; size_t size; } raw_frame_buffer;
} RefCntBuffer;
typedef struct { int locked; void *cb_priv; } BufferPool;
typedef struct AV1_Common_s {
    BufferPool *buffer_pool;
    RefCntBuffer *cur_frame, *ref_frame_map[REF_FRAMES], *next_ref_frame_map[REF_FRAMES];
    int remapped_ref_idx[INTER_REFS_PER_FRAME];
    int cur_fb_idx_mmu, cur_fb_idx_mmu_dw;
} AV1_COMMON;
typedef struct {
    AV1_COMMON *common;
    int hold_ref_buf, seen_frame_header, need_resync;
} AV1Decoder;
struct AV1HW_s {
    int has_keyframe, one_compressed_data_done, mmu_enable, double_write_mode, dw_mmu_enable;
    struct { unsigned long start_adr; int size, used_flag; } m_mv_BUF[MV_BUFFER_NUM];
    AV1_COMMON common;
    AV1Decoder *pbi;
    void *bmmu_box, *mmu_box, *mmu_box_dw, *frame_mmu_map_addr, *dw_frame_mmu_map_addr;
    int buffer_wrap[2];
    struct { struct { int bit_depth; } p; } aom_param;
};

enum { NONE, MV, MAIN, DW };
static int failure, mv_buf_dynamic_alloc = 1;
static int decoded, discarded, main_allocs, main_frees, dw_allocs, mv_frees;
#ifndef BASELINE
static int current_releases;
#endif

static int cal_mv_buf_size(struct AV1HW_s *hw, int width, int height)
{
    assert(hw && width == 1920 && height == 1080);
    return 0x10000;
}
static int alloc_mv_buf(struct AV1HW_s *hw, int i, int size)
{
    if (failure == MV)
        return -EIO;
    hw->m_mv_BUF[i].size = size;
    hw->m_mv_BUF[i].start_adr = 0x10000;
    return 0;
}
#ifndef BASELINE
static void decoder_bmmu_box_free_idx(void *box, int index)
{
    assert(box && index == 0);
    ++mv_frees;
}
#endif
static int av1_alloc_mmu(struct AV1HW_s *hw, int index, int w, int h, int depth, void *map)
{
    assert(hw && index == 1 && w == 1920 && h == 1080 && depth == 10 && map);
    ++main_allocs;
    return failure == MAIN ? -ENOMEM : 0;
}
#ifdef AOM_AV1_MMU_DW
static int av1_alloc_mmu_dw(struct AV1HW_s *hw, int index, int w, int h, int depth, void *map)
{
    assert(hw && index == 1 && w == 1920 && h == 1080 && depth == 10 && map);
    ++dw_allocs;
    return failure == DW ? -EIO : 0;
}
#ifndef BASELINE
static void decoder_mmu_box_free_idx(void *box, int index)
{
    assert(box && index == 3);
    ++main_frees;
}
#endif
#endif
static void WRITE_VREG(int reg, int command)
{
    assert(reg == HEVC_DEC_STATUS_REG);
    if (command == AOM_AV1_DECODE_SLICE)
        ++decoded;
    else {
        assert(command == AOM_AV1_DISCARD_NAL);
        ++discarded;
    }
}
#ifndef BASELINE
static unsigned long lock(BufferPool *pool)
{
    assert(!pool->locked);
    pool->locked = 1;
    return 17;
}
static void unlock(BufferPool *pool, unsigned long flags)
{
    assert(pool->locked && flags == 17);
    pool->locked = 0;
}
static int release_fb_cb(void *priv, struct raw *raw) { assert(priv && raw); return 0; }
static void av1_release_buf(AV1Decoder *pbi, RefCntBuffer *buf)
{
    assert(pbi->common->buffer_pool->locked && buf == pbi->common->cur_frame);
    ++current_releases;
}
#endif
'''

CHECKS = r'''
static void check_picture(int fault, int mmu, int dw, int dynamic)
{
    BufferPool pool = {.cb_priv = &pool};
    RefCntBuffer current = {.buf = {1, -1, 1920, 1080, 0}, .ref_count = 3};
    RefCntBuffer previous = {.ref_count = 2};
    struct AV1HW_s hw = {
        .has_keyframe = 1, .mmu_enable = mmu, .dw_mmu_enable = dw,
        .frame_mmu_map_addr = &hw, .dw_frame_mmu_map_addr = &hw,
        .mmu_box = &hw, .bmmu_box = &hw, .buffer_wrap = {2, 3},
        .common = {
            .buffer_pool = &pool, .cur_frame = &current, .ref_frame_map = {&previous},
            .next_ref_frame_map = {&previous, &current, &current},
            .cur_fb_idx_mmu = INVALID_IDX, .cur_fb_idx_mmu_dw = INVALID_IDX,
        },
        .aom_param = {{10}},
    };
    AV1Decoder pbi = {.common = &hw.common, .hold_ref_buf = 1, .seen_frame_header = 1};
    int ret;

    decoded = discarded = main_allocs = main_frees = dw_allocs = mv_frees = 0;
    failure = fault;
    mv_buf_dynamic_alloc = dynamic;
    hw.pbi = &pbi;
#ifndef BASELINE
    current_releases = 0;
#endif
    if (!dynamic) {
        hw.m_mv_BUF[0].start_adr = hw.m_mv_BUF[1].start_adr = 0x10000;
        hw.m_mv_BUF[0].used_flag = hw.m_mv_BUF[1].used_flag = fault == MV;
    }

    ret = submit(&hw);
#ifdef BASELINE
    assert(decoded == 1 && !discarded && hw.common.cur_frame == &current);
    assert(ret >= 0 || fault == MAIN || fault == DW);
#else
    if (fault) {
        assert(ret < 0 && !decoded && discarded == 1 && !pool.locked);
        assert(!hw.common.cur_frame && !current.ref_count && previous.ref_count == 1);
        assert(hw.common.ref_frame_map[0] == &previous && !pbi.hold_ref_buf);
        assert(!hw.common.next_ref_frame_map[0] && !hw.common.next_ref_frame_map[1]);
        assert(!hw.common.next_ref_frame_map[2] && current_releases == 1);
        assert(!pbi.seen_frame_header && pbi.need_resync);
        assert(!hw.has_keyframe && hw.one_compressed_data_done);
        assert(!current.buf.mpred_mv_wr_start_addr && current.buf.mv_buf_index == -1);
        assert(main_allocs == (fault != MV) && main_frees == (fault == DW));
        assert(dw_allocs == (fault == DW) && mv_frees == (dynamic && fault != MV));
        if (!dynamic && fault != MV)
            assert(hw.m_mv_BUF[0].start_adr && !hw.m_mv_BUF[0].used_flag);
        assert(hw.common.cur_fb_idx_mmu == INVALID_IDX);
        assert(hw.common.cur_fb_idx_mmu_dw == INVALID_IDX);
    } else {
        assert(!ret && decoded == 1 && !discarded);
        assert(main_allocs == mmu && dw_allocs == (mmu && dw));
        assert(!main_frees && !mv_frees && !current_releases);
        assert(current.buf.mv_buf_index == 0 && current.buf.mpred_mv_wr_start_addr);
        assert(hw.common.cur_frame == &current && pbi.hold_ref_buf && hw.has_keyframe);
        assert(hw.common.cur_fb_idx_mmu == (mmu ? 1 : INVALID_IDX));
    }
#endif
}

int main(void)
{
    check_picture(MV, 1, 0, 1);
    check_picture(MV, 1, 0, 0);
    check_picture(MAIN, 1, 0, 1);
#ifdef AOM_AV1_MMU_DW
    check_picture(MAIN, 1, 1, 1);
    check_picture(DW, 1, 1, 1);
#endif
#ifdef BASELINE
    puts("REPRODUCED: AV1 sends a decode command after frame buffer allocation fails");
#else
    check_picture(NONE, 0, 0, 1);
    check_picture(NONE, 1, 0, 1);
    check_picture(MAIN, 1, 0, 0);
#ifdef AOM_AV1_MMU_DW
    check_picture(NONE, 1, 1, 1);
#endif
    puts("PASS: AV1 discards failed pictures and releases only new buffers and pending references");
#endif
    return 0;
}
'''


def extract(hw, bufmgr, baseline):
    mv_start = hw.index('static int get_mv_buf(')
    mv_put = hw.index('static void put_mv_buf(', mv_start)
    mv_end = mv_put if baseline else hw.index('static void\tput_un_used_mv_bufs(', mv_put)
    mv = hw[mv_start:mv_end]
    start = hw.index('\n\t\tif (get_mv_buf(hw, &cm->cur_frame->buf)', mv_end) if baseline else (
        hw.index('\n\t\tret = get_mv_buf(hw, cur_pic_config);', mv_end))
    end = hw.index('\n\t\tif (av1_frame_is_inter(&hw->common))', start)
    submit = hw.index('\n\t\tWRITE_VREG(HEVC_DEC_STATUS_REG, AOM_AV1_DECODE_SLICE);', end)
    submit = hw[submit:hw.index('\n', submit + 1)]
    abort = labels = ''
    if not baseline:
        first = bufmgr.index('static void decrease_ref_count(')
        abort = bufmgr[first:bufmgr.index('static void swap_frame_buffers(', first)]
        first = hw.index('\nrelease_mv:', end)
        labels = hw[first:hw.index('\n#else\n\n\tbit_depth_luma', first)]
    return mv + abort + '''
static int submit(struct AV1HW_s *hw)
{
    AV1Decoder *pbi = hw->pbi;
    AV1_COMMON *cm = pbi->common;
    PIC_BUFFER_CONFIG *cur_pic_config = &cm->cur_frame->buf;
    int ret = 0;
''' + hw[start:end] + submit + '\n    return ret;\n' + labels + '\n}\n'


with tempfile.TemporaryDirectory(prefix='e900-av1-rollback-') as folder:
    root = Path(folder)
    for name in NAMES:
        path = PREFIX + name
        fixture = next(row for row in fixtures if row['repo'] == 'CoreELEC/media_modules-aml'
                       and row['path'] == path)
        data = (AUDIT / 'sources' / path.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixture['sha256'], path
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def load():
        return [(root / PREFIX / name).read_text() for name in NAMES]

    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0061-')
        if candidate:
            old = load()
        paths = [f'--include={PREFIX}{name}' for name in NAMES
                 if f'+++ b/{PREFIX}{name}\n' in patch.read_text()]
        if paths:
            subprocess.run(['git', 'apply', *paths, str(patch)], cwd=root, check=True)
        if candidate:
            new = load()
            break

    assert 'void av1_bufmgr_abort_frame(AV1Decoder *pbi);' in new[2]
    for baseline, sources in [(True, old), (False, new)]:
        test = root / 'test.c'
        test.write_text(STUBS + extract(*sources[:2], baseline) + CHECKS)
        flags = ['-DBASELINE'] if baseline else []
        for config in ([], ['-DAOM_AV1_MMU_DW']):
            binary = root / 'test'
            subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags, *config,
                            str(test), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
