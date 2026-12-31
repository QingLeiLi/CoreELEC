#!/usr/bin/env python3
"""Check coherent capture records for all four readers on the pinned driver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
HEADER = 'drivers/amvdec_ports/aml_vcodec_drv.h'
DEC = 'drivers/frame_provider/decoder/'
CODECS = [DEC + name for name in ('h264_multi/vmh264.c', 'h265/vh265.c',
                                  'vp9/vvp9.c', 'vav1/vav1.c')]
fixtures = json.loads((PORT / 'tests/source-fixtures.json').read_text())

STUBS = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef unsigned int u32;
#define V4L_CAP_BUFF_MAX 32
#define min_t(type, a, b) ((type)(a) < (type)(b) ? (type)(a) : (type)(b))
struct v4l_buff_pool { u32 in, seq[V4L_CAP_BUFF_MAX]; };
struct aml_vcodec_ctx { int slock, capture_stopped; struct v4l_buff_pool cap_pool; };
'''

BASELINE = r'''
static u32 read_record(struct v4l_buff_pool *pool)
{
    u32 record = pool->seq[0];

    /* Model replacement of this queue position before the second read. */
    pool->seq[0] = 0x20007;
    return record;
}
'''

LOCKS = r'''
static int replace_on_unlock;
static struct aml_vcodec_ctx shared_ctx;
#define spin_lock_irqsave(lock, flags) do { assert(!*(lock)); *(lock) = (flags) = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { \
    assert(*(lock) && (flags)); \
    *(lock) = 0; \
    if (replace_on_unlock) \
        shared_ctx.cap_pool.seq[0] = 0x20007; \
} while (0)
'''

NORMAL = r'''
int main(void)
{
    u32 copy[V4L_CAP_BUFF_MAX] = {0};
    shared_ctx.cap_pool.in = 1;
    shared_ctx.cap_pool.seq[0] = 0x10003;
    replace_on_unlock = 1;
    assert(aml_vdec_capture_snapshot(&shared_ctx, copy) == 1);
    assert(copy[0] == 0x10003 && shared_ctx.cap_pool.seq[0] == 0x20007 && !shared_ctx.slock);
    replace_on_unlock = 0;
    shared_ctx.capture_stopped = 1;
    assert(!aml_vdec_capture_snapshot(&shared_ctx, copy) && copy[0] == 0x10003 && !shared_ctx.slock);
    shared_ctx.capture_stopped = 0;
    shared_ctx.cap_pool.in = V4L_CAP_BUFF_MAX + 1;
    shared_ctx.cap_pool.seq[V4L_CAP_BUFF_MAX - 1] = 0x10009;
    assert(aml_vdec_capture_snapshot(&shared_ctx, copy) == V4L_CAP_BUFF_MAX);
    assert(copy[0] == 0x20007 && copy[V4L_CAP_BUFF_MAX - 1] == 0x10009 && !shared_ctx.slock);
    shared_ctx.cap_pool.in = 0;
    assert(!aml_vdec_capture_snapshot(&shared_ctx, copy) && !shared_ctx.slock);
    puts("PASS: coherent capture copies survive the next update and exclude stopped queues");
    return 0;
}
'''

with tempfile.TemporaryDirectory(prefix='e900-v4l-capture-snapshot-') as folder:
    root = Path(folder)
    paths = [HEADER, *CODECS]
    for path in paths:
        row = next(row for row in fixtures if row['repo'] == 'CoreELEC/media_modules-aml'
                   and row['path'] == path)
        data = (AUDIT / 'sources' / path.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256'], path
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    for patch in sorted((PORT / 'patches/media').glob('*.patch')):
        candidate = patch.name.startswith('0066-')
        if candidate:
            old = (root / CODECS[1]).read_text()
        includes = [f'--include={path}' for path in paths if f'+++ b/{path}\n' in patch.read_text()]
        if includes:
            subprocess.run(['git', 'apply', *includes, str(patch)], cwd=root, check=True)
        if candidate:
            break

    for path in CODECS:
        source = (root / path).read_text()
        case = source.index('case V4L_CAP_BUFF_IN_DEC:')
        start = source.rindex('\nstatic ', 0, case)
        selection = source[start:source.index('\n}\n', case)]
        assert 'count = aml_vdec_capture_snapshot(v4l, seq);' in selection
        assert 'pool->seq' not in selection and 'pool->in' not in selection
        assert 'seq[i] >> 16' in selection and 'seq[i] & 0xffff' in selection

    start = old.index('\t\tu32 state = (pool->seq[i] >> 16);')
    lines = old[start:old.index('\n\n', start)].replace('pool->seq[i]', 'read_record(pool)')
    old_code = STUBS + BASELINE + '''
int main(void)
{
    struct v4l_buff_pool old = {1, {0x10003}};
    struct v4l_buff_pool *pool = &old;
''' + lines + '''
    assert(state == 1 && index == 7);
    puts("REPRODUCED: independent state and index loads can mix two records");
    return 0;
}
'''
    header = (root / HEADER).read_text()
    start = header.index('static inline int aml_vdec_capture_snapshot(')
    snapshot = header[start:header.index('\n}\n', start) + 3]
    for source in (old_code, STUBS + LOCKS + snapshot + NORMAL):
        test = root / 'test.c'
        test.write_text(source)
        binary = root / 'test'
        subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', str(test),
                        '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)
