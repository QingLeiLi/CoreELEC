#!/usr/bin/env python3
"""Verify ownership of the legacy callback on shared decoder IRQs."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/utils/vdec.c'
AVS = 'drivers/frame_provider/decoder/avs_multi/avs_multi.c'
files = (SOURCE, AVS)
fixtures = {row['path']: row['sha256']
            for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
            if row['repo'] == 'CoreELEC/media_modules-aml'}

with tempfile.TemporaryDirectory(prefix='e900-irq-owner-') as folder:
    root = Path(folder)
    for name in files:
        data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[name]
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if any(f'+++ b/{name}\n' in patch.read_text() for name in files):
            subprocess.run(['git', 'apply', *(f'--include={name}' for name in files), str(patch)],
                           cwd=root, check=True)
        if patch.name.startswith('0050-'):
            break
    source = (root / SOURCE).read_text()
    avs = (root / AVS).read_text()
    assert 'vdec_request_irq(VDEC_IRQ_1, vavs_isr,\n\t\t\t"vavs-irq", (void *)hw)' in avs
    assert 'vavs_dec_id' not in avs
    callbacks = source[source.index('static DEFINE_SPINLOCK(vdec_irq_callback_lock);'):
                       source.index('int vdec_check_rec_num_enough(')]
    request = source[source.index('s32 vdec_request_threaded_irq('):
                     source.index('EXPORT_SYMBOL(vdec_request_threaded_irq);')]
    release = source[source.index('void vdec_free_irq('):source.index('EXPORT_SYMBOL(vdec_free_irq);')]

    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

typedef int irqreturn_t;
typedef int s32;
typedef irqreturn_t (*irq_handler_t)(int, void *);
enum vdec_irq_num { VDEC_IRQ_0, VDEC_IRQ_1, VDEC_IRQ_HEVC_BACK, PARSER_IRQ, VDEC_IRQ_MAX };
enum { IRQ_HANDLED, IRQ_WAKE_THREAD, IRQF_ONESHOT };

struct vdec_s {
    irqreturn_t (*irq_handler)(struct vdec_s *, int);
    irqreturn_t (*threaded_irq_handler)(struct vdec_s *, int);
    int irq_cnt, irq_thread_cnt;
};
struct vdec_isr_context_s {
    int index, irq;
    irq_handler_t dev_isr, dev_threaded_isr;
    void *dev_id;
    struct vdec_s *vdec;
};
struct core {
    int parallel_dec;
    struct vdec_s *last_vdec, *active_hevc, *active_vdec;
    struct vdec_isr_context_s isr_context[VDEC_IRQ_MAX];
    void *vdec_core_platform_device;
};
static struct core core;
static struct core *vdec_core = &core;
static int fail, requests, synced, old_calls, new_calls, thread_calls;

#define DEFINE_SPINLOCK(name) int name
static int callback_locked;
#define spin_lock_irqsave(lock, flags) do { (flags) = 0; assert(!(*(lock))++); ++callback_locked; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(!(flags) && !--(*(lock))); --callback_locked; } while (0)
#define READ_ONCE(x) (x)
#define pr_err(...) ((void)0)

static int platform_get_irq(void *dev, int num) { (void)dev; return 20 + num; }
static int request_threaded_irq(int irq, irq_handler_t hard, irq_handler_t thread,
                                int flags, const char *name, void *cookie)
{
    (void)flags;
    assert(irq >= 20 && hard && thread && name && cookie && !callback_locked);
    ++requests;
    return fail;
}
static void synchronize_irq(int irq) { assert(irq >= 20 && !callback_locked); ++synced; }
''' + callbacks + request + release + r'''
static int old_handler(int irq, void *owner)
{
    assert(!callback_locked && irq == 20 && owner == &old_calls);
    ++old_calls;
    return IRQ_WAKE_THREAD;
}
static int new_handler(int irq, void *owner)
{
    assert(!callback_locked && irq == 20 && owner == &new_calls);
    ++new_calls;
    return IRQ_WAKE_THREAD;
}
static int new_thread(int irq, void *owner)
{
    assert(!callback_locked && irq == 20 && owner == &new_calls);
    ++thread_calls;
    return IRQ_HANDLED;
}
static int scheduled_handler(struct vdec_s *vdec, int index)
{
    assert(!callback_locked && vdec == core.last_vdec && index == VDEC_IRQ_0);
    return IRQ_WAKE_THREAD;
}

int main(void)
{
    struct vdec_isr_context_s *c = &core.isr_context[VDEC_IRQ_0];
    struct vdec_s scheduled = { .irq_handler = scheduled_handler };
    c->irq = -1;
    fail = 1;
    assert(vdec_request_threaded_irq(VDEC_IRQ_0, old_handler, NULL, 0, "old", &old_calls) == -EIO);
    assert(c->irq == -1 && !c->dev_isr && !c->dev_id);
    vdec_free_irq(VDEC_IRQ_0, &old_calls);
    assert(!synced);
    fail = 0;
    assert(!vdec_request_threaded_irq(VDEC_IRQ_0, old_handler, NULL, 0, "old", &old_calls));
    assert(vdec_isr(20, c) == IRQ_WAKE_THREAD && old_calls == 1);
    assert(!vdec_request_threaded_irq(VDEC_IRQ_0, new_handler, new_thread, 0, "new", &new_calls));
    assert(requests == 2 && c->irq == 20);
    vdec_free_irq(VDEC_IRQ_0, &old_calls);
    assert(c->dev_id == &new_calls && "stale release removed the registered IRQ callback");
    vdec_free_irq(VDEC_IRQ_0, NULL);
    assert(vdec_isr(20, c) == IRQ_WAKE_THREAD && new_calls == 1);
    assert(vdec_thread_isr(20, c) == IRQ_HANDLED && thread_calls == 1);
    assert(synced == 2);

    vdec_free_irq(VDEC_IRQ_0, &new_calls);
    assert(!c->dev_isr && !c->dev_threaded_isr && !c->dev_id && synced == 3);
    core.last_vdec = &scheduled;
    assert(vdec_isr(20, c) == IRQ_WAKE_THREAD && scheduled.irq_cnt == 1);
    puts("PASS: IRQ cleanup preserves a different registration, drains in-flight delivery, and retains scheduler routing");
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
