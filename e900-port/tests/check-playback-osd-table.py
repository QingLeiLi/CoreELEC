#!/usr/bin/env python3
"""Compile the fixed-source OSD table hook with mocked recorder and lock."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
OSD = 'drivers/amlogic/media/osd/osd_rdma.c'
DEBUG = 'include/linux/amlogic/media/registers/e900_debug.h'

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    source = root / OSD
    source.parent.mkdir(parents=True)
    data = (AUDIT / 'sources' / OSD.replace('/', '__')).read_bytes()
    manifest = json.loads((PORT / 'tests/source-fixtures.json').read_text())
    fixture, = (row for row in manifest if row['path'] == OSD)
    assert hashlib.sha256(data).hexdigest() == fixture['sha256']
    source.write_bytes(data)
    for patch in sorted((PORT / 'patches/linux').glob('*.patch')):
        subprocess.run(['git', 'apply', '--include='+OSD, '--include='+DEBUG, str(patch)],
                       cwd=root, check=True)
    text = source.read_text()
    start = text.index('static bool gxlx2_playback_osd_table;')
    end = text.index('static void e900_osd_trace_irq', start)
    hook = text[start:end]
    assert 'osd_reg_read' not in hook and 'osd_reg_write' not in hook
    assert '#define E900_PB_OSD_TABLE 6' in (root / DEBUG).read_text()
    assert text.count('e900_osd_trace_irq(rdma_status);') == 2
    assert text.index('e900_osd_trace_table(status);', end) < text.index('static inline void reset_rdma_table', end)
    c = r'''
#include <stdbool.h>
#include <assert.h>
typedef unsigned u32;
#define E900_PB_OSD_TABLE 6
#define E900_PB_WORD 4
#define OSD_RDMA_CHANNEL_INDEX 3
#define READ_ONCE(x) (x)
#define module_param_named(...)
#define MODULE_PARM_DESC(...)
#define spin_lock_irqsave(lock, flags) ((void)(flags), assert(!locked), locked=true)
#define spin_unlock_irqrestore(lock, flags) ((void)(flags), assert(locked), locked=false)
static bool active, locked;
static struct item { u32 addr, val; } table[40], *rdma_table;
static unsigned item_count, expected, words, begins;
static bool e900_playback_active(void) {return active;}
static u32 e900_playback_begin(u32 src, u32 handle, u32 status, u32 count) {
 assert(locked && src==6 && handle==3 && status==10 && count==expected);
 begins++;return 12;
}
static void e900_playback_note(u32 src, u32 kind, u32 session, u32 batch, u32 handle,
 u32 reg,u32 value,u32 index) {
 assert(locked && src==6 && kind==4 && !session && batch==12 && handle==3 &&
        reg==table[index].addr && value==table[index].val && index==words);
 words++;
}
'''+hook+r'''
int main(void) {
 for (unsigned i=0;i<40;i++) {table[i].addr=0x1a3a+i;table[i].val=3*i;}
 rdma_table=table;item_count=14;expected=14;
 active=true;e900_osd_trace_table(10);assert(!begins && !words);
 gxlx2_playback_osd_table=true;active=false;
 e900_osd_trace_table(10);assert(!begins && !words);
 active=true;e900_osd_trace_table(10);assert(begins==1 && words==14 && !locked);
 words=0;item_count=40;expected=40;
 e900_osd_trace_table(10);assert(begins==2 && words==32 && !locked);
 rdma_table=0;e900_osd_trace_table(10);assert(begins==2 && words==32);
}
'''
    (root/'test.c').write_text(c)
    subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','test.c','-o','test'],cwd=root,check=True)
    subprocess.run([str(root/'test')],check=True)
print('PASS: fixed OSD completion hook is opt-in and records bounded software table snapshots')
