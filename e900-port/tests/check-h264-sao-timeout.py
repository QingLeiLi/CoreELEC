#!/usr/bin/env python3
"""Exercise H.264 timeout completion and picture release on the pinned driver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/h264_multi/vmh264.c'
fixture = next(row for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

STUBS = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

#define HZ 3
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define H265_ABORT_SAO_4K_SET 0x80
#define H265_ABORT_SAO_4K_SET_DONE 0x81
#define ERROR_FLAG 0x100
#define DEC_RESULT_TIMEOUT 7
#define time_after(a, b) ((long)((b) - (a)) < 0)
#define dpb_print(...) ((void)0)
#define pr_err(...) ((void)0)
#define hw_to_vdec(hw) (&(hw)->vdec)

typedef unsigned long ulong;
enum { HEVC_SAO_INT_STATUS, HEVC_CM_CORE_STATUS, SYS_COMMAND, DPB_STATUS_REG };

struct vdec_s { int mc_loaded; };
struct StorablePicture { int data_flag; };
struct h264_dpb_stru { struct { struct StorablePicture *dec_picture; } mVideo; };
struct vdec_h264_hw_s {
    struct vdec_s vdec;
    struct h264_dpb_stru dpb;
    int work, timeout_work, frame_busy, frame_done, mmu_enable;
    int timeout_num, data_flag, dec_result;
};
static ulong jiffies;
static int cpu, busy, releases, vdec_stops, hevc_stops, completions, writes_after_stop;
static int reads_after_stop, abort_requests, queued;

static int get_cpu_major_id(void) { return cpu; }

static unsigned int READ_VREG(int reg)
{
    ++jiffies;
    if (reg == HEVC_SAO_INT_STATUS || reg == HEVC_CM_CORE_STATUS)
        reads_after_stop += hevc_stops != 0;
    switch (reg) {
    case HEVC_SAO_INT_STATUS:
        return busy || hevc_stops ? 1u << 31 : 1u;
    case HEVC_CM_CORE_STATUS:
        return busy || hevc_stops;
    case SYS_COMMAND:
        assert(abort_requests == 1);
        return H265_ABORT_SAO_4K_SET_DONE;
    default:
        assert(reg == DPB_STATUS_REG);
        return 0;
    }
}

static void WRITE_VREG(int reg, int value)
{
    if (reg == SYS_COMMAND) {
        assert(value == H265_ABORT_SAO_4K_SET && completions == 1 && !hevc_stops);
        ++abort_requests;
    } else {
        assert(reg == HEVC_SAO_INT_STATUS && value == 1);
        ++completions;
        writes_after_stop += hevc_stops != 0;
    }
}

static void amvdec_stop(void) { ++vdec_stops; }
static void amhevc_stop(void)
{
    assert(vdec_stops == 1 && completions == 1);
    ++hevc_stops;
}
static void release_picture(struct h264_dpb_stru *dpb, struct StorablePicture *pic)
{
    assert(dpb->mVideo.dec_picture == pic);
    ++releases;
}
static int work_pending(const int *work) { return *work; }
static int work_busy(const int *work) { return *work; }
static void vdec_schedule_work(int *work) { assert(!*work); ++queued; }

static void prepare(void)
{
    jiffies = reads_after_stop = writes_after_stop = abort_requests = 0;
    releases = vdec_stops = hevc_stops = completions = queued = busy = 0;
    cpu = MESON_CPU_MAJOR_ID_G12A;
}
'''

CHECKS = r'''
static void check_timeout(int mmu, int has_picture, int legacy, int stuck)
{
    struct StorablePicture pic = {ERROR_FLAG | 1};
    struct vdec_h264_hw_s hw = {
        .vdec = {1}, .frame_busy = mmu, .mmu_enable = mmu,
        .dpb = {{has_picture ? &pic : NULL}},
    };

    prepare();
    cpu -= legacy;
    busy = stuck;
    timeout_process(&hw);
    assert(vdec_stops == 1 && hevc_stops == mmu && abort_requests == (mmu && legacy));
    assert(releases == has_picture && !hw.dpb.mVideo.dec_picture);
    assert(pic.data_flag == (has_picture ? 1 : (ERROR_FLAG | 1)));
    assert(!hw.vdec.mc_loaded && hw.timeout_num == 1 && queued == 1);
    assert(hw.dec_result == DEC_RESULT_TIMEOUT && hw.data_flag == ERROR_FLAG);
    assert(!hw.frame_busy);
#ifdef BASELINE
    assert(completions == (mmu ? 1 + has_picture : 0));
    assert(writes_after_stop == (mmu && has_picture));
    assert((reads_after_stop > 0) == (mmu && has_picture));
    assert(hw.frame_done == (mmu && has_picture));
#else
    assert(completions == mmu);
    assert(!reads_after_stop && !writes_after_stop && !hw.frame_done);
#endif
}

int main(void)
{
    struct StorablePicture pic = {ERROR_FLAG};
    struct vdec_h264_hw_s hw = {.work = 1, .mmu_enable = 1, .dpb = {{&pic}}};

    check_timeout(1, 1, 0, 0);
    check_timeout(1, 1, 0, 1);
    check_timeout(1, 1, 1, 0);
    check_timeout(1, 0, 0, 0);
    check_timeout(0, 1, 0, 0);

    prepare();
    timeout_process(&hw);
    assert(!vdec_stops && !hevc_stops && !queued && !completions && !releases);
#ifdef BASELINE
    release_cur_decoding_buf(&hw);
    puts("REPRODUCED: H.264 timeout repeats SAO completion after stopping HEVC");
#else
    release_cur_decoding_buf(&hw, true);
    puts("PASS: H.264 timeout retires the picture without a second SAO completion");
#endif
    assert(completions == 1 && releases == 1 && hw.frame_done == 1);
    assert(!hw.dpb.mVideo.dec_picture && !pic.data_flag);
    return 0;
}
'''

with tempfile.TemporaryDirectory(prefix='e900-h264-sao-timeout-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0058-')
        if candidate:
            old = driver.read_text()
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if candidate:
            new = driver.read_text()
            break

    for baseline, source in [(True, old), (False, new)]:
        start = source.index('static void  hevc_set_frame_done(')
        sao = source[start:source.index('static void buf_spec_init(', start)]
        start = source.index('static void timeout_process(struct vdec_h264_hw_s *hw)\n{')
        timeout = source[start:source.index('static void dump_bufspec(', start)]
        test = root / 'test.c'
        test.write_text(STUBS + sao + timeout + CHECKS)
        binary = root / 'test'
        flags = ['-DBASELINE'] if baseline else []
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
