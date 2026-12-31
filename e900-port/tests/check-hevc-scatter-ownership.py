#!/usr/bin/env python3
"""Exercise HEVC frame acquisition and release after MMU slot allocation fails."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/frame_provider/decoder/h265/vh265.c'
fixture = next(row for row in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if row['repo'] == 'CoreELEC/media_modules-aml' and row['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

STUBS = r'''
#include <assert.h>
#include <errno.h>
#include <stdio.h>

#define ATRACE_COUNTER(...) ((void)0)
#define hevc_print(...) ((void)0)
#define AM_MESON_CPU_MAJOR_ID_SM1 0x2b
#define MAX_FRAME_4K_NUM 4
#define MAX_FRAME_8K_NUM 8

struct PIC_s { int index, width, height, scatter_alloc, referenced; };
union param_u { struct { int bit_depth; } p; };
struct mmu_box { int allocated; };
struct hevc_state_s {
    int mmu_enable, double_write_mode;
    struct mmu_box *mmu_box;
    unsigned int *frame_mmu_map_addr;
};

static int map_error, retain_on_failure, attempts, full_frees, mv_owned, mv_releases;

static int get_cpu_major_id(void) { return 0x2a; }
static int get_double_write_mode(struct hevc_state_s *hevc) { return hevc->double_write_mode; }
static int compute_losless_comp_body_size(struct hevc_state_s *hevc,
                                         int width, int height, int depth)
{
    assert(hevc && width == 1920 && height == 1088 && !depth);
    return 16384;
}
static int decoder_mmu_box_alloc_idx(struct mmu_box *box,
                                     int index, int count, unsigned int *table)
{
    assert(index == 1 && count == 4);
    ++attempts;
    if (map_error) {
        if (!retain_on_failure)
            box->allocated = 0;
        return -ENOMEM;
    }
    box->allocated = 1;
    table[0] = 1;
    return 0;
}
#ifndef BASELINE
static void *decoder_mmu_box_get_mem_handle(struct mmu_box *box, int index)
{
    assert(index == 1);
    return box->allocated ? box : NULL;
}
#endif
static void decoder_mmu_box_free_idx(struct mmu_box *box, int index)
{
    assert(index == 1);
    ++full_frees;
    box->allocated = 0;
}
static int get_mv_buf(struct hevc_state_s *hevc, struct PIC_s *pic)
{
    assert(hevc && pic && !mv_owned);
    mv_owned = 1;
    return 0;
}
static void put_mv_buf(struct hevc_state_s *hevc, struct PIC_s *pic)
{
    assert(hevc && pic && mv_owned);
    mv_owned = 0;
    ++mv_releases;
}
'''

CHECKS = r'''
typedef struct PIC_s *(*get_pic)(struct hevc_state_s *, union param_u *, struct PIC_s *);

static void check_failure(get_pic acquire, int old_mmu, int keep, int retry)
{
    unsigned int table[4] = {42};
    struct mmu_box box = {old_mmu};
    struct hevc_state_s hevc = {1, 0, &box, table};
    struct PIC_s pic = {1, 1920, 1088, old_mmu ? 2 : 0, 0};
    union param_u rpm = {{10}};

    attempts = full_frees = mv_owned = mv_releases = 0;
    map_error = 1;
    retain_on_failure = keep;
    assert(!acquire(&hevc, &rpm, &pic));
    assert(!pic.referenced && table[0] == 42 && attempts == 1);
    assert(!mv_owned && mv_releases == 1 && box.allocated == keep);
#ifdef BASELINE
    assert(pic.scatter_alloc == 1);
#else
    assert(pic.scatter_alloc == (keep ? 2 : 0));
#endif

    if (retry) {
        map_error = 0;
        assert(acquire(&hevc, &rpm, &pic) == &pic);
        assert(pic.referenced && pic.scatter_alloc == 1 && box.allocated && mv_owned);
        assert(table[0] == 1 && attempts == 2);
        put_mv_buf(&hevc, &pic);
    }

    release_pic_mmu_buf(&hevc, &pic);
    release_pic_mmu_buf(&hevc, &pic);
#ifdef BASELINE
    assert(full_frees == 1);
#else
    assert(full_frees == (keep || retry));
#endif
    assert(!pic.scatter_alloc && !box.allocated);
}

static void check_bypass(get_pic acquire, int mmu, int mode)
{
    unsigned int table[4] = {42};
    struct mmu_box box = {0};
    struct hevc_state_s hevc = {mmu, mode, &box, table};
    struct PIC_s pic = {1, 1920, 1088, 0, 0};
    union param_u rpm = {{10}};

    attempts = full_frees = mv_owned = 0;
    assert(acquire(&hevc, &rpm, &pic) == &pic);
    assert(pic.referenced && !pic.scatter_alloc && !attempts && table[0] == 42);
    put_mv_buf(&hevc, &pic);
    release_pic_mmu_buf(&hevc, &pic);
    assert(!full_frees);
}

int main(void)
{
    get_pic paths[] = {normal, v4l};
    unsigned int i;

    for (i = 0; i < sizeof(paths) / sizeof(paths[0]); ++i) {
        check_failure(paths[i], 0, 0, 0);
        check_failure(paths[i], 1, 0, 0);
        check_failure(paths[i], 1, 1, 0);
        check_failure(paths[i], 1, 1, 1);
        check_bypass(paths[i], 0, 0);
        check_bypass(paths[i], 1, 0x10);
    }
#ifdef BASELINE
    puts("REPRODUCED: HEVC flags missing or retained pages as ready for tail trim");
#else
    puts("PASS: HEVC keeps only real scatter ownership after failure and can retry");
#endif
    return 0;
}
'''


def acquire_branch(source, name, entry):
    start = source.index('if (get_mv_buf(hevc, new_pic) < 0)', source.index(entry))
    end = source.index('new_pic->referenced = 1;', start)
    return (f'static struct PIC_s *{name}(struct hevc_state_s *hevc, union param_u *rpm_param,\n'
            '\t\tstruct PIC_s *new_pic)\n{\n\tint ret;\n\t' + source[start:end] +
            'new_pic->referenced = 1;\n\treturn new_pic;\n}\n')


with tempfile.TemporaryDirectory(prefix='e900-hevc-scatter-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0062-')
        if candidate:
            old = driver.read_text()
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if candidate:
            new = driver.read_text()
            break

    for baseline, source in [(True, old), (False, new)]:
        start = source.rindex('static int H265_alloc_mmu(')
        release = source.index('static void release_pic_mmu_buf(', start)
        mmu = source[start:source.index('\n/*', release)]
        normal = acquire_branch(source, 'normal', 'static struct PIC_s *get_new_pic(')
        v4l = acquire_branch(source, 'v4l', 'static struct PIC_s *v4l_get_new_pic(')
        test = root / 'test.c'
        test.write_text(STUBS + mmu + normal + v4l + CHECKS)
        flags = ['-DBASELINE'] if baseline else []
        binary = root / 'test'
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', *flags,
                        str(test), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
