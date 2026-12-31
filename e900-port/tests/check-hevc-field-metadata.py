#!/usr/bin/env python3
"""Verify that each HEVC field owns its copy of HDR10+ metadata."""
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

with tempfile.TemporaryDirectory(prefix='e900-hevc-field-metadata-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if patch.name.startswith('0073-'):
            old = driver.read_text()
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0073-'):
            break

    source = driver.read_text()
    old_copy = '\t\t\tmemcpy(vf2, vf, sizeof(struct vframe_s));'
    assert old.count(old_copy) == 2
    assert source.count('clone_field_vframe(vf2, vf);') == 2
    assert source.count('clone_field_vframe(vf3, vf);') == 1
    assert source.count('if (new_pic->aux_data_buf || new_pic->hdr10p_data_buf)') == 2
    assert 'release_pic_hdr10plus(pic);\n\t\t\t\t\tnew_buf = vzalloc(payload_size);' in source
    clone_start = source.index('static void clone_field_vframe(')
    clone = source[clone_start:source.index('#endif', clone_start)]
    release_start = source.index('static void release_pic_hdr10plus(')
    release = source[release_start:source.index('static inline void hevc_pre_pic(', release_start)]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct fence { unsigned int refs; };
struct vframe_s {
    struct fence *fence;
    char *hdr10p_data_buf;
    unsigned int hdr10p_data_size, duration;
};
struct PIC_s {
    char *hdr10p_data_buf, *aux_data_buf;
    unsigned int hdr10p_data_size, aux_data_size;
};
struct hevc_state_s { int index; };
static unsigned int releases, allocations, unmaps;
static unsigned int run_count[] = { 64 };
static bool fail_alloc;

static void *vzalloc(size_t size)
{
    ++allocations;
    return fail_alloc ? NULL : calloc(1, size);
}
static void vfree(void *ptr) { ++releases; free(ptr); }
static void vm_unmap_aliases(void) { ++unmaps; }
static void fence_get(struct fence *fence) { assert(fence->refs); ++fence->refs; }
static void old_clone(struct vframe_s *vf2, struct vframe_s *vf)
{
''' + old_copy + r'''
}
''' + clone + release + r'''
int main(void)
{
    const char payload[] = { 1, 3, 7 };
    struct fence fence = { 1 };
    struct vframe_s first = { &fence, vzalloc(sizeof(payload)), sizeof(payload), 16 };
    struct vframe_s second, third;
    struct PIC_s pic = { .hdr10p_data_buf = vzalloc(1), .hdr10p_data_size = 1 };
    struct hevc_state_s hevc = { 0 };
    unsigned int before;

    memcpy(first.hdr10p_data_buf, payload, sizeof(payload));
    old_clone(&second, &first);
    assert(second.hdr10p_data_buf == first.hdr10p_data_buf);
    puts("REPRODUCED: old split fields share a buffer that each return path owns");

    clone_field_vframe(&second, &first);
    clone_field_vframe(&third, &first);
    assert(first.hdr10p_data_buf != second.hdr10p_data_buf);
    assert(first.hdr10p_data_buf != third.hdr10p_data_buf && second.hdr10p_data_buf != third.hdr10p_data_buf);
    assert(second.fence == &fence && third.fence == &fence && fence.refs == 3);
    assert(second.duration == 16 && third.hdr10p_data_size == sizeof(payload));
    vfree(second.hdr10p_data_buf);
    vfree(first.hdr10p_data_buf);
    assert(!memcmp(third.hdr10p_data_buf, payload, sizeof(payload)));

    fail_alloc = true;
    clone_field_vframe(&first, &third);
    assert(!first.hdr10p_data_buf && !first.hdr10p_data_size && fence.refs == 4);
    assert(!memcmp(third.hdr10p_data_buf, payload, sizeof(payload)));
    before = allocations;
    clone_field_vframe(&second, &first);
    assert(allocations == before && !second.hdr10p_data_buf && !second.hdr10p_data_size);
    vfree(third.hdr10p_data_buf);

    release_aux_data(&hevc, &pic);
    assert(!pic.hdr10p_data_buf && !pic.hdr10p_data_size && releases == 4 && !unmaps);
    release_aux_data(&hevc, &pic);
    assert(releases == 4);
    fail_alloc = false;
    pic.hdr10p_data_buf = vzalloc(1);
    pic.aux_data_buf = vzalloc(1);
    pic.hdr10p_data_size = pic.aux_data_size = 1;
    release_aux_data(&hevc, &pic);
    assert(releases == 6 && unmaps == 1 && !pic.aux_data_size && !pic.hdr10p_data_size);
    puts("PASS: field metadata and fence ownership stay independent; discarded picture data is cleared");
    return 0;
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
