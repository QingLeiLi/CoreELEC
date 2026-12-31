#!/usr/bin/env python3
"""Exercise the fixed media driver's fence pool initialization and slot admission."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
ROOT = 'drivers/frame_provider/decoder/'
SOURCES = [ROOT + name for name in ('utils/vdec_sync.c', 'utils/vdec_sync.h',
                                    'h264_multi/vmh264.c', 'h265/vh265.c', 'vp9/vvp9.c')]
fixtures = {item['path']: item for item in json.loads((PORT / 'tests/source-fixtures.json').read_text())
            if item['repo'] == 'CoreELEC/media_modules-aml'}

with tempfile.TemporaryDirectory(prefix='e900-vdec-fence-') as folder:
    root = Path(folder)
    for name in SOURCES:
        data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[name]['sha256']
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if any(f'+++ b/{name}\n' in patch.read_text() for name in SOURCES):
            subprocess.run(['git', 'apply', *[f'--include={name}' for name in SOURCES], str(patch)],
                           cwd=root, check=True)
        if patch.name.startswith('0038-'):
            break
    source = (root / SOURCES[0]).read_text()
    pool = source[source.index('#define VDEC_SYNC_COUNT'):source.index('extern u32 debug;')]
    acquire = source[source.index('struct vdec_sync *vdec_sync_get(void)'):
                     source.index('EXPORT_SYMBOL(vdec_sync_get);')]
    initialize = source[source.index('void vdec_sync_core_init(void)'):
                        source.index('EXPORT_SYMBOL(vdec_sync_core_init);')]
    create = source[source.index('int vdec_timeline_create('):
                    source.index('EXPORT_SYMBOL(vdec_timeline_create);')]
    for codec, init in (('h264', 'vh264_init(hw)'), ('h265', 'vh265_init(pdata)'), ('vp9', 'vvp9_init(pdata)')):
        name, = (name for name in SOURCES if f'/{codec}' in name)
        probe = (root / name).read_text().split(f'static int ammvdec_{codec}_probe(', 1)[1]
        create_at = probe.index('vdec_timeline_create(pdata->sync, DRIVER_NAME) < 0')
        init_at = probe.index(f'if ({init} < 0)')
        put_at = probe.index('vdec_timeline_put(pdata->sync);')
        assert create_at < init_at < put_at < probe.index('vdec_core_request(')
        assert 'pdata->sync = NULL;' in probe[create_at:init_at]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

typedef unsigned long ulong;
typedef unsigned char u8;
typedef pthread_mutex_t spinlock_t;
struct codec_mm_s;
struct codec_mm_cb_s {
    void (*func)(struct codec_mm_s *, struct codec_mm_cb_s *);
    void *private_data;
};
struct vdec_sync {
    atomic_int use_flag;
    char name[32];
    struct sync_timeline *timeline;
    struct codec_mm_cb_s release_callback[64];
};
struct sync_timeline { struct vdec_sync *parent_sync; };

static atomic_int allocations;
static atomic_int lock_initializations;
static atomic_int fail_allocation = 1;
static void *vzalloc(size_t size)
{
    atomic_fetch_add(&allocations, 1);
    return atomic_exchange(&fail_allocation, 0) ? NULL : calloc(1, size);
}
static void vdec_fence_buffer_count_decrease(struct codec_mm_s *mm, struct codec_mm_cb_s *cb)
{
    (void)mm;
    (void)cb;
}
static void spin_lock_init(spinlock_t *lock)
{
    atomic_fetch_add(&lock_initializations, 1);
    assert(pthread_mutex_init(lock, NULL) == 0);
}

#define DEFINE_MUTEX(name) pthread_mutex_t name = PTHREAD_MUTEX_INITIALIZER
#define mutex_lock(lock) assert(pthread_mutex_lock(lock) == 0)
#define mutex_unlock(lock) assert(pthread_mutex_unlock(lock) == 0)
#define spin_lock_irqsave(lock, flags) do { (flags) = 0; mutex_lock(lock); } while (0)
#define spin_unlock_irqrestore(lock, flags) do { (void)(flags); mutex_unlock(lock); } while (0)
#define atomic_read(value) atomic_load(value)
#define atomic_set(value, new_value) atomic_store(value, new_value)
#define READ_ONCE(value) (value)
#define pr_err(...) ((void)0)
#define pr_info(...) ((void)0)
static struct sync_timeline timeline;
static int fail_timeline = 1;
static struct sync_timeline *sync_timeline_create(const char *name)
{
    (void)name;
    return fail_timeline ? NULL : &timeline;
}
''' + pool + acquire + initialize + create + r'''
static void *open_decoder(void *unused)
{
    (void)unused;
    return vdec_sync_get();
}

int main(void)
{
    pthread_t threads[2];
    void *owners[2];
    struct vdec_sync *slots[VDEC_SYNC_COUNT - 2];
    struct vdec_sync *slot;
    int i;

    assert(vdec_sync_get() == NULL);
    for (i = 0; i < 2; i++)
        assert(pthread_create(&threads[i], NULL, open_decoder, NULL) == 0);
    for (i = 0; i < 2; i++)
        assert(pthread_join(threads[i], &owners[i]) == 0);
    assert(owners[0] && owners[1] && owners[0] != owners[1]);
    vdec_sync_core_init();
    assert(atomic_load(&allocations) == 2);
    assert(atomic_load(&lock_initializations) == 1);
    for (i = 0; i < VDEC_SYNC_COUNT - 2; i++) {
        slot = vdec_sync_get();
        assert(slot && slot->release_callback[63].private_data == slot);
        assert(slot->release_callback[63].func == vdec_fence_buffer_count_decrease);
        slots[i] = slot;
    }
    assert(vdec_sync_get() == NULL);
    assert(vdec_timeline_create(slots[0], (u8 *)"decoder") == -ENOMEM);
    assert(slots[0]->timeline == NULL);
    assert(vdec_sync_get() == slots[0]);
    fail_timeline = 0;
    assert(vdec_timeline_create(slots[0], (u8 *)"decoder") == 0);
    assert(slots[0]->timeline == &timeline && timeline.parent_sync == slots[0]);
    assert(vdec_sync_get() == NULL);
    vdec_sync_release_slot(slots[0]);
    assert(slots[0]->timeline == NULL && vdec_sync_get() == slots[0]);
    assert(atomic_load(&allocations) == 2);
    return 0;
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-pthread',
                    str(test), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('PASS: decoder fence pool retries allocation, releases failed timelines, and reserves distinct reusable slots')
