#!/usr/bin/env python3
"""Run the pinned scatter growth and decoder map publication against allocation faults."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
BOX = 'drivers/frame_provider/decoder/utils/decoder_mmu_box.c'
SCATTER = 'drivers/amlogic/media/common/codec_mm/codec_mm_scatter.c'
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())


def pinned(name, repo):
    fixture = next(row for row in fixtures if row['repo'] == repo and row['path'] == name)
    data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == fixture['sha256'], name
    return data


STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

#define ATRACE_COUNTER(...) ((void)0)
#define ERR_LOG(...) ((void)0)
#define pr_err(...) ((void)0)
#define is_cache_sc(...) 0
#define CODEC_MM_S_ERR(x) (-1000 - (x))
#define PAGE_INDEX(page) ((page) >> 12)

struct codec_mm_scatter_mgt { int cached_pages, keep_size_PAGE; };
struct codec_mm_scatter {
    int page_cnt, page_tail, page_max_cnt, page_used, owned;
    unsigned int pages_list[8];
};
struct decoder_mmu_box {
    int mutex, tvp_mode, box_ref_cnt, max_sc_num;
    struct codec_mm_scatter *sc_list[1];
};

static struct codec_mm_scatter_mgt manager;
static struct codec_mm_scatter fresh;
static int grant, box_locked, scatter_locked, drops, allocations;

static void mutex_lock(int *lock) { assert(!*lock && !box_locked); *lock = box_locked = 1; }
static void mutex_unlock(int *lock) { assert(*lock && box_locked); *lock = box_locked = 0; }
static void codec_mm_scatter_lock(struct codec_mm_scatter *sc)
{
    assert(sc->owned && !scatter_locked);
    scatter_locked = 1;
}
static void codec_mm_scatter_unlock(struct codec_mm_scatter *sc)
{
    assert(sc->owned && scatter_locked);
    scatter_locked = 0;
}
static void codec_mm_list_lock(struct codec_mm_scatter_mgt *mgr) { assert(mgr == &manager); }
static void codec_mm_list_unlock(struct codec_mm_scatter_mgt *mgr) { assert(mgr == &manager); }
static void codec_mm_schedule_delay_work(struct codec_mm_scatter_mgt *mgr, int delay, int update)
{
    assert(mgr == &manager && !delay && update);
}

static int codec_mm_page_alloc_all_locked(struct codec_mm_scatter_mgt *mgr,
                                        unsigned int *entries, int requested, int cached)
{
    int i, gained = grant < requested ? grant : requested;

    assert(mgr == &manager && !cached && scatter_locked && box_locked);
    for (i = 0; i < gained; ++i)
        entries[i] = (10u + i) << 12;
    return gained;
}
'''

ALLOCATORS = r'''
static int codec_mm_scatter_alloc_want_pages(struct codec_mm_scatter *sc, int count)
{
    return codec_mm_scatter_alloc_want_pages_in(&manager, sc, count);
}

static struct codec_mm_scatter *codec_mm_scatter_alloc(int capacity, int count, int tvp)
{
    assert(capacity == count + 64 && tvp == 1 && !fresh.owned);
    ++allocations;
    memset(&fresh, 0, sizeof(fresh));
    fresh.page_max_cnt = capacity;
    fresh.page_tail = -1;
    fresh.owned = 1;
    if (codec_mm_scatter_alloc_want_pages(&fresh, count) < 0) {
        fresh.owned = 0;
        return NULL;
    }
    return &fresh;
}

static void codec_mm_scatter_dec_owner_user(struct codec_mm_scatter *sc, int delay)
{
    assert(sc->owned && !delay && box_locked);
    sc->owned = 0;
    ++drops;
}
'''

CHECKS = r'''
static void check_map(int existing, int maximum, int allowed)
{
    struct codec_mm_scatter old = {
        .page_cnt = 2, .page_tail = 1, .page_max_cnt = maximum,
        .page_used = 2, .owned = 1, .pages_list = {1 << 12, 2 << 12},
    };
    struct decoder_mmu_box box = {
        .tvp_mode = 1, .box_ref_cnt = existing, .max_sc_num = 1,
        .sc_list = {existing ? &old : NULL},
    };
    unsigned int map[4] = {99, 99, 99, 99};
    int reuse = existing && maximum >= 4;
    int i, ret;

    drops = allocations = 0;
    memset(&fresh, 0, sizeof(fresh));
    grant = allowed;
    ret = decoder_mmu_box_alloc_idx(&box, 0, 4, map);
    assert(!box_locked && !scatter_locked && !box.mutex);
    assert(allocations == !reuse);
#ifdef BASELINE
    assert(!ret && box.box_ref_cnt == 1);
    assert(map[3] == 0 && box.sc_list[0]->page_cnt < 4);
    assert(drops == (existing && !reuse));
    (void)i;
#else
    assert(ret == (allowed < 0 && reuse ? allowed : -ENOMEM));
    for (i = 0; i < 4; ++i)
        assert(map[i] == 99);
    if (reuse) {
        assert(old.owned && box.sc_list[0] == &old && box.box_ref_cnt == 1);
        assert(old.page_cnt == (2 + (allowed > 0 ? allowed : 0)));
        assert(old.pages_list[0] == 1 << 12 && old.pages_list[1] == 2 << 12);
        assert(!drops);
    } else {
        assert(!fresh.owned && !box.sc_list[0] && !box.box_ref_cnt);
        assert(drops == existing + (allowed >= 0));
    }

    grant = 4;
    assert(!decoder_mmu_box_alloc_idx(&box, 0, 4, map));
    assert(box.box_ref_cnt == 1 && box.sc_list[0]->page_cnt == 4);
    assert(box.sc_list[0]->owned && !box_locked && !scatter_locked);
    assert(map[0] == (reuse ? 1u : 10u) && map[1] == (reuse ? 2u : 11u));
    assert(map[2] && map[3]);
#endif
}

int main(void)
{
    check_map(1, 8, 0);
    check_map(1, 8, 1);
    check_map(0, 8, 0);
    check_map(0, 8, 1);
    check_map(1, 2, 1);
#ifdef BASELINE
    puts("REPRODUCED: empty and partial growth publish incomplete MMU maps");
#else
    check_map(1, 8, -EIO);
    check_map(0, 8, -EIO);
    puts("PASS: short and failed growth leave the output map untouched and can be retried");
#endif
    return 0;
}
'''

scatter = pinned(SCATTER, 'CoreELEC/linux-amlogic').decode()
first = scatter.rindex('static int codec_mm_scatter_alloc_want_pages_in(')
growth = scatter[first:scatter.index('\nint codec_mm_scatter_alloc_want_pages(', first)]

with tempfile.TemporaryDirectory(prefix='e900-decoder-mmu-map-') as folder:
    root = Path(folder)
    driver = root / BOX
    driver.parent.mkdir(parents=True)
    driver.write_bytes(pinned(BOX, 'CoreELEC/media_modules-aml'))
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0060-')
        if candidate:
            old = driver.read_text()
        if f'+++ b/{BOX}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={BOX}', str(patch)], cwd=root, check=True)
        if candidate:
            new = driver.read_text()
            break
    for baseline, source in [(True, old), (False, new)]:
        begin = source.index('int decoder_mmu_box_alloc_idx(')
        alloc = source[begin:source.index('EXPORT_SYMBOL(decoder_mmu_box_alloc_idx);', begin)]
        test = root / 'test.c'
        test.write_text(STUBS + growth + ALLOCATORS + alloc + CHECKS)
        binary = root / 'test'
        flags = ['-DBASELINE', '-Wno-unused-but-set-variable'] if baseline else []
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
