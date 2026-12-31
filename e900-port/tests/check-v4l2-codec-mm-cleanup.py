#!/usr/bin/env python3
"""Exercise V4L2 codec-mm registrations returned during streamoff."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
SOURCE = 'drivers/amvdec_ports/aml_vcodec_dec.c'
fixture = next(item for item in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if item['repo'] == 'CoreELEC/media_modules-aml' and item['path'] == SOURCE)
data = (AUDIT / 'sources' / SOURCE.replace('/', '__')).read_bytes()
assert hashlib.sha256(data).hexdigest() == fixture['sha256']

with tempfile.TemporaryDirectory(prefix='e900-codec-mm-') as folder:
    root = Path(folder)
    driver = root / SOURCE
    driver.parent.mkdir(parents=True)
    driver.write_bytes(data)
    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        if f'+++ b/{SOURCE}\n' in patch.read_text():
            subprocess.run(['git', 'apply', f'--include={SOURCE}', str(patch)], cwd=root, check=True)
        if patch.name.startswith('0045-'):
            break
    source = driver.read_text()
    start = source.index('static void codec_mm_bufs_cnt_clean(')
    clean = source[start:source.index('static int vb2ops_vdec_start_streaming(', start)]
    test = root / 'test.c'
    test.write_text(r'''
#include <assert.h>
#include <stddef.h>
#include <stdio.h>

enum { OUTPUT = 1, CAPTURE, VB2_MEMORY_MMAP, DMABUF };
struct codec_mm_s { unsigned long phy_addr; unsigned int buffer_size; int released; };
struct vb2_buffer { int type; };
struct vb2_v4l2_buffer { struct vb2_buffer vb2_buf; };
struct aml_video_dec_buf {
    struct vb2_v4l2_buffer vb;
    struct codec_mm_s *mem[2];
    char *mem_onwer;
};
struct aml_vcodec_ctx { int unused; };
struct vb2_queue {
    int memory, num_buffers;
    unsigned int type;
    struct vb2_buffer *bufs[4];
};

static int release_count, debug_count;
static struct aml_vcodec_ctx context;
static struct codec_mm_s error_registration;
#define IS_ERR_OR_NULL(mem) (!(mem) || (mem) == &error_registration)
#define V4L2_TYPE_IS_OUTPUT(type) ((type) == OUTPUT)
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define container_of(p, type, field) ((type *)((char *)(p) - offsetof(type, field)))
#define v4l_dbg(ctx, type, fmt, ...) do { assert(ctx == &context); ++debug_count; } while (0)
struct aml_vcodec_ctx *vb2_get_drv_priv(struct vb2_queue *q) { assert(q); return &context; }
struct vb2_v4l2_buffer *to_vb2_v4l2_buffer(struct vb2_buffer *b)
{
    assert(b);
    return container_of(b, struct vb2_v4l2_buffer, vb2_buf);
}
void v4l_freebufs_back_to_codec_mm(char *owner, struct codec_mm_s *mem)
{
    assert(owner && !IS_ERR_OR_NULL(mem) && !mem->released);
    assert(debug_count == release_count + 1);
    mem->released = 1;
    ++release_count;
}
''' + clean + r'''
int main(void)
{
    struct codec_mm_s input = { .buffer_size = 10 };
    struct codec_mm_s capture = { .buffer_size = 20 };
    struct codec_mm_s chroma = { .buffer_size = 30 };
    struct codec_mm_s imported = { .buffer_size = 40 };
    struct aml_video_dec_buf a = { .mem_onwer = "input", .vb = {{OUTPUT}} };
    struct aml_video_dec_buf b = { .mem_onwer = "input", .vb = {{OUTPUT}}, .mem = {&input, NULL} };
    struct aml_video_dec_buf c = { .mem_onwer = "capture", .vb = {{CAPTURE}}, .mem = {&capture, NULL} };
    struct aml_video_dec_buf d = { .mem_onwer = "capture", .vb = {{CAPTURE}}, .mem = {&error_registration, &chroma} };
    struct vb2_queue q = {
        .memory = VB2_MEMORY_MMAP, .type = OUTPUT, .num_buffers = 2,
        .bufs = {&a.vb.vb2_buf, &b.vb.vb2_buf},
    };
    codec_mm_bufs_cnt_clean(&q);
    assert(input.released && !b.mem[0] && release_count == 1 && "registration after a hole was not released");
    codec_mm_bufs_cnt_clean(&q);
    assert(release_count == 1);

    q.type = CAPTURE;
    q.num_buffers = 3;
    q.bufs[0] = &c.vb.vb2_buf;
    q.bufs[1] = NULL;
    q.bufs[2] = &d.vb.vb2_buf;
    codec_mm_bufs_cnt_clean(&q);
    assert(capture.released && chroma.released && !c.mem[0] && !d.mem[1]);
    assert(d.mem[0] == &error_registration && release_count == 3);
    codec_mm_bufs_cnt_clean(&q);
    assert(release_count == 3);

    q.memory = DMABUF;
    c.mem[0] = &imported;
    codec_mm_bufs_cnt_clean(&q);
    assert(!imported.released && release_count == 3);
    puts("PASS: V4L2 returns all owned codec-mm registrations once, including sparse buffers and planes");
}
''')
    binary = root / 'test'
    subprocess.run(['cc', '-std=gnu99', '-Wall', '-Wextra', '-Werror', str(test),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
