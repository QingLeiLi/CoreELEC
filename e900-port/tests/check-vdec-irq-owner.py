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
        if patch.name.startswith('0053-'):
            break
    source = (root / SOURCE).read_text()
    avs = (root / AVS).read_text()
    assert 'vdec_request_irq(VDEC_IRQ_1, vavs_isr,\n\t\t\t"vavs-irq", (void *)hw)' in avs
    assert 'vavs_dec_id' not in avs
    callbacks = source[source.index('static DEFINE_MUTEX(vdec_irq_registration_mutex);'):
                       source.index('int vdec_check_rec_num_enough(')]
    work = source[source.index('struct vdec_irq_work {'):
                  source.index('struct decode_fps_s {')]
    routes = source[source.index('static void vdec_route_interrupt('):
                    source.index('/*\n * Set up secure protection')]
    request = source[source.index('s32 vdec_request_threaded_irq('):
                     source.index('EXPORT_SYMBOL(vdec_request_threaded_irq);')]
    release = source[source.index('void vdec_free_irq('):source.index('EXPORT_SYMBOL(vdec_free_irq);')]

    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

typedef int irqreturn_t;
typedef int s32;
typedef irqreturn_t (*irq_handler_t)(int, void *);
enum vdec_irq_num { VDEC_IRQ_0, VDEC_IRQ_1, VDEC_IRQ_HEVC_BACK, PARSER_IRQ, VDEC_IRQ_MAX };
enum vdec_type_e { VDEC_1, VDEC_HCODEC, VDEC_2, VDEC_HEVC, VDEC_HEVC_BACK, VDEC_MAX };
static const int cores_int[] = { VDEC_IRQ_1, PARSER_IRQ, VDEC_IRQ_0, VDEC_IRQ_0, VDEC_IRQ_HEVC_BACK };
enum { IRQ_HANDLED, IRQ_WAKE_THREAD, IRQF_ONESHOT };

struct vdec_s {
    irqreturn_t (*irq_handler)(struct vdec_s *, int);
    irqreturn_t (*threaded_irq_handler)(struct vdec_s *, int);
    int irq_cnt, irq_thread_cnt;
    unsigned long active_mask;
};
''' + work + r'''
struct core {
    int parallel_dec;
    struct vdec_s *last_vdec, *active_hevc, *active_vdec;
    struct vdec_isr_context_s isr_context[VDEC_IRQ_MAX];
    void *vdec_core_platform_device;
    int sem;
};
static struct core core;
static struct core *vdec_core = &core;
static int fail, requests, synced, old_calls, new_calls, thread_calls;
static struct vdec_s *last_thread;
static bool retire_in_hard;
static int racing, first_entered, second_waiting, second_done, release_first;
static int first_result, second_result;
static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t progress = PTHREAD_COND_INITIALIZER;
static _Thread_local bool is_second;

#define DEFINE_MUTEX(name) pthread_mutex_t name = PTHREAD_MUTEX_INITIALIZER
#define DEFINE_SPINLOCK(name) int name
static int callback_locked;
#define spin_lock_irqsave(lock, flags) do { (flags) = 0; assert(!(*(lock))++); ++callback_locked; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(!(flags) && !--(*(lock))); --callback_locked; } while (0)
#define READ_ONCE(x) (x)
#define BIT(x) (1UL << (x))
#define WRITE_ONCE(x, value) ((x) = (value))
#define pr_err(...) ((void)0)
static DEFINE_SPINLOCK(vdec_irq_callback_lock);
static void up(int *sem) { ++*sem; }

static void mutex_lock(pthread_mutex_t *lock)
{
    if (racing && is_second) {
        pthread_mutex_lock(&gate);
        second_waiting = 1;
        pthread_cond_broadcast(&progress);
        pthread_mutex_unlock(&gate);
    }
    assert(!pthread_mutex_lock(lock));
}
static void mutex_unlock(pthread_mutex_t *lock) { assert(!pthread_mutex_unlock(lock)); }
static int platform_get_irq(void *dev, int num) { (void)dev; return 20 + num; }
static int request_threaded_irq(int irq, irq_handler_t hard, irq_handler_t thread,
                                int flags, const char *name, void *cookie)
{
    assert(irq >= 20 && hard && thread && name && cookie && !callback_locked);
    assert(flags & IRQF_ONESHOT);
    if (++requests == 1 && racing) {
        pthread_mutex_lock(&gate);
        first_entered = 1;
        pthread_cond_broadcast(&progress);
        while (!release_first)
            pthread_cond_wait(&progress, &gate);
        pthread_mutex_unlock(&gate);
        return -EBUSY;
    }
    if (racing) {
        struct vdec_isr_context_s *c = cookie;
        assert(c->irq == -1 && "IRQ number was published before registration returned");
        assert(hard(irq, cookie) == IRQ_WAKE_THREAD);
    }
    return fail;
}
static void synchronize_irq(int irq) { assert(irq >= 20 && !callback_locked); ++synced; }
''' + callbacks + request + release + routes + r'''
static int old_handler(int irq, void *owner)
{
    assert(!callback_locked && irq == 20 && owner == &old_calls);
    ++old_calls;
    return IRQ_HANDLED;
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
    if (retire_in_hard) {
        assert(!vdec_release_irq_routes(vdec, BIT(VDEC_HEVC))
               && "core was released while its hard handler still ran");
        return IRQ_HANDLED;
    }
    return IRQ_WAKE_THREAD;
}

static int scheduled_thread(struct vdec_s *vdec, int index)
{
    assert(!callback_locked && index == VDEC_IRQ_0);
    last_thread = vdec;
    return IRQ_HANDLED;
}

static void *first_request(void *unused)
{
    (void)unused;
    first_result = vdec_request_threaded_irq(VDEC_IRQ_0, old_handler, NULL, 0, "first", &old_calls);
    return NULL;
}

static void *second_request(void *unused)
{
    (void)unused;
    is_second = true;
    second_result = vdec_request_threaded_irq(VDEC_IRQ_0, new_handler, new_thread, 0, "second", &new_calls);
    pthread_mutex_lock(&gate);
    second_done = 1;
    pthread_cond_broadcast(&progress);
    pthread_mutex_unlock(&gate);
    return NULL;
}

static void test_first_registration(void)
{
    pthread_t first, second;
    struct vdec_isr_context_s *c = &core.isr_context[VDEC_IRQ_0];
    struct vdec_s scheduled = { .irq_handler = scheduled_handler };
    racing = 1;
    requests = 0;
    c->irq = -1;
    core.parallel_dec = 1;
    core.last_vdec = core.active_hevc = &scheduled;
    assert(!pthread_create(&first, NULL, first_request, NULL));
    pthread_mutex_lock(&gate);
    while (!first_entered)
        pthread_cond_wait(&progress, &gate);
    pthread_mutex_unlock(&gate);

    assert(!pthread_create(&second, NULL, second_request, NULL));
    pthread_mutex_lock(&gate);
    while (!second_waiting && !second_done)
        pthread_cond_wait(&progress, &gate);
    release_first = 1;
    pthread_cond_broadcast(&progress);
    pthread_mutex_unlock(&gate);
    assert(!pthread_join(first, NULL));
    assert(!pthread_join(second, NULL));

    assert(first_result == -EIO && second_result == 0);
    assert(requests == 2 && c->irq == 20 && c->dev_id == &new_calls
           && "concurrent registration succeeded without a registered IRQ");
    assert(scheduled.irq_cnt == 0);
    assert(vdec_thread_isr(20, c) == IRQ_HANDLED && thread_calls == 2);
    assert(!scheduled.irq_thread_cnt);
    core.last_vdec = core.active_hevc = NULL;
}

int main(void)
{
    struct vdec_isr_context_s *c = &core.isr_context[VDEC_IRQ_0];
    struct vdec_s scheduled = { .irq_handler = scheduled_handler, .threaded_irq_handler = scheduled_thread };
    struct vdec_s next = { .threaded_irq_handler = scheduled_thread };
    c->irq = -1;
    fail = 1;
    assert(vdec_request_threaded_irq(VDEC_IRQ_0, old_handler, NULL, 0, "old", &old_calls) == -EIO);
    assert(c->irq == -1 && !c->dev_isr && !c->dev_id);
    vdec_free_irq(VDEC_IRQ_0, &old_calls);
    assert(!synced);
    fail = 0;
    assert(!vdec_request_threaded_irq(VDEC_IRQ_0, old_handler, NULL, 0, "old", &old_calls));
    assert(vdec_isr(20, c) == IRQ_HANDLED && old_calls == 1);
    assert(!vdec_request_threaded_irq(VDEC_IRQ_0, new_handler, new_thread, 0, "new", &new_calls));
    assert(requests == 2 && c->irq == 20);
    vdec_free_irq(VDEC_IRQ_0, &old_calls);
    assert(c->dev_id == &new_calls && "stale release removed the registered IRQ callback");
    vdec_free_irq(VDEC_IRQ_0, NULL);
    assert(vdec_isr(20, c) == IRQ_WAKE_THREAD && new_calls == 1);
    /* Registration changes after the hard handler, before the queued thread. */
    assert(!vdec_request_threaded_irq(VDEC_IRQ_0, old_handler, NULL, 0, "old", &old_calls));
    assert(vdec_thread_isr(20, c) == IRQ_HANDLED && thread_calls == 1);
    assert(vdec_thread_isr(20, c) == IRQ_HANDLED && thread_calls == 1);
    assert(synced == 2);

    vdec_free_irq(VDEC_IRQ_0, &old_calls);
    assert(!c->dev_isr && !c->dev_threaded_isr && !c->dev_id && synced == 3);
    core.last_vdec = &scheduled;
    vdec_route_interrupt(&scheduled, BIT(VDEC_HEVC));
    assert(vdec_isr(20, c) == IRQ_WAKE_THREAD && scheduled.irq_cnt == 1);
    assert(!vdec_release_irq_routes(&scheduled, BIT(VDEC_HEVC)) && c->vdec == &scheduled);
    assert(!core.sem);
    core.last_vdec = &next;
    assert(vdec_thread_isr(20, c) == IRQ_HANDLED && last_thread == &scheduled);
    assert(scheduled.irq_thread_cnt == 1 && !next.irq_thread_cnt);
    assert(core.sem == 1);
    assert(vdec_release_irq_routes(&scheduled, BIT(VDEC_HEVC)) == BIT(VDEC_HEVC));
    assert(!c->vdec);
    core.last_vdec = &scheduled;
    assert(vdec_isr(20, c) == IRQ_HANDLED && scheduled.irq_cnt == 1);
    vdec_route_interrupt(&scheduled, BIT(VDEC_HEVC) | BIT(VDEC_2));
    scheduled.active_mask = BIT(VDEC_2);
    assert(!vdec_release_irq_routes(&scheduled, BIT(VDEC_HEVC)));
    scheduled.active_mask = 0;
    assert(vdec_release_irq_routes(&scheduled, BIT(VDEC_HEVC) | BIT(VDEC_2)) ==
           (BIT(VDEC_HEVC) | BIT(VDEC_2)));
    vdec_route_interrupt(&scheduled, BIT(VDEC_HEVC));
    retire_in_hard = true;
    assert(vdec_isr(20, c) == IRQ_HANDLED && core.sem == 2);
    assert(vdec_release_irq_routes(&scheduled, BIT(VDEC_HEVC)) == BIT(VDEC_HEVC));
    retire_in_hard = false;
    test_first_registration();
    puts("PASS: threaded IRQ follows the original legacy callback or scheduled decoder");
    puts("PASS: core handoff waits for both hard-only and threaded mailbox delivery");
    puts("PASS: a concurrent requester retries after the first IRQ registration fails");
    puts("PASS: IRQ cleanup preserves a different registration, drains in-flight delivery, and retains scheduler routing");
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-pthread', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=15)
