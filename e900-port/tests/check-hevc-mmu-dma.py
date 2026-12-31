#!/usr/bin/env python3
"""Check that the existing SAO DMA waits govern MMU tail reclamation."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
DECODER = 'drivers/frame_provider/decoder/'
SOURCES = ['utils/vdec.c', 'utils/vdec.h', 'h264_multi/vmh264.c', 'h265/vh265.c',
           'vp9/vvp9.c', 'avs2/vavs2.c', 'vav1/vav1.c']


def function(source, name):
    match = re.search(rf'^(?:static )?(?:int|void) {name}\([^;]*?\n\{{\n.*?^\}}',
                      source, re.M | re.S)
    assert match, name
    return match.group()


def recycle_sites(sources):
    h264 = sources['h264_multi/vmh264.c']
    start = h264.rindex('\n', 0, h264.index('hevc_mmu_dma_check('))
    end = h264.index('\n', h264.index('hw->hevc_cur_buf_idx = 0xffff;', start))
    yield 'static void h264_tail(struct h264 *hw, long used_4k_num)\n{' + h264[start:end] + '\n}'

    h265 = sources['h265/vh265.c']
    for label, call in zip(('h265_work', 'h265_isr'),
                           re.finditer(r'hevc_mmu_dma_check\(', h265)):
        log_end = h265.rindex('hevc->used_4k_num);', 0, call.start())
        start = h265.index('\n', log_end)
        end = h265.index('\n', h265.index('= 2;', call.end()))
        yield f'static void {label}(struct h265 *hevc)\n{{' + h265[start:end] + '\n}'

    yield function(sources['vp9/vvp9.c'], 'vp9_recycle_mmu_buf_tail')
    yield function(sources['avs2/vavs2.c'], 'avs2_recycle_mmu_buf_tail')

    av1 = sources['vav1/vav1.c']
    yield function(av1, 'recycle_mmu_buf_tail')
    start = av1.index('\n\t\t\t\tif (cm->cur_frame != NULL', av1.index('reset_process_time(hw);',
                     av1.index('static int recycle_mmu_buf_tail(')))
    end = av1.index('\n\t\t\t\t}', start) + len('\n\t\t\t\t}')
    yield ('static void av1_frame_tail(struct AV1HW_s *hw, long used_4k_num)\n'
           '{\n\tstruct AV1_Common_s *cm = &hw->common;' + av1[start:end] + '\n}')


STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>

#define HZ 100
#define AM_MESON_CPU_MAJOR_ID_G12A 0x28
#define INVALID_IDX (-1)
#define AOM_DEBUG_HW_MORE 0
#define av1_print(...) ((void)0)
#define time_after(a, b) ((long)((b) - (a)) < 0)
#define hw_to_vdec(obj) (&(obj)->vdec)

typedef unsigned long ulong;
typedef unsigned int u32;
enum { HEVC_CM_CORE_STATUS, HEVC_SAO_MMU_DMA_CTRL, HEVC_SAO_MMU_DMA_STATUS,
       HEVC_SAO_MMU_STATUS, HEVC_SAO_MMU_STATUS2 };
struct vdec_s { int id; };
struct mmu { int capacity, trims; };
struct h264 { struct vdec_s vdec; struct mmu *mmu_box; int hevc_cur_buf_idx; };
struct pic { int index, scatter_alloc; };
struct h265 {
    struct vdec_s vdec;
    struct mmu *mmu_box;
    struct pic *cur_pic;
    int used_4k_num, m_ins_flag;
};
struct VP9Decoder_s {
    struct vdec_s vdec;
    struct VP9_Common_s { int cur_fb_idx_mmu; } common;
    struct mmu *mmu_box;
    int double_write_mode, m_ins_flag, used_4k_num;
};
struct AVS2Decoder_s {
    struct vdec_s vdec;
    struct mmu *mmu_box;
    int cur_fb_idx_mmu, used_4k_num, m_ins_flag;
};
struct AV1HW_s {
    struct vdec_s vdec;
    struct AV1_Common_s {
        int cur_fb_idx_mmu;
        struct frame { struct { int index; } buf; } *cur_frame;
    } common;
    struct mmu *mmu_box, *mmu_box_dw;
    int buffer_wrap[1], used_4k_num, dw_mmu_enable;
};

static ulong jiffies;
static int cpu, core_busy, dma_busy, core_reads, dma_reads, stop_writes, dw_reads, warnings;
static int get_cpu_major_id(void) { return cpu; }

static u32 READ_VREG(int reg)
{
    ++jiffies;
    switch (reg) {
    case HEVC_CM_CORE_STATUS:
        assert(!stop_writes);
        ++core_reads;
        return core_busy ? 0x81 : 0x80;
    case HEVC_SAO_MMU_DMA_STATUS:
        assert(stop_writes == 1);
        ++dma_reads;
        return dma_busy ? 0x20 : 0x21;
    case HEVC_SAO_MMU_STATUS:
        return 4 << 16;
    case HEVC_SAO_MMU_STATUS2:
        ++dw_reads;
        return 4 << 16;
    default:
        assert(0);
        return 0;
    }
}

static void CLEAR_VREG_MASK(int reg, int mask)
{
    assert(reg == HEVC_SAO_MMU_DMA_CTRL && mask == 1 && core_reads && !stop_writes);
    ++stop_writes;
}

#ifdef BASELINE
#define debug 0
#define pr_info(...) ((void)0)
#define pr_err(...) ((void)0)
#else
static void pr_warn_ratelimited(const char *message, int id, u32 sample)
{
    assert(message && id == 42);
    assert(sample == (stop_writes ? 0x20u : 0x81u));
    ++warnings;
}
#endif

static void decoder_mmu_box_free_idx_tail(struct mmu *box, int index, int used)
{
    assert(index == 0 && used == 4 && box->capacity == 12);
    box->capacity = used;
    ++box->trims;
}

static void prepare(int cm_busy, int sao_busy)
{
    cpu = AM_MESON_CPU_MAJOR_ID_G12A;
    jiffies = core_reads = dma_reads = stop_writes = dw_reads = warnings = 0;
    core_busy = cm_busy;
    dma_busy = sao_busy;
}

'''

CALLERS = r'''
#ifndef BASELINE
static void check_wait(int cm_busy, int sao_busy, int skip)
{
    struct vdec_s vdec = {42};

    prepare(cm_busy, sao_busy);
    cpu -= skip;
    assert(hevc_mmu_dma_check(&vdec) == ((cm_busy || sao_busy) && !skip ? -ETIMEDOUT : 0));
    assert(stop_writes == !skip);
    assert(core_reads == (skip ? 0 : cm_busy + 1));
    assert(dma_reads == (skip ? 0 : sao_busy + 1));
    assert(warnings == (skip ? 0 : cm_busy + sao_busy));
}
#endif

static void check_sites(int cm_busy, int sao_busy, int bypass, int trim)
{
    struct mmu box = {12, 0}, dw = {12, 0};
    struct h264 hw = {{42}, &box, 0};
    struct pic pic = {0, 1};
    struct h265 hevc = {{42}, &box, &pic, 4, !bypass};
    struct VP9Decoder_s vp9 = {{42}, {0}, &box, 0, 1, bypass ? 4 : -1};
    struct AVS2Decoder_s avs2 = {{42}, &box, 0, -1, !bypass};
    struct frame frame = {{0}};
    struct AV1HW_s av1 = {{42}, {0, &frame}, &box, &dw, {0}, -1, 1};

    prepare(cm_busy, sao_busy);
    h264_tail(&hw, 4);
    assert(box.trims == trim && hw.hevc_cur_buf_idx == 0xffff);

    box = (struct mmu){12, 0};
    prepare(cm_busy, sao_busy);
    h265_work(&hevc);
    assert(box.trims == trim && pic.scatter_alloc == 2);

    box = (struct mmu){12, 0};
    pic.scatter_alloc = 1;
    prepare(cm_busy, sao_busy);
    h265_isr(&hevc);
    assert(box.trims == (trim || bypass) && pic.scatter_alloc == 2);

    box = (struct mmu){12, 0};
    prepare(cm_busy, sao_busy);
    vp9_recycle_mmu_buf_tail(&vp9);
    assert(box.trims == (trim || bypass) && vp9.used_4k_num == -1);
    assert(vp9.common.cur_fb_idx_mmu == INVALID_IDX);

    box = (struct mmu){12, 0};
    prepare(cm_busy, sao_busy);
    avs2_recycle_mmu_buf_tail(&avs2);
    assert(box.trims == (trim || bypass) && avs2.used_4k_num == -1);
    assert(avs2.cur_fb_idx_mmu == INVALID_IDX);

    box = (struct mmu){12, 0};
    prepare(cm_busy, sao_busy);
    assert(recycle_mmu_buf_tail(&av1, !bypass) == 0);
    assert(box.trims == (trim || bypass) && av1.used_4k_num == -1);
    assert(av1.common.cur_fb_idx_mmu == INVALID_IDX);

    box = (struct mmu){12, 0};
    prepare(cm_busy, sao_busy);
    av1_frame_tail(&av1, 4);
    assert(box.trims == trim);
#ifdef AOM_AV1_MMU_DW
    assert(dw.trims == trim && dw_reads == trim);
#else
    assert(!dw.trims && !dw_reads);
#endif
    assert(box.capacity == (trim ? 4 : 12));
}

int main(void)
{
#ifndef BASELINE
    check_wait(0, 0, 0);
    check_wait(1, 0, 0);
    check_wait(0, 1, 0);
    check_wait(1, 1, 0);
    check_wait(1, 1, 1);
    check_sites(1, 0, 0, 0);
    check_sites(0, 1, 0, 0);
    check_sites(1, 1, 1, 0);
    puts("PASS: both SAO DMA timeout paths retain pages at all seven call sites");
#else
    check_sites(1, 0, 0, 1);
    check_sites(0, 1, 0, 1);
    puts("REPRODUCED: all seven original call sites reclaim tail pages after a timeout");
#endif
    check_sites(0, 0, 0, 1);
    return 0;
}
'''

fixtures = {entry['path']: entry for entry in
            json.loads((PORT / 'tests/source-fixtures.json').read_text())
            if entry['repo'] == 'CoreELEC/media_modules-aml'}
with tempfile.TemporaryDirectory(prefix='e900-hevc-mmu-dma-') as folder:
    root = Path(folder)
    for source in SOURCES:
        name = DECODER + source
        data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[name]['sha256'], name
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def load():
        return {name: (root / DECODER / name).read_text() for name in SOURCES}

    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        paths = [f'--include={DECODER}{name}' for name in SOURCES
                 if f'+++ b/{DECODER}{name}\n' in patch.read_text()]
        candidate = patch.name.startswith('0057-')
        if candidate:
            old = load()
        if paths:
            subprocess.run(['git', 'apply', *paths, str(patch)], cwd=root, check=True)
        if candidate:
            new = load()
            break

    assert sum(new[name].count('hevc_mmu_dma_check(') for name in SOURCES[2:]) == 7
    assert 'extern int hevc_mmu_dma_check(' in new['utils/vdec.h']
    for baseline, sources in [(True, old), (False, new)]:
        dma_check = function(sources['utils/vdec.c'], 'hevc_mmu_dma_check')
        if baseline:
            dma_check = dma_check.replace('struct vdec_s *vdec)\n{',
                                          'struct vdec_s *vdec __attribute__((unused)))\n{')
        test = root / 'test.c'
        test.write_text('\n'.join([STUBS, dma_check, *recycle_sites(sources), CALLERS]))
        for config in ([], ['-DAOM_AV1_MMU_DW']):
            binary = root / 'test'
            flags = ['-DBASELINE'] if baseline else []
            subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags, *config,
                            str(test), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
