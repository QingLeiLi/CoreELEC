#!/usr/bin/env python3
"""Verify DMC drain diagnostics leave hardware masks and completion conditions intact."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/utils/vdec.c'
fixture = next(row for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

with tempfile.TemporaryDirectory(prefix='e900-dmc-wait-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0056-'):
            break
    source = driver.read_text()
    close = source[source.index('static unsigned int vdec_vld_dmc_mask('):
                   source.index('static void vdec_enable_DMC(')]
    drain = source[source.index('void hevc_wait_ddr(void)\n{'):
                   source.index('void vdec_save_input_context(')]
    for reset in ('vdec_reset_core', 'hevc_reset_core'):
        body = source[source.index(f'void {reset}('):source.index(f'EXPORT_SYMBOL({reset});')]
        assert body.index('codec_dmcbus_write(DMC_REQ_CTRL') < body.index('vdec_dmc_wait_idle(')
        assert body.index('vdec_dmc_wait_idle(') < body.index('WRITE_VREG(DOS_SW_RESET')

    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#define HZ 5
#define AM_MESON_CPU_MAJOR_ID_M8B 0x1b
#define AM_MESON_CPU_MAJOR_ID_G12A 0x28
#define AM_MESON_CPU_MAJOR_ID_GXLX2 0x2a
#define AM_MESON_CPU_MAJOR_ID_SC2 0x32
#define VDEC_INPUT_TARGET_VLD 0
#define VDEC_INPUT_TARGET_HEVC 1
#define DMC_REQ_CTRL 0
#define DMC_CHAN_STS 0x32
#define TM2_REVB_DMC_CHAN_STS 0x33
#define IS_ERR_OR_NULL(p) (!(p))
#define READ_ONCE(x) (x)
#define module_param_named(...)
#define spin_lock_irqsave(lock, flags) ((flags) = 0)
#define spin_unlock_irqrestore(lock, flags) ((void)(flags))
#define time_after(a, b) ((long)((b) - (a)) < 0)
#define cpu_relax() ((void)0)
#define pr_debug(...) ((void)0)

struct vdec_s { struct vdec_input_s { unsigned int target; } input; void *dev; };
static unsigned long jiffies;
static unsigned int cpu, req, reads, writes, stops, busy_reads, busy_sample, idle_sample;
static unsigned int expected_reg, expected_mask, expected_req, warnings, traces;
static unsigned int observed_status;

static unsigned int get_cpu_major_id(void) { return cpu; }
static bool is_cpu_tm2_revb(void) { return false; }
static void vdec_stop_armrisc(unsigned int target) { assert(target <= VDEC_INPUT_TARGET_HEVC); ++stops; }
static void codec_dmcbus_write(unsigned int reg, unsigned int value)
{
    assert(reg == DMC_REQ_CTRL && !reads);
    req = value;
    ++writes;
}
static unsigned int codec_dmcbus_read(unsigned int reg)
{
    if (reg == DMC_REQ_CTRL)
        return req;
    assert(reg == expected_reg && req == expected_req);
    ++reads;
    ++jiffies;
    assert(reads <= busy_reads + 1);
    return reads <= busy_reads ? busy_sample : idle_sample;
}
static void pr_warn_ratelimited(const char *fmt, const char *op, unsigned int reg,
                                unsigned int mask, unsigned int status)
{
    assert(fmt && op && reg == expected_reg && mask == expected_mask);
    assert(!(status & mask) && reads > HZ && reads <= busy_reads);
    ++warnings;
}
static void pr_info_ratelimited(const char *fmt, const char *op, unsigned int reg,
                                unsigned int mask, unsigned int status, unsigned int seen,
                                unsigned int previous, unsigned long ticks)
{
    assert(fmt && op && reg == expected_reg && mask == expected_mask);
    assert(status == idle_sample && reads == busy_reads + 1 && ticks == reads);
    assert(!!seen == !!busy_reads && previous == (busy_reads ? busy_sample : 0));
    observed_status = status;
    ++traces;
}
''' + close + drain + r'''
static void prepare(unsigned int id, unsigned int mask, unsigned int busy,
                    unsigned int idle, unsigned int reads_while_busy)
{
    cpu = id;
    req = ~0U;
    reads = writes = stops = warnings = traces = 0;
    expected_mask = mask;
    expected_req = req & ~mask;
    expected_reg = id >= AM_MESON_CPU_MAJOR_ID_SC2 ? TM2_REVB_DMC_CHAN_STS : DMC_CHAN_STS;
    busy_reads = reads_while_busy;
    busy_sample = busy;
    idle_sample = idle;
}

int main(void)
{
    struct vdec_s v = { .input.target = VDEC_INPUT_TARGET_HEVC, .dev = &v };
    dmc_wait_trace = true;
    prepare(AM_MESON_CPU_MAJOR_ID_GXLX2, 1U << 4, 1U << 8, 1U << 4, 11);
    vdec_disable_DMC(&v);
    assert(reads == 12 && warnings == 1 && traces == 1 && stops == 1 && writes == 1);
    assert(req & (1U << 8));

    prepare(AM_MESON_CPU_MAJOR_ID_GXLX2, (1U << 4) | (1U << 8), 0, 1U << 8, 2);
    hevc_wait_ddr();
    assert(reads == 3 && observed_status == (1U << 8) && traces == 1 && !warnings);

    prepare(AM_MESON_CPU_MAJOR_ID_SC2, (1U << 4) | (1U << 8), 0, 1U << 4, 0);
    hevc_wait_ddr();
    assert(reads == 1 && traces == 1 && !warnings);

    dmc_wait_trace = false;
    v.input.target = VDEC_INPUT_TARGET_VLD;
    prepare(AM_MESON_CPU_MAJOR_ID_GXLX2, 1U << 13, 0, 1U << 13, 1);
    vdec_disable_DMC(&v);
    assert(reads == 2 && stops == 1 && !warnings && !traces);

    v.input.target = 0xff;
    prepare(AM_MESON_CPU_MAJOR_ID_GXLX2, 0, 0, 0, 0);
    vdec_disable_DMC(&v);
    assert(!reads && !writes && !stops);
    puts("PASS: DMC drain records the actual exit sample and keeps waiting after a busy warning");
    return 0;
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10)
