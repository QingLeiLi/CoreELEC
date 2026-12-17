#!/usr/bin/env python3
"""Run the patched HEVC clock policy and power transitions with host stubs."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent/'coreelec-audit'))
CLOCK = Path('drivers/common/media_clock/clk')
POWER = Path('drivers/frame_provider/decoder/utils/vdec_power_ctrl.c')
VDEC = POWER.with_name('vdec.c')
PATCH = PORT/'patches/media/0005-gxlx2-hevc-front-clock-only.patch'


def function(source, name):
    match = re.search(r'^(?:static (?:inline )?)?(?:void|bool|int) '+name+r'\([^;]*?\)\n\{',
                      source, re.M)
    assert match, name
    end = match.end()
    nesting = 1
    while nesting:
        nesting += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[match.start():end]


PRELUDE = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define pr_info(...) ((void)0)
#define pr_debug(...) ((void)0)
enum vdec_type_e { VDEC_1, VDEC_2, VDEC_HCODEC, VDEC_HEVC, VDEC_HEVCB, VDEC_MAX };
enum { VFORMAT_HEVC, VFORMAT_VP9, VFORMAT_AVS2, VFORMAT_AV1,
       VFORMAT_H264_ENC, VFORMAT_JPEG_ENC, VFORMAT_H264_4K2K, VFORMAT_H264 };
static int cpu, front_gate, back_gate, front_enable, back_enable, front_off, back_off;
static int front_rate, back_rate, back_disable, lock_depth, registered_front, registered_back;
static int front_error, back_error, ccf_error, ccf_rate;
static int clock_real_clk[VDEC_MAX];
static int clock_source_wxhxfps_saved[VDEC_MAX+1];
static int get_cpu_major_id(void) { return cpu; }
static int get_clk_with_source(int format, int size) { (void)format; (void)size; return 664; }
static int hevc_clock_set(int clk) { front_rate = clk; return front_error ? front_error : 11; }
static int hevc_back_clock_set(int clk) { back_rate = clk; return back_error ? back_error : 22; }
static int vdec2_clock_set(int clk) { return clk; }
static int vdec_clock_set(int clk) { return clk; }
static int hcodec_clock_set(int clk) { return clk; }
static void hevc_clock_hi_enable(void) { ++front_enable; }
static void hevc_back_clock_hi_enable(void) { ++back_enable; }
static void hevc_clock_off(void) { ++front_off; }
static void hevc_back_clock_off(void) { ++back_off; }
static void hcodec_clock_enable(void) { }
static void hcodec_clock_off(void) { }
static void vdec_clock_hi_enable(void) { }
static void vdec_clock_off(void) { }
static void amports_switch_gate(const char *name, int enable)
{
    assert(enable == 1);
    if (!strcmp(name, "clk_hevcb_mux"))
        ++back_gate;
    else if (!strcmp(name, "clk_hevc_mux") || !strcmp(name, "clk_hevcf_mux"))
        ++front_gate;
}
struct clk { int unused; };
struct gate { int mutex, ref_count; const char *name; struct clk *clk; };
static struct clk clock_storage;
static struct gate back = {0, 0, "clk_hevcb_mux", &clock_storage};
static struct gate front = {0, 0, "clk_hevc_mux", &clock_storage};
static struct { struct gate *hevc_back_mux_node, *hevc_mux_node;
                struct gate *vdec_mux_node, *hcodec_mux_node; } gclk = {&back, &front, &front, &front};
static int set_frq_enable, hevc_frq;
#define MHz 1000000
#define TL1_HEVC_MAX_CLK 800
#define IS_ERR_OR_NULL(p) (!(p))
#define WRITE_VREG(...) ((void)0)
#define WRITE_VREG_BITS(...) ((void)0)
#define CHECK_RET(ret) ((void)(ret))
static int clk_set_rate(struct clk *clk, int rate)
{
    assert(clk == &clock_storage);
    ccf_rate = rate;
    return ccf_error;
}
static void mutex_lock(int *p) { (void)p; assert(lock_depth++ == 0); }
static void mutex_unlock(int *p) { (void)p; assert(--lock_depth == 0); }
static void clk_disable_unprepare(struct clk *p) { assert(p == &clock_storage && lock_depth == 1); ++back_disable; }
static int vdec_mutex, power_on_calls, power_off_calls;
static bool powered[VDEC_MAX];
enum { PM_POWER_CTRL_RW_REG, PM_POWER_CTRL_API, PM_POWER_DOMAIN };
static void power_on(void *dev, enum vdec_type_e core)
{
    (void)dev;
    assert(lock_depth == 1);
    powered[core] = true;
    ++power_on_calls;
}
static void power_off(void *dev, enum vdec_type_e core)
{
    (void)dev;
    assert(lock_depth == 1);
    powered[core] = false;
    ++power_off_calls;
}
static bool vdec_on(enum vdec_type_e core) { return powered[core]; }
static struct {
    void (*power_on)(void *, enum vdec_type_e);
    void (*power_off)(void *, enum vdec_type_e);
    int pm_type;
} vdec_pm = {power_on, power_off, PM_POWER_CTRL_RW_REG};
static struct {
    void *cma_dev;
    typeof(vdec_pm) *pm;
    int power_ref_count[VDEC_MAX];
} decoder = {.pm = &vdec_pm}, *vdec_core = &decoder;
struct manager { int (*clock_get)(enum vdec_type_e); };
static int clock_get(enum vdec_type_e id) { return clock_real_clk[id]; }
static struct manager front_mgr = {clock_get}, back_mgr = {clock_get};
static struct { struct manager *clk_mgr[VDEC_MAX]; } chip;
#define get_current_vdec_chip() (&chip)
#define p_vdec_hevc_back() (chip.clk_mgr[VDEC_HEVCB])
static struct manager vdec_hevc_clk_mgr, vdec_hevc_back_clk_mgr;
static void register_vdec_clk_mgr(int *cpus, enum vdec_type_e id, struct manager *m)
{
    (void)cpus;
    if (id == VDEC_HEVC) { assert(m == &vdec_hevc_clk_mgr); ++registered_front; }
    if (id == VDEC_HEVCB) { assert(m == &vdec_hevc_back_clk_mgr); ++registered_back; }
}
'''

MAIN = r'''
int main(void)
{
    vdec_poweroff(VDEC_MAX);
    vdec_poweroff((enum vdec_type_e)-1);
    vdec_poweroff(VDEC_HEVC);
    assert(decoder.power_ref_count[VDEC_HEVC] == 0 && power_off_calls == 0);

    powered[VDEC_1] = true;
    vdec_poweroff(VDEC_1);
    vdec_poweroff(VDEC_1);
    assert(!powered[VDEC_1] && decoder.power_ref_count[VDEC_1] == 0);
    assert(power_off_calls == 1);
    vdec_pm.pm_type = PM_POWER_DOMAIN;
    powered[VDEC_1] = true;
    vdec_poweroff(VDEC_1);
    assert(powered[VDEC_1] && decoder.power_ref_count[VDEC_1] == 0);
    assert(power_off_calls == 1);
    vdec_pm.pm_type = PM_POWER_CTRL_API;
    vdec_poweroff(VDEC_1);
    assert(!powered[VDEC_1] && power_off_calls == 2);
    vdec_pm.pm_type = PM_POWER_CTRL_RW_REG;

    vdec_poweron(VDEC_HEVC);
    vdec_poweron(VDEC_HEVC);
    assert(decoder.power_ref_count[VDEC_HEVC] == 2 && power_on_calls == 1);
    vdec_poweroff(VDEC_HEVC);
    assert(powered[VDEC_HEVC] && decoder.power_ref_count[VDEC_HEVC] == 1);
    assert(power_off_calls == 2);
    vdec_poweroff(VDEC_HEVC);
    vdec_poweroff(VDEC_HEVC);
    assert(!powered[VDEC_HEVC] && decoder.power_ref_count[VDEC_HEVC] == 0);
    assert(power_off_calls == 3);
    vdec_poweron(VDEC_HEVC);
    assert(powered[VDEC_HEVC] && decoder.power_ref_count[VDEC_HEVC] == 1);
    assert(power_on_calls == 2 && lock_depth == 0);

    for (cpu = 0; cpu < 256; ++cpu) {
        bool back_expected = cpu >= AM_MESON_CPU_MAJOR_ID_G12A &&
                             cpu != AM_MESON_CPU_MAJOR_ID_GXLX2;
        assert(vdec_has_hevc_back_clock() == back_expected);
        front_gate = back_gate = front_enable = back_enable = front_off = back_off = 0;
        registered_front = registered_back = 0;
        register_hevc_clocks();
        assert(registered_front == 1 && registered_back == back_expected);
        pm_vdec_clock_on(VDEC_HEVC);
        pm_vdec_clock_off(VDEC_HEVC);
        legacy_clock_on();
        legacy_clock_off();
        assert(front_gate == 2 && front_enable == 2 && front_off == 2);
        assert(back_gate == 2*back_expected && back_enable == 2*back_expected &&
               back_off == 2*back_expected);
        for (int codec = VFORMAT_HEVC; codec <= VFORMAT_AV1; ++codec) {
            memset(clock_source_wxhxfps_saved, 0, sizeof(clock_source_wxhxfps_saved));
            back_rate = 0;
            assert(vdec_source_changed_for_clk_set(codec, 1280, 720, 30) ==
                   (back_expected ? 22 : 11));
            assert(front_rate == 664 && back_rate == (back_expected ? 664 : 0));
            assert(clock_source_wxhxfps_saved[VDEC_HEVC] == 1280*720*30);
            assert(clock_source_wxhxfps_saved[VDEC_HEVCB] == (back_expected ? 1280*720*30 : 0));
        }
    }
    chip.clk_mgr[VDEC_HEVC] = &front_mgr;
    clock_real_clk[VDEC_HEVC] = 664;
    assert(vdec_clk_get(VDEC_HEVCB) == 0 && vdec_clk_get(VDEC_HEVC) == 664);
    chip.clk_mgr[VDEC_HEVCB] = &back_mgr;
    clock_real_clk[VDEC_HEVCB] = 500;
    assert(vdec_clk_get(VDEC_HEVCB) == 500);
    back.ref_count = 2;
    arch_back_clock_off();
    assert(back.ref_count == 1 && back_disable == 0 && vdec_clk_get(VDEC_HEVCB) == 500);
    arch_back_clock_off();
    arch_back_clock_off();
    assert(back.ref_count == 0 && back_disable == 1 && vdec_clk_get(VDEC_HEVCB) == 0);
    assert(vdec_clk_get(VDEC_HEVC) == 664 && lock_depth == 0);

    cpu = AM_MESON_CPU_MAJOR_ID_GXLX2;
    back_rate = 0;
    front_error = -EIO;
    assert(vdec_source_changed_for_clk_set(VFORMAT_HEVC, 3840, 2160, 50) == -EIO);
    assert(clock_source_wxhxfps_saved[VDEC_HEVC] == -1 && back_rate == 0);
    front_error = 0;
    assert(vdec_source_changed_for_clk_set(VFORMAT_HEVC, 3840, 2160, 50) == 11);
    assert(clock_source_wxhxfps_saved[VDEC_HEVC] == 3840*2160*50 && back_rate == 0);

    cpu = AM_MESON_CPU_MAJOR_ID_G12A;
    front_error = -EIO;
    assert(vdec_source_changed_for_clk_set(VFORMAT_HEVC, 1280, 720, 30) == -EIO);
    assert(back_rate == 0 && clock_source_wxhxfps_saved[VDEC_HEVCB] == -1);
    front_error = 0;
    back_error = -EAGAIN;
    assert(vdec_source_changed_for_clk_set(VFORMAT_HEVC, 1280, 720, 30) == -EAGAIN);
    assert(clock_source_wxhxfps_saved[VDEC_HEVC] == -1);
    assert(clock_source_wxhxfps_saved[VDEC_HEVCB] == -1 && back_rate == 664);
    back_error = 0;
    assert(vdec_source_changed_for_clk_set(VFORMAT_HEVC, 1280, 720, 30) == 22);
    assert(clock_source_wxhxfps_saved[VDEC_HEVC] == 1280*720*30);
    assert(clock_source_wxhxfps_saved[VDEC_HEVCB] == 1280*720*30);

    cpu = AM_MESON_CPU_MAJOR_ID_GXLX2;
    clock_real_clk[VDEC_HEVC] = 498;
    front.clk = NULL;
    assert(arch_hevc_clock_set(500) == -ENODEV && ccf_rate == 0);
    front.clk = &clock_storage;
    ccf_error = -EIO;
    assert(arch_hevc_clock_set(500) == -EIO && ccf_rate == 500*MHz);
    assert(clock_real_clk[VDEC_HEVC] == 498);
    ccf_error = 0;
    ccf_rate = 0;
    assert(arch_hevc_clock_set(500) == 500 && ccf_rate == 500*MHz);
    assert(clock_real_clk[VDEC_HEVC] == 500);
    puts("PASS: 256 CPU IDs, registration, both power paths, four codecs, absent getter and balanced backend release");
    puts("PASS: missing mux and rejected rate preserve applied rate; same-source retry on single and dual HEVC clock paths");
    puts("PASS: VDEC unmatched release, firmware-on cleanup, shared ownership and reopen");
}
'''

with tempfile.TemporaryDirectory(prefix='e900-hevc-clock-') as temporary:
    root = Path(temporary)
    files = {CLOCK/'clk.c', CLOCK/'clk.h', CLOCK/'clkg12.c', POWER, VDEC,
             Path('drivers/common/chips/decoder_cpu_ver_info.h')}
    for entry in json.loads((PORT/'tests/source-fixtures.json').read_text()):
        file = Path(entry['path'])
        if file not in files:
            continue
        data = (AUDIT/'sources'/entry['path'].replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry['sha256'], file
        (root/file).parent.mkdir(parents=True, exist_ok=True)
        (root/file).write_bytes(data)
    for patch in (PORT/'patches/media/0002-gxlx2-experimental-clock-registration.patch',
                  PATCH, PORT/'patches/media/0006-retry-failed-clock-changes.patch',
                  PORT/'patches/media/0007-avoid-vdec-power-reference-underflow.patch'):
        subprocess.run(['git', 'apply', str(patch)], cwd=root, check=True)
    chip = (root/'drivers/common/chips/decoder_cpu_ver_info.h').read_text()
    ids = re.search(r'enum AM_MESON_CPU_MAJOR_ID\s*\{[^}]+\};', chip).group()
    clk_header = (root/CLOCK/'clk.h').read_text()
    source = (root/CLOCK/'clk.c').read_text()
    arch = (root/CLOCK/'clkg12.c').read_text()
    ccf = arch[arch.index('static int vdec_set_clk(int dec, int rate)'):]
    ccf_hevc = arch[arch.rindex('static int hevc_clock_set(int clk)\n{'):]
    power = (root/POWER).read_text()
    register = re.search(r'(register_vdec_clk_mgr\(cpus, VDEC_HEVC, [^\n]+\n\s*if \([^\n]+\n[^\n]+)',
                         clk_header)[1]
    legacy_on = re.search(r'\t{4}/\* enable hevc clock \*/\n(.*?)\n\t{4}/\* power up hevc memories \*/',
                          power, re.S)[1]
    legacy_off = re.search(r'\t{4}/\* disable hevc clock \*/\n(.*?)\n\t{4}/\* hevc power off \*/',
                           power, re.S)[1]
    c = root/'test.c'
    c.write_text('#include <errno.h>\n' + PRELUDE + ids + '\n' + '\n'.join((
        function(clk_header, 'vdec_has_hevc_back_clock'),
        'static void register_hevc_clocks(void) { int *cpus = NULL;\n'+register+'\n}',
        function(source, 'vdec_source_changed_for_clk_set'),
        function(source, 'vdec_clk_get'),
        function(power, 'pm_vdec_clock_on'),
        function(power, 'pm_vdec_clock_off'),
        function((root/VDEC).read_text(), 'vdec_poweron'),
        function((root/VDEC).read_text(), 'vdec_poweroff'),
        'static void legacy_clock_on(void) {\n'+legacy_on+'\n}',
        'static void legacy_clock_off(void) {\n'+legacy_off+'\n}',
        function(arch, 'hevc_back_clock_off')
        .replace('hevc_back_clock_off(', 'arch_back_clock_off(', 1),
        function(ccf, 'vdec_set_clk'),
        function(ccf_hevc, 'hevc_clock_set').replace('hevc_clock_set(', 'arch_hevc_clock_set(', 1),
    )) + MAIN)
    executable = root/'test'
    subprocess.run([shutil.which('clang') or 'cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror',
                    str(c), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
