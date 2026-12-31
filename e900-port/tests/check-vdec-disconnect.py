#!/usr/bin/env python3
"""Exercise decoder reset and release ordering in the pinned driver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/utils/vdec.c'
manifest = json.loads((PORT / 'tests/source-fixtures.json').read_text())
fixture = next(item for item in manifest
               if item['repo'] == 'CoreELEC/media_modules-aml' and item['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']


def function(source, name):
    end = source.index(f'EXPORT_SYMBOL({name});')
    start = source.rindex(f'\nint {name}(', 0, end)
    return source[start:end]


with tempfile.TemporaryDirectory(prefix='e900-vdec-disconnect-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)],
                           cwd=root, check=True)
        if patch.name.startswith('0055-'):
            break
    source = driver.read_text()
    helper = source[source.index('static int vdec_wait_disconnected('):
                    source.index('\nint vdec_disconnect(')]
    create = source[source.index('struct vdec_s *vdec_create('):
                    source.index('EXPORT_SYMBOL(vdec_create);')]
    assert 'init_completion(&vdec->inactive_done);\n\tcomplete_all(&vdec->inactive_done);' in create
    retire_at = source.index('list_del(', source.index('&disconnecting_list, list)'))
    retire = source[retire_at:source.index('\n\t\t}', retire_at)]
    dispatch_at = source.index('vdec->run(vdec, mask, vdec_callback, core);')
    dispatch = 'dispatch_next(vdec);'
    dispatch_order = (retire, dispatch) if retire_at < dispatch_at else (dispatch, retire)
    assert retire.index('list_del(') < retire.index('VDEC_STATUS_DISCONNECTED') < retire.index('complete_all(')
    claim = source.split('/* A disconnect can arrive while the codec checks readiness. */', 1)[1]
    claim = claim[:claim.index('#ifdef CONFIG_AMLOGIC_MEDIA_MULTI_DEC')]
    assert claim.index('mutex_lock(') < claim.index('next_status == VDEC_STATUS_DISCONNECTED')
    assert claim.index('vdec = NULL;') < claim.index('worker = vdec;')
    assert claim.index('worker = vdec;') < claim.index('VDEC_STATUS_ACTIVE') < claim.index('mutex_unlock(')
    assert 'READ_ONCE(vdec->next_status) == VDEC_STATUS_DISCONNECTED' in source
    begin_release = source[source.index('static void vdec_force_unlink('):
                           source.index('st_userdata *get_vdec_userdata_ctx()')]
    release = source[source.index('void vdec_release('):source.index('EXPORT_SYMBOL(vdec_release);')]
    scheduler = source[source.index('static int vdec_core_thread('):
                       source.index('void vdec_power_reset(', dispatch_at)]
    assert scheduler.index('mutex_lock(&vdec_dispatch_mutex)') < scheduler.index('vdec_ready_to_run(')
    assert scheduler.index('vdec->run(') < scheduler.index('mutex_unlock(&vdec_dispatch_mutex)')
    assert 'mask = vdec_release_irq_routes(vdec, mask);' in scheduler
    assert '(vdec->next_status == VDEC_STATUS_DISCONNECTED) &&\n\t\t\t    !vdec->sched_mask)' in scheduler
    assert release.index('vdec_begin_release(') < release.index('vdec_sync_routed_irqs(')
    assert release.index('vdec_sync_routed_irqs(') < release.index('vdec_unregister(')
    assert release.index('vdec_unregister(') < release.index('vdec_end_release(')
    pair_release = source[source.index('static bool vdec_begin_pair_release('):
                          source.index('EXPORT_SYMBOL(vdec_release_pair);')]

    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdio.h>

enum { VDEC_STATUS_DISCONNECTED, VDEC_STATUS_CONNECTED, VDEC_STATUS_ACTIVE };
enum { VFRAME_EVENT_PROVIDER_START };
enum { VDEC_INPUT_TARGET_VLD, VDEC_INPUT_TARGET_HEVC };
enum { ASSIST_MBOX1_MASK, HEVC_ASSIST_MBOX0_IRQ_REG };
#define VDEC_IRQ_MAX 3
struct completion { unsigned int done; int released; };
struct provider { const char *name; };
struct input { int target; };
struct dimensions { unsigned int width, height; };
struct vdec_s {
    int id, status, next_status, mc_loaded, list;
    unsigned long sched_mask;
    struct completion inactive_done;
    struct vdec_s *master, *slave;
    struct provider vframe_provider;
    const char *vf_provider_name;
    struct dimensions *sys_info;
    struct input input;
    void (*reset)(struct vdec_s *);
    void (*prepare_release)(struct vdec_s *);
};
struct vdec_isr_context_s { struct vdec_s *vdec, *irq_vdec; int irq; };
struct vdec_core_s {
    int sem, connected_vdec_list;
    unsigned long sched_mask;
    struct vdec_s *last_vdec, *active_hevc, *active_vdec;
    struct vdec_isr_context_s isr_context[VDEC_IRQ_MAX];
};
static struct vdec_core_s core;
static struct vdec_core_s *vdec_core = &core;
static int vdec_mutex, vdec_dispatch_mutex, wakes, waits, unregistrations, registrations, notifications;
static int resets, input_releases, input_inits, input_prepares, frame_checks, timeouts;
static int forced_stops;
static int sync_count, dispatch_waits;
static struct vdec_s *dispatching;
static struct vdec_s *irq_pending;
static bool finish_in_irq;
static struct vdec_s *work_pending;
static bool finish_on_dispatch_exit;
static struct vdec_s *pair_master, *pair_slave;
static int unpublished, drained, drained_mask, unbound, destroyed, shared_released, release_events;

#define pr_debug(...) ((void)0)
#define pr_err(...) (++timeouts)
#define msecs_to_jiffies(ms) (ms)
#define vdec_core_lock(c) (0UL)
#define vdec_core_unlock(c, flags) ((void)(flags))
#define WRITE_VREG(reg, value) assert((value) == 0)
#define WRITE_ONCE(target, value) ((target) = (value))
#define READ_ONCE(target) (target)
#define spin_lock(lock) ((void)0)
#define spin_unlock(lock) ((void)0)
#define spin_lock_irqsave(lock, flags) ((flags) = 0)
#define spin_unlock_irqrestore(lock, flags) ((void)(flags))
#define BIT(n) (1UL << (n))

static void amvdec_stop(void)
{
    assert(!irq_pending && "forced stop ran before its mailbox drained");
    assert(!work_pending && "forced stop ran before codec work drained");
    ++forced_stops;
}
static void amhevc_stop(void) { amvdec_stop(); }
static void mutex_lock(int *lock)
{
    if (lock == &vdec_dispatch_mutex && dispatching) {
        ++dispatch_waits;
        if (finish_on_dispatch_exit) {
            dispatching->list = 0;
            dispatching->status = VDEC_STATUS_DISCONNECTED;
            dispatching->inactive_done.done = UINT_MAX;
        }
        dispatching = NULL;
    }
    assert((*lock)++ == 0);
}
static void mutex_unlock(int *lock) { assert(--(*lock) == 0); }
static void up(int *sem) { (void)sem; ++wakes; }
static void list_add_tail(int *entry, int *list) { (void)list; assert((*entry)++ == 0); }
static void list_del(int *entry) { assert(--(*entry) == 0); }
static void list_del_init(int *entry) { assert(!dispatching); *entry = 0; }
static void synchronize_irq(int irq)
{
    assert(irq >= 0 && !dispatching);
    if (irq_pending && irq == 42) {
        assert(!core.isr_context[0].vdec);
        assert(vdec_dispatch_mutex);
        if (finish_in_irq)
            irq_pending->status = VDEC_STATUS_CONNECTED;
        irq_pending = NULL;
        core.isr_context[0].irq_vdec = NULL;
    }
    ++sync_count;
}
static void reinit_completion(struct completion *c) { c->done = 0; }
static void complete_all(struct completion *c)
{
    assert(!c->released && "scheduler confirmed a decoder after it was released");
    c->done = UINT_MAX;
}
static int completion_done(struct completion *c)
{
    assert(!c->released && "checked the completion of a released decoder");
    return c->done != 0;
}
static int wait_for_completion_timeout(struct completion *c, int delay)
{
    assert(!vdec_mutex && delay == 2000);
    assert(!c->released);
    ++waits;
    if (!c->done)
        return 0;
    if (c->done != UINT_MAX)
        --c->done;
    return 1;
}
static void vdec_set_status(struct vdec_s *vdec, int status) { vdec->status = status; }
static void vdec_set_next_status(struct vdec_s *vdec, int status)
{
    if (status == VDEC_STATUS_DISCONNECTED)
        assert(vdec_mutex);
    vdec->next_status = status;
}
static void vf_unreg_provider(struct provider *p) { assert(p->name); ++unregistrations; }
static void vf_reg_provider(struct provider *p) { assert(p->name); ++registrations; }
static void vf_notify_receiver(const char *name, int event, struct vdec_s *vdec)
{
    assert(name && event == VFRAME_EVENT_PROVIDER_START && !vdec->list);
    ++notifications;
}
static void decoder_reset(struct vdec_s *vdec) { assert(!vdec->list); ++resets; }
static void vdec_input_release(struct input *input) { (void)input; ++input_releases; }
static void vdec_input_init(struct input *input, struct vdec_s *vdec)
{
    assert(input == &vdec->input);
    ++input_inits;
}
static void vdec_input_prepare_bufs(struct input *input, unsigned int width, unsigned int height)
{
    (void)input;
    assert(width == 3840 && height == 2160);
    ++input_prepares;
}
static void vdec_frame_check_init(struct vdec_s *vdec) { assert(vdec->list); ++frame_checks; }
''' + function(source, 'vdec_connect') + helper + function(source, 'vdec_disconnect') + begin_release +
        function(source, 'vdec_reset') + function(source, 'vdec_v4l2_reset') + '''
static void retire(struct vdec_s *vdec)
{
    assert(vdec->next_status == VDEC_STATUS_DISCONNECTED);
    ''' + retire + '''
}

/* With the next codec blocked in run(), close has time to finish or time out. */
static void dispatch_next(struct vdec_s *retiring)
{
    assert(!vdec_disconnect(retiring));
    retiring->inactive_done.released = 1;
}

static void check_retirement_order(void)
{
    /* Model the instance after list_move() into the scheduler's private list. */
    struct vdec_s retired = {
        .status = VDEC_STATUS_CONNECTED, .next_status = VDEC_STATUS_DISCONNECTED, .list = 1,
    };
    struct vdec_s *vdec = &retired;
    int last_wakes = wakes, last_waits = waits, last_timeouts = timeouts;
    ''' + '\n    '.join(dispatch_order) + '''
    assert(retired.status == VDEC_STATUS_DISCONNECTED && !retired.list);
    assert(wakes == last_wakes && waits == last_waits && timeouts == last_timeouts);
}
''' + r'''
static void assert_unmodified(struct vdec_s *vdec)
{
    assert(vdec->mc_loaded == 1);
    assert(!unregistrations && !registrations && !notifications && !resets);
    assert(!input_releases && !input_inits && !input_prepares && !frame_checks);
}

static void check_close_after_disengagement(int master_first)
{
    struct vdec_s primary = { 0 };
    struct vdec_s peer = { 0 };
    struct vdec_s *first = master_first ? &primary : &peer;
    struct vdec_s *second = master_first ? &peer : &primary;
    int last_wakes = wakes, last_waits = waits, last_timeouts = timeouts;

    primary.slave = &peer;
    peer.master = &primary;
    complete_all(&primary.inactive_done);
    complete_all(&peer.inactive_done);
    assert(!vdec_disconnect(first));
    /* vdec_release destroys one instance before its caller closes the other. */
    first->inactive_done.released = 1;
    assert(!vdec_disconnect(second));
    assert(wakes == last_wakes && waits == last_waits && timeouts == last_timeouts);
    assert(!forced_stops);
}

static void stop_codec_work(struct vdec_s *vdec)
{
    assert(vdec == work_pending && !irq_pending && vdec_dispatch_mutex);
    work_pending = NULL;
}

static void check_timed_out_close(void)
{
    struct vdec_s target = { .status = VDEC_STATUS_CONNECTED, .list = 1 };
    struct vdec_s other = { .status = VDEC_STATUS_ACTIVE, .list = 1 };
    struct vdec_s retired = { .status = VDEC_STATUS_DISCONNECTED };
    assert(!dispatch_waits && !sync_count && !forced_stops);
    complete_all(&retired.inactive_done);
    assert(!vdec_begin_release(&retired));
    assert(!vdec_dispatch_mutex);

    core.isr_context[0] = (struct vdec_isr_context_s){ .vdec = &target, .irq = 42 };
    core.isr_context[1] = (struct vdec_isr_context_s){ .vdec = &other, .irq = 43 };
    core.isr_context[2].irq = -1;
    core.active_hevc = core.last_vdec = &target;
    core.active_vdec = &other;
    core.sched_mask = 3;
    target.sched_mask = 2;
    dispatching = &target;
    assert(vdec_begin_release(&target));
    assert(!dispatching && dispatch_waits == 1 && vdec_dispatch_mutex);
    assert(!target.list && !core.active_hevc && !core.last_vdec);
    assert(!target.sched_mask && core.sched_mask == 1 && other.list);
    assert(core.active_vdec == &other && core.isr_context[1].vdec == &other);
    assert(!core.isr_context[0].vdec && !forced_stops && sync_count == 1);
    vdec_sync_routed_irqs(&core);
    assert(sync_count == 3 && vdec_dispatch_mutex);
    mutex_unlock(&vdec_dispatch_mutex);

    target.status = VDEC_STATUS_ACTIVE;
    target.list = 1;
    dispatching = &target;
    core.isr_context[0].vdec = &target;
    core.isr_context[0].irq_vdec = irq_pending = &target;
    target.prepare_release = stop_codec_work;
    work_pending = &target;
    assert(vdec_begin_release(&target));
    assert(!target.list && dispatch_waits == 2 && forced_stops == 1 && sync_count == 4);
    mutex_unlock(&vdec_dispatch_mutex);

    target.status = VDEC_STATUS_ACTIVE;
    target.list = 1;
    dispatching = &target;
    finish_on_dispatch_exit = true;
    assert(!vdec_begin_release(&target));
    assert(!target.list && dispatch_waits == 3 && forced_stops == 1);
    assert(!vdec_dispatch_mutex);

    target.status = VDEC_STATUS_ACTIVE;
    target.list = 1;
    reinit_completion(&target.inactive_done);
    core.isr_context[0].irq_vdec = irq_pending = &target;
    finish_in_irq = true;
    assert(vdec_begin_release(&target));
    assert(!target.list && forced_stops == 1 && sync_count == 5);
    mutex_unlock(&vdec_dispatch_mutex);
}

static void vdec_release_event(void) { ++release_events; }
static void vdec_release(struct vdec_s *vdec) { assert(!vdec->slave); ++destroyed; }
static void vdec_unpublish(struct vdec_s *vdec)
{
    assert(!vdec->list && !core.active_hevc && !core.active_vdec && !core.last_vdec);
    assert(!unbound && !destroyed && !shared_released);
    assert(vdec == (unpublished ? pair_slave : pair_master));
    ++unpublished;
}
static void drain_paired_codec(struct vdec_s *vdec)
{
    int bit = vdec == pair_master ? 1 : 2;
    assert(vdec == pair_master || vdec == pair_slave);
    assert((unpublished == 2 || vdec_dispatch_mutex) && !unbound && !destroyed && !shared_released);
    assert(!(drained_mask & bit));
    drained_mask |= bit;
    ++drained;
}
static void vdec_unregister(struct vdec_s *vdec, int remaining)
{
    assert(unpublished == 2 && !destroyed && !shared_released);
    assert(!pair_master->prepare_release && !pair_slave->prepare_release);
    assert(vdec == (unbound ? pair_master : pair_slave));
    assert(remaining == (unbound ? 2 : 0));
    ++unbound;
}
static void vdec_end_release(bool excluded)
{
    assert(unbound == 2 && !shared_released);
    if (excluded)
        mutex_unlock(&vdec_dispatch_mutex);
}
static void vdec_release_input(struct vdec_s *vdec)
{
    assert(vdec == pair_master && !vdec_dispatch_mutex);
    assert(unbound == 2 && !destroyed && !shared_released);
    ++shared_released;
}
static void vdec_destroy(struct vdec_s *vdec)
{
    assert(shared_released == 1 && unbound == 2);
    assert(vdec == (destroyed ? pair_master : pair_slave));
    ++destroyed;
}
''' + pair_release + r'''
static void check_pair_release(bool primary_done, bool peer_done, bool peer_initialized)
{
    struct vdec_s primary = { .status = VDEC_STATUS_CONNECTED };
    struct vdec_s peer = { .status = VDEC_STATUS_CONNECTED };
    int last_waits = waits;
    unpublished = drained = drained_mask = unbound = destroyed = shared_released = release_events = 0;
    core.active_hevc = core.active_vdec = core.last_vdec = NULL;
    core.sched_mask = 0;
    pair_master = &primary;
    pair_slave = &peer;
    primary.slave = &peer;
    peer.master = &primary;
    primary.prepare_release = drain_paired_codec;
    if (peer_initialized)
        peer.prepare_release = drain_paired_codec;
    primary.list = !primary_done;
    peer.list = !peer_done;
    if (primary_done)
        complete_all(&primary.inactive_done);
    else
        core.active_vdec = &primary;
    if (peer_done)
        complete_all(&peer.inactive_done);
    else {
        core.active_hevc = &peer;
        peer.status = VDEC_STATUS_ACTIVE;
    }
    vdec_release_pair(&primary);
    assert(release_events == 1 && destroyed == 2 && drained == 1 + peer_initialized);
    assert(!primary.list && !peer.list && !vdec_dispatch_mutex);
    assert(waits == last_waits + (primary_done && peer_done ? 0 : primary_done ? 2 : 1));
}

int main(void)
{
    struct dimensions size = { 3840, 2160 };
    struct vdec_s primary = {
        .vframe_provider = { "primary" }, .vf_provider_name = "primary",
        .mc_loaded = 1, .sys_info = &size, .reset = decoder_reset,
    };
    struct vdec_s peer = {
        .vframe_provider = { "peer" }, .vf_provider_name = "peer",
        .mc_loaded = 1, .sys_info = &size, .reset = decoder_reset,
    };
    core.isr_context[0].irq = 42;
    core.isr_context[1].irq = -1;
    core.isr_context[2].irq = -1;
    complete_all(&primary.inactive_done);
    complete_all(&peer.inactive_done);
    assert(!vdec_wait_disconnected(&primary));
    assert(!wakes && !waits);
    primary.slave = &peer;
    peer.master = &primary;
    assert(!vdec_connect(&primary));
    assert(!completion_done(&primary.inactive_done) && !completion_done(&peer.inactive_done));
    primary.status = peer.status = VDEC_STATUS_ACTIVE;
    assert(vdec_reset(&primary) == -ETIMEDOUT);
    assert(primary.list && peer.list && timeouts == 1 && waits == 1);
    assert(primary.status == VDEC_STATUS_ACTIVE && peer.status == VDEC_STATUS_ACTIVE);
    assert(peer.next_status == VDEC_STATUS_DISCONNECTED);
    assert_unmodified(&primary);
    retire(&primary);
    assert(vdec_v4l2_reset(&primary, 2) == -ETIMEDOUT);
    assert(!primary.list && peer.list && timeouts == 2 && waits == 3);
    assert(completion_done(&primary.inactive_done));
    assert_unmodified(&primary);
    assert(!sync_count);
    retire(&peer);
    assert(!vdec_reset(&primary));
    assert(sync_count == 1);
    assert(primary.list && peer.list && waits == 3);
    assert(unregistrations == 2 && registrations == 2 && notifications == 2 && resets == 2);
    assert(input_releases == 1 && input_inits == 1 && input_prepares == 1);
    assert(!primary.mc_loaded && !peer.mc_loaded);

    assert(vdec_wait_disconnected(&peer) == -ETIMEDOUT);
    assert(primary.next_status == VDEC_STATUS_DISCONNECTED);
    retire(&primary);
    retire(&peer);
    assert(!vdec_v4l2_reset(&primary, 2));
    assert(sync_count == 2);
    assert(primary.list && peer.list && frame_checks == 1 && resets == 4);
    assert(input_releases == 1 && registrations == 2);
    check_close_after_disengagement(1);
    check_close_after_disengagement(0);
    check_retirement_order();
    sync_count = 0;
    check_timed_out_close();
    check_pair_release(true, true, true);
    check_pair_release(true, false, true);
    check_pair_release(false, true, true);
    check_pair_release(false, false, true);
    check_pair_release(true, true, false);
    puts("PASS: reset waits for scheduler and peer, preserves buffers on timeout, and retries");
    puts("PASS: acknowledged close does not touch its released peer in either order");
    puts("PASS: scheduler confirms retirement before the next codec run");
    puts("PASS: timeout close waits for dispatch, unpublishes only the target, and handles late retirement");
    puts("PASS: pair close retires both routes, drains both codecs, and releases shared input exactly once");
}
''')
    subprocess.run(['cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(root / 'test')], check=True)
    subprocess.run([str(root / 'test')], check=True)
