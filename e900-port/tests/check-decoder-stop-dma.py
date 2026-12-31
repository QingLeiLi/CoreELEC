#!/usr/bin/env python3
"""Exercise the fixed decoder stop waits with idle and stuck DMA channels."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/utils/amvdec.c'
fixture = next(row for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

with tempfile.TemporaryDirectory(prefix='e900-stop-dma-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0055-'):
            break
    source = driver.read_text()
    vdec = source[source.index('static void amvdec_wait_stop_dma('):
                  source.index('EXPORT_SYMBOL(amvdec_stop);')]
    hevc = source[source.index('void amhevc_stop(void)\n{'):
                  source.index('EXPORT_SYMBOL(amhevc_stop);')]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>

enum { IMEM_DMA_CTRL, LMEM_DMA_CTRL, HEVC_IMEM_DMA_CTRL, HEVC_LMEM_DMA_CTRL,
       MPSR, CPSR, HEVC_MPSR, HEVC_CPSR, DOS_SW_RESET0, DOS_SW_RESET3,
       RESET0_REGISTER, RESET_VCPU, RESET_CCPU, AM_MESON_CPU_MAJOR_ID_M6 };

static unsigned long jiffies;
static unsigned int reads[4], timeouts, busy;
static const char *engine, *channel;
static unsigned int read_reg(unsigned int reg)
{
    ++jiffies;
    if (reg >= MPSR)
        return 0;
    ++reads[reg];
    return (busy & (1U << reg)) || reads[reg] < 2 ? 0x8001 : 0;
}
static void report(const char *fmt, const char *name, const char *lane, unsigned int status)
{
    assert(fmt && status == 0x8001);
    ++timeouts;
    engine = name;
    channel = lane;
}
#define HZ 100
#define time_after(a, b) ((long)((b) - (a)) < 0)
#define READ_VREG(reg) read_reg(reg)
#define WRITE_VREG(reg, val) do { (void)(reg); (void)(val); } while (0)
#define READ_RESET_REG(reg) read_reg(reg)
#define WRITE_RESET_REG(reg, val) WRITE_VREG(reg, val)
#define pr_err_ratelimited report
static unsigned int get_cpu_major_id(void) { return AM_MESON_CPU_MAJOR_ID_M6; }
static int has_hevc_vdec(void) { return 1; }
''' + vdec + hevc + r'''
int main(void)
{
    unsigned int reg;
    for (reg = 0; reg < 4; ++reg) {
        memset(reads, 0, sizeof(reads));
        jiffies = timeouts = 0;
        busy = 1U << reg;
        if (reg < 2)
            amvdec_stop();
        else
            amhevc_stop();
        assert(timeouts == 1 && reads[reg] == HZ / 10 + 1);
        assert(reads[reg ^ 1] == 2);
        assert(!strcmp(engine, reg < 2 ? "VDEC" : "HEVC"));
        assert(!strcmp(channel, reg & 1 ? "LMEM" : "IMEM"));
    }
    busy = timeouts = 0;
    memset(reads, 0, sizeof(reads));
    amvdec_stop();
    amhevc_stop();
    assert(!timeouts);
    puts("PASS: stop reports each stuck DMA channel and still checks its peer");
    return 0;
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
