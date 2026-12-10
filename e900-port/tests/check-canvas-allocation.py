#!/usr/bin/env python3
"""Exercise the real packed Canvas allocation and release using a fake bitmap."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/amlogic/media/common/canvas/canvas_mgr.c'

with tempfile.TemporaryDirectory(prefix='e900-canvas-') as temp:
    root = Path(temp)
    source = root / SOURCE
    source.parent.mkdir(parents=True)
    shutil.copyfile(AUDIT / 'sources' / SOURCE.replace('/', '__'), source)
    for number in ('0071', '0075'):
        patch = next((PORT / 'patches/linux').glob(number + '-*.patch'))
        subprocess.run(['git', 'apply', str(patch)], cwd=root, check=True)

    code = source.read_text()
    start = code.index('static int\ncanvas_pool_map_alloc_canvas_continue_set')
    end = code.index('int canvas_pool_canvas_num(void)', start)
    free_start = code.index('u32 canvas_pool_free_canvas_table(')
    free_end = code.index('u32 canvas_pool_canvas_alloced(', free_start)
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

typedef uint32_t u32;
enum canvas_map_type_e {
    CANVAS_MAP_TYPE_1 = 1, CANVAS_MAP_TYPE_NV21, CANVAS_MAP_TYPE_YUV, CANVAS_MAP_TYPE_4
};
struct slot_info { const char *owner, *oldowner; unsigned long alloc_time; };
struct canvas_pool {
    unsigned long canvas_map[1];
    struct slot_info info[64];
    unsigned int canvas_max, next_alloced_index, free_num;
};
static struct canvas_pool pool;
static bool locked;
static unsigned long jiffies;
#define VALID_CANVAS(n) ((n) >= 0 && (unsigned int)(n) < get_canvas_pool()->canvas_max)
#define pr_warn(...) ((void)0)
#define max_t(type, a, b) ((type)(a) > (type)(b) ? (type)(a) : (type)(b))

static struct canvas_pool *get_canvas_pool(void) { return &pool; }
static void cavas_pool_lock(struct canvas_pool *p) { assert(p == &pool && !locked); locked = true; }
static void cavas_pool_unlock(struct canvas_pool *p) { assert(p == &pool && locked); locked = false; }
static void set_bit(unsigned int slot, unsigned long *map)
{
    assert(locked);
    *map |= 1UL << slot;
}
static bool test_and_clear_bit(int slot, unsigned long *map)
{
    unsigned long mask = 1UL << slot;
    bool prior = (*map & mask) != 0;
    assert(locked);
    *map &= ~mask;
    return prior;
}
static unsigned long bitmap_find_next_zero_area(unsigned long *map, unsigned long limit,
                                                unsigned long start, unsigned int count,
                                                unsigned long align)
{
    unsigned long index;
    unsigned int i;
    assert(locked && !align);
    for (index = start; index + count <= limit; index++) {
        for (i = 0; i < count && !(*map & (1UL << (index + i))); i++)
            ;
        if (i == count)
            return index;
    }
    return limit;
}
''' + code[start:end] + code[free_start:free_end] + r'''
int main(void)
{
    u32 value;
    unsigned int n;
    unsigned long free_slots = (1UL << 32) | (1UL << 35) | (1UL << 38) | (1UL << 39);

    pool.canvas_max = 64;
    pool.next_alloced_index = 32;
    pool.canvas_map[0] = ~free_slots;
    pool.free_num = 4;
    assert(canvas_pool_map_alloc_canvas_continue_set(&pool, "nv21", &value, CANVAS_MAP_TYPE_NV21) == 0);
    assert(value == 0x272726 && pool.free_num == 2);
    canvas_pool_free_canvas_table(&value, 1);
    assert(value == 0 && pool.canvas_map[0] == ~free_slots && pool.free_num == 4);
    assert(canvas_pool_map_alloc_canvas_continue_set(&pool, "wrap", &value, CANVAS_MAP_TYPE_NV21) == 0);
    assert(value == 0x272726 && pool.free_num == 2);
    assert(canvas_pool_map_alloc_canvas_continue_set(&pool, "fail", &value, CANVAS_MAP_TYPE_YUV) == -1);
    assert(pool.free_num == 2 && value == 0x272726);

    for (n = 1; n <= 4; n++) {
        pool.canvas_map[0] = 1;
        pool.free_num = 63;
        pool.next_alloced_index = 60;
        assert(canvas_pool_map_alloc_canvas_continue_set(&pool, "planes", &value, n) == 0);
        assert((value & 255) == 60 && pool.free_num == 63-n);
        canvas_pool_free_canvas_table(&value, 1);
        canvas_pool_map_free_canvas(60);
        assert(pool.canvas_map[0] == 1 && pool.free_num == 63 && value == 0);
    }
    assert(canvas_pool_map_alloc_canvas_continue_set(&pool, "invalid", &value, 0) == -EINVAL);
    return 0;
}
''')
    for standard in ('gnu89', 'gnu99'):
        subprocess.run([shutil.which('clang') or 'cc', '-std='+standard, '-Wall', '-Wextra',
                        '-Werror', str(test), '-o', str(root / 'test')], check=True)
        subprocess.run([str(root / 'test')], check=True)
print('PASS: fragmented Canvas scan, wrap, packed allocations and release, slot zero and duplicate free')
