#!/usr/bin/env python3
"""Verify that multi-instance HEVC releases buffers after playback work drains."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/h265/vh265.c'
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())
fixture = next(row for row in fixtures
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

with tempfile.TemporaryDirectory(prefix='e900-hevc-stop-') as folder:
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
    start = source.index('static void vmh265_stop_sources(struct hevc_state_s *hevc)\n{')
    stop = source[start:source.index('static unsigned char get_data_check_sum', start)]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stddef.h>
#include <stdio.h>

enum { STAT_TIMER_ARM = 1, STAT_VDEC_RUN = 2, STAT_ISR_REG = 4, STAT_VF_HOOK = 8 };
enum { VDEC_IRQ_0, VDEC_HINTED, VDEC_NO_NEED_HINT, VFRAME_EVENT_PROVIDER_FR_END_HINT };
enum { DEC_RESULT_FREE_CANVAS = 50 };

struct hevc_state_s {
    int stat, uninit_list, dec_result, init_flag, first_sc_checked;
    int timer, work, timeout_work, notify_work, set_clk_work;
    void *gvs, *fw;
    const char *provider_name;
};
struct vdec_s { void *private; };
static struct hevc_state_s *session;
static int fr_hint_status, use_cma, vh265_vf_prov;
static int timer_stopped, irq_drained, local_released, canvas_released;
static int hw_stopped, workers_released, timed_out;

#define down(sema) ((void)0)
#define msleep(ms) assert(0 && "canvas cleanup never finished")
static void del_timer_sync(int *timer) { assert(timer == &session->timer); timer_stopped = 1; }
static void amhevc_stop(void)
{
    assert(workers_released == 4 && "firmware stopped while codec work was still pending");
    hw_stopped = 1;
}
static void vdec_free_irq(int irq, void *dev) { assert(irq == VDEC_IRQ_0 && dev == session); irq_drained = 1; }
static void vf_notify_receiver(const char *name, int event, void *data) { (void)name; (void)event; (void)data; }
static void vf_unreg_provider(int *provider) { assert(provider == &vh265_vf_prov); }
static void kfree(void *p) { assert(p); }
static void vfree(void *p) { assert(p); }
static void reset_process_time(struct hevc_state_s *hevc) { assert(hevc == session); }
static void dump_log(struct hevc_state_s *hevc) { assert(hevc == session); }

static void cancel_work_sync(int *work)
{
    assert(timer_stopped && irq_drained);
    if (work == &session->timeout_work && *work) {
        ++timed_out;
        session->work = 1;
    }
    *work = 0;
    ++workers_released;
}
static void hevc_local_uninit(struct hevc_state_s *hevc)
{
    assert(hevc == session && timer_stopped && irq_drained && hw_stopped);
    assert(!hevc->work && !hevc->timeout_work && !hevc->notify_work && !hevc->set_clk_work
           && "playback work still active at local buffer release");
    ++local_released;
}
static void vdec_schedule_work(int *work)
{
    assert(work == &session->work && !*work && session->dec_result == DEC_RESULT_FREE_CANVAS);
    assert(local_released == 1 && workers_released == 4);
    *work = 1;
}
static void flush_work(int *work)
{
    assert(work == &session->work && *work);
    *work = 0;
    session->uninit_list = 0;
    ++canvas_released;
}
static void uninit_mmu_buffers(struct hevc_state_s *hevc)
{
    assert(!hevc->work && local_released == 1 && canvas_released == use_cma);
}
''' + stop + r'''
static void check_stop(int cma, int pending, int pair)
{
    struct hevc_state_s state = {
        .stat = STAT_TIMER_ARM | STAT_VDEC_RUN | STAT_ISR_REG | STAT_VF_HOOK,
        .work = pending, .timeout_work = pending, .notify_work = pending, .set_clk_work = pending,
        .init_flag = 1, .first_sc_checked = 1,
    };
    struct vdec_s vdec = { &state };
    session = &state;
    state.gvs = state.fw = &state;
    use_cma = cma;
    timer_stopped = irq_drained = local_released = canvas_released = 0;
    hw_stopped = workers_released = timed_out = 0;
    if (pair) {
        vh265_prepare_release(&vdec);
        assert(!local_released && !canvas_released && !hw_stopped && workers_released == 4);
        workers_released = 0;
    }
    assert(!vmh265_stop(&state));
    assert(!state.stat && !state.gvs && !state.fw && !state.init_flag && !state.first_sc_checked);
    assert(timed_out == pending && canvas_released == cma);
}

int main(void)
{
    check_stop(0, 0, 0);
    check_stop(0, 1, 0);
    check_stop(1, 0, 0);
    check_stop(1, 1, 0);
    check_stop(1, 1, 1);
    puts("PASS: HEVC retires timers, IRQs and playback work before freeing buffers; CMA canvas cleanup still runs");
    return 0;
}
''')
    for config in ([], ['-DUSE_UNINIT_SEMA']):
        binary = root / 'test'
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *config, str(test),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
