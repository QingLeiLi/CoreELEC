#!/usr/bin/env python3
"""Inject H.264 SAO map allocation failure before firmware slice submission."""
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
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

typedef unsigned int u32;
typedef unsigned short u16;

#define H264_MMU
#define H265_LOSLESS_COMPRESS_MODE
#define VDEC_DW
#define IS_VDEC_DW(hw) ((hw)->double_write_mode)
#define FRAME_MMU_MAP_SIZE (4 * sizeof(u32))
#define MAX_FRAME_4K_NUM 4
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define ERROR_FLAG 1
#define IRQ_HANDLED 1
#define DEC_RESULT_DONE 2
#define DEC_RESULT_DISCARD_DATA 10
#define pr_err(...) ((void)0)
#define dpb_print(...) ((void)0)
#define ATRACE_COUNTER(...) ((void)0)

enum {
    CURR_CANVAS_CTRL, HEVCD_MPP_ANC2AXI_TBL_CONF_ADDR, HEVCD_MPP_ANC2AXI_TBL_DATA,
    HEVC_SAO_Y_START_ADDR, HEVC_CM_BODY_START_ADDR, HEVC_CM_HEADER_START_ADDR,
    HEVC_SAO_C_START_ADDR, HEVC_SAO_Y_WPTR, HEVC_SAO_C_WPTR,
    HEVC_DBLK_CFG0, HEVC_SAO_INT_STATUS, H265_SAO_4K_SET_BASE, H265_SAO_4K_SET_COUNT,
    HEVC_ASSIST_MMU_MAP_ADDR, SYS_COMMAND, REC_CANVAS_ADDR, DBKR_CANVAS_ADDR,
    DBKW_CANVAS_ADDR, MDEC_DOUBLEW_CFG1, DPB_STATUS_REG
};
enum { H265_PUT_SAO_4K_SET = 5, H264_ACTION_DECODE_NEWPIC, H264_ACTION_DECODE_SLICE };

struct StorablePicture { int buf_spec_num, data_flag; };
struct h264_dpb_stru { struct { struct StorablePicture *dec_picture; } mVideo; };
struct vdec_s { int mc_loaded; };
struct vdec_h264_hw_s {
    int mmu_enable, double_write_mode, is_new_pic, is_idr_frame, mb_width, mb_height;
    int frame_busy, frame_done, hevc_cur_buf_idx, last_mby_mbx, last_vld_level;
    int reset_bufmgr_flag, dec_result, work, data_flag;
    u32 *frame_mmu_map_addr, frame_mmu_map_phy_addr;
    void *mmu_box;
    struct { u32 dw_y_adr, dw_u_v_adr, vdec_dw_y_canvas_index, vdec_dw_u_canvas_index; } buffer_spec[1];
    struct h264_dpb_stru dpb;
};

static int fail, pages, allocations, destinations, map_commands, decode_commands;
static int vdec_stops, hevc_stops, releases, scheduled, started;
static int error_proc_policy, ref_error, canvas_writes, canvas_luma_writes, command;
static int cpu;

static int get_cpu_major_id(void) { return cpu; }

static int compute_losless_comp_body_size(int width, int height, int bit_depth)
{
    assert(width == 1920 && height == 1088 && !bit_depth);
    return 4096 * pages;
}

static int decoder_mmu_box_alloc_idx(void *box, int index, u32 count, u32 *map)
{
    assert(box && index == 0 && count == (u32)pages);
    ++allocations;
    if (fail)
        return -1;
    map[0] = 123;
    return 0;
}

static void WRITE_VREG(int reg, u32 value)
{
    if (reg == CURR_CANVAS_CTRL)
        ++canvas_writes;
    if (reg == HEVC_CM_BODY_START_ADDR || reg == HEVC_CM_HEADER_START_ADDR)
        ++destinations;
    if (reg == REC_CANVAS_ADDR)
        ++canvas_luma_writes;
    if (reg == SYS_COMMAND) {
        assert(value == H265_PUT_SAO_4K_SET && allocations == 1 && !fail);
        ++map_commands;
    }
    if (reg == DPB_STATUS_REG) {
        command = value;
        ++decode_commands;
    }
}

static u32 READ_VREG(int reg)
{
    assert(reg >= CURR_CANVAS_CTRL && reg <= DPB_STATUS_REG);
    return 0;
}

#ifndef BASELINE
static void amvdec_stop(void) { ++vdec_stops; }
static void amhevc_stop(void) { assert(vdec_stops == 1); ++hevc_stops; }
#endif
static void release_cur_decoding_buf(struct vdec_h264_hw_s *hw, bool complete_sao)
{
    assert(hw->dpb.mVideo.dec_picture);
    if (!complete_sao) {
        assert(vdec_stops == 1 && hevc_stops == 1 && !hw->frame_busy && !hw->frame_done);
        assert(hw->hevc_cur_buf_idx == 0xffff);
        assert(!map_commands && !decode_commands);
    }
    hw->dpb.mVideo.dec_picture = NULL;
    ++releases;
}
static void vdec_schedule_work(int *work) { assert(!*work); ++scheduled; }
static void start_process_time(struct vdec_h264_hw_s *hw) { assert(hw); ++started; }
'''

CHECKS = r'''
static void reset_counters(void)
{
    allocations = destinations = map_commands = decode_commands = 0;
    vdec_stops = hevc_stops = releases = scheduled = started = 0;
    canvas_writes = canvas_luma_writes = command = 0;
}

static void check_path(int mmu, int fresh, int allocation_fails, int count,
                       int legacy, int policy, int reference_fails)
{
    u32 map[4] = {0};
    struct StorablePicture pic = {0, 0};
    struct vdec_s vdec = {1};
    struct vdec_h264_hw_s hw = {
        .mmu_enable = mmu, .is_new_pic = fresh, .mb_width = 120, .mb_height = 68,
        .frame_mmu_map_addr = map, .mmu_box = &hw, .dpb = {{&pic}},
    };
    const int alloc_error = mmu && fresh && (allocation_fails || count > MAX_FRAME_4K_NUM);

    reset_counters();
    cpu = MESON_CPU_MAJOR_ID_G12A - legacy;
    fail = allocation_fails;
    pages = count;
    error_proc_policy = policy;
    ref_error = reference_fails ? -3 : 0;
#ifdef BASELINE
    (void)alloc_error;
    assert(submit(&hw, &vdec, fresh) == 0);
    assert(allocations == (count <= MAX_FRAME_4K_NUM));
    assert(!map_commands && decode_commands == 1 && destinations == 2);
    assert(!releases && !vdec_stops && !hevc_stops && vdec.mc_loaded);
#else
    assert(submit(&hw, &vdec, fresh) == (alloc_error || (policy && reference_fails)));
    assert(allocations == (mmu && fresh && count <= MAX_FRAME_4K_NUM));
    if (alloc_error) {
        assert(!destinations && !map_commands && !decode_commands && !started);
        assert(releases == 1 && !hw.dpb.mVideo.dec_picture);
        assert(vdec_stops == 1 && hevc_stops == 1 && !vdec.mc_loaded);
        assert(scheduled == 1 && hw.dec_result == DEC_RESULT_DISCARD_DATA);
        assert(hw.reset_bufmgr_flag && hw.hevc_cur_buf_idx == 0xffff);

        /* A new picture can proceed after the failure, using the same map storage. */
        reset_counters();
        hw.dpb.mVideo.dec_picture = &pic;
        fail = 0;
        pages = 4;
        assert(!submit(&hw, &vdec, 1));
        assert(allocations == 1 && map[0] == 123 && map_commands == 1);
        assert(decode_commands == 1 && command == H264_ACTION_DECODE_NEWPIC);
    } else if (policy && reference_fails) {
        assert(releases == 1 && scheduled == 1 && hw.dec_result == DEC_RESULT_DONE);
        assert(!vdec_stops && !hevc_stops && !decode_commands && vdec.mc_loaded);
    } else {
        assert(!releases && !scheduled && !vdec_stops && !hevc_stops);
        assert(hw.dpb.mVideo.dec_picture == &pic && started == 1);
        assert(canvas_luma_writes == !mmu);
        assert(map_commands == (mmu && fresh) && decode_commands == 1);
        assert(command == (fresh ? H264_ACTION_DECODE_NEWPIC : H264_ACTION_DECODE_SLICE));
        assert(!!(pic.data_flag & ERROR_FLAG) == reference_fails);
    }
#endif
}

int main(void)
{
    check_path(1, 1, 1, 4, 0, 0, 0);
    check_path(1, 1, 1, 4, 1, 2, 0);
    check_path(1, 1, 0, 5, 0, 0, 0);
#ifdef BASELINE
    puts("REPRODUCED: H.264 sends a decode command after SAO map allocation fails");
#else
    check_path(1, 1, 0, 4, 0, 0, 0);
    check_path(1, 0, 1, 4, 0, 0, 0);
    check_path(0, 1, 1, 4, 0, 0, 0);
    check_path(0, 1, 1, 4, 0, 2, 1);
    check_path(0, 1, 1, 4, 0, 0, 1);
    puts("PASS: H.264 discards the failed picture, and successful or later-slice submission works");
#endif
    return 0;
}
'''


def extract(source):
    start = source.index('static int hevc_alloc_mmu(')
    alloc = source[start:source.index('static int  compute_losless_comp_body_size(', start)]
    start = source.index('hevc_sao_set_pic_buffer(')
    start = source.rindex('\n', 0, start)
    sao = source[start:source.index('static void  hevc_set_unused_4k_buff_idx(', start)]

    # Execute the actual MMU/Canvas dispatch. Reference configuration is a stub.
    start = source.index('\n\tif (!hw->mmu_enable) {\n\t\tWRITE_VREG(REC_CANVAS_ADDR')
    setup = source[start:source.index('\n\tif (pic->mb_aff_frame_flag)', start)]
    config = ('int config_decode_buf(struct vdec_h264_hw_s *hw, struct StorablePicture *pic)\n'
              '{\n\tint ret = 0, canvas_pos = 0;\n\tunsigned long canvas_adr = 0;\n' + setup +
              '\n\treturn ret ? ret : ref_error;\n}\n')

    # Keep the failure exit and both command writes from the actual IRQ thread.
    start = source.index('\n\t\t\tcfg_ret = config_decode_buf(hw,')
    end = source.index('\n\t\tstart_process_time(hw);', start) + len('\n\t\tstart_process_time(hw);')
    submit = ('int submit(struct vdec_h264_hw_s *hw, struct vdec_s *vdec,\n'
              '\t\tint slice_header_process_status)\n'
              '{\n\tint cfg_ret;\n\tstruct h264_dpb_stru *p_H264_Dpb = &hw->dpb;\n\t(void)vdec;\n\t{' +
              source[start:end] + '\n\treturn 0;\n}\n')
    return alloc + sao + config + submit


with tempfile.TemporaryDirectory(prefix='e900-h264-sao-map-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0059-')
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
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
