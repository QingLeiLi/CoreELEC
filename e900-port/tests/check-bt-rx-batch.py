#!/usr/bin/env python3
"""Compile actual patched RX/TTY functions; exercise ownership and failure counters."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))


def function(source, name):
    match = re.search(r'^(?:static (?:inline )?)?int ' + name +
                      r'\([^;]*?\)\s*\{', source, re.M)
    assert match, name
    end = source.index('{', match.start()) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[match.start():end] + '\n'


with tempfile.TemporaryDirectory(prefix='e900-bt-rx-') as temporary:
    root = Path(temporary)
    rows = json.loads((PORT / 'tests/source-fixtures.json').read_text())
    for name in ['BT/tty-sdio/sdio.c', 'BT/tty-sdio/tty.c',
                 'BT/tty-sdio/include/sdio.h']:
        row = next(r for r in rows if r['repo'] == 'CoreELEC/uwe5631-aml'
                   and r['path'] == name)
        data = (AUDIT / 'sources' / name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    subprocess.run(['git', 'apply', str(PORT / 'patches/wireless/0006-bt-rx-batch-delivery.patch')],
                   cwd=root, check=True)
    sdio = (root / 'BT/tty-sdio/sdio.c').read_text()
    tty = (root / 'BT/tty-sdio/tty.c').read_text()
    # Compile the actual module parameter definitions, getter and callback.
    start = sdio.index('static atomic_t e900_bt_rx_batches')
    end = sdio.index('\nint marlin_sdio_write(', start)
    program = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
typedef struct { int value; } atomic_t;
#define ATOMIC_INIT(v) {v}
#define atomic_inc(p) ((p)->value++)
#define atomic_read(p) ((p)->value)
#define PAGE_SIZE 4096
#define scnprintf snprintf
struct kernel_param { int unused; };
struct kernel_param_ops { int (*get)(char *,const struct kernel_param *); };
#define module_param_cb(name,ops,arg,mode) \
    static const struct kernel_param_ops *registered_ops=ops; \
    static const int registered_mode=mode
struct mbuf_t { unsigned char *buf; struct mbuf_t *next; unsigned short len; };
struct callbacks { int (*recv)(const unsigned char *, int); };
static struct callbacks cb, *bt_data_if_cb=&cb;
static int received[4],calls,inject_short,recycles,recycle_result;
static struct mbuf_t *expected_head,*expected_tail;
static int expected_num;
static int receive(const unsigned char *p,int n) {
    assert(n==1); received[calls++]=*p; return inject_short?0:n;
}
static int sprdwcn_bus_push_list(int ch,struct mbuf_t *h,struct mbuf_t *t,int n) {
    assert(ch==17 && h==expected_head && t==expected_tail && n==expected_num);
    recycles++; return recycle_result;
}
#define BT_SDIO_HEAD_LEN 4
''' + sdio[start:end] + r'''
static struct { void *port; } device, *mtty_dev=&device;
static int tty_capacity,tty_pushes;
static int tty_insert_flip_string(void *p,const unsigned char *buf,int count) {
    (void)p;(void)buf; return count<tty_capacity?count:tty_capacity;
}
static void tty_flip_buffer_push(void *p) { (void)p;tty_pushes++; }
#define pr_err(...) ((void)0)
struct transport { int (*write)(const unsigned char *,int); };
static int send_result;
static int send_data(const unsigned char *p,int n) { (void)p;(void)n;return send_result; }
static struct transport transport={send_data}, *bt_data_interface=&transport;
''' + function(tty, 'mtty_transfer_upper') + function(tty, 'sdio_data_transmit') + r'''
int main(void) {
    unsigned char data[3][5]={{128,0,0,0,0xa1},{128,0,0,0,0xa2},{128,0,0,0,0xa3}};
    struct mbuf_t node[3]; int i,n,old_errors; char buf[4096];
    assert(registered_mode==0444);
    cb.recv=receive;
    for(n=1;n<=3;n++) {
        for(i=0;i<n;i++) {
            node[i].buf=data[i];node[i].len=1;
            node[i].next=i+1<n?&node[i+1]:NULL;
        }
        expected_head=node;expected_tail=&node[n-1];expected_num=n;
        calls=recycles=0;
        assert(marlin_sdio_rx_cb(17,node,&node[n-1],n)==0);
        assert(calls==n && recycles==1);
        for(i=0;i<n;i++)assert(received[i]==0xa1+i);
    }
    assert(atomic_read(&e900_bt_rx_batches)==3);
    assert(atomic_read(&e900_bt_rx_multi)==2);
    assert(atomic_read(&e900_bt_rx_nodes)==6);
    assert(atomic_read(&e900_bt_rx_submitted)==6);
    /* Receiver unavailable: still recycle the valid owned list once. */
    bt_data_if_cb=NULL;recycles=0;calls=0;
    assert(marlin_sdio_rx_cb(17,node,&node[2],3)==0);
    assert(calls==0 && recycles==1 && atomic_read(&e900_bt_rx_errors)==3);
    bt_data_if_cb=&cb;
    /* A bad node must not suppress subsequent valid nodes. */
    node[0].buf=NULL;node[1].len=0;calls=0;recycles=0;
    assert(marlin_sdio_rx_cb(17,node,&node[2],3)==0);
    assert(calls==1 && received[0]==0xa3 && recycles==1);
    node[0].buf=data[0];node[1].len=1;
    /* Short callback return and bus recycle failure have independent counts. */
    inject_short=1;recycle_result=-EBUSY;old_errors=atomic_read(&e900_bt_rx_errors);
    assert(marlin_sdio_rx_cb(17,node,&node[2],3)==-EBUSY);
    assert(atomic_read(&e900_bt_rx_errors)==old_errors+3);
    assert(atomic_read(&e900_bt_rx_recycle_errors)==1);
    recycles=0;
    assert(marlin_sdio_rx_cb(17,NULL,NULL,0)==-EINVAL && recycles==0);
    tty_capacity=1;assert(mtty_transfer_upper(data[0],1)==1);
    tty_capacity=0;assert(mtty_transfer_upper(data[0],1)==0);
    assert(atomic_read(&e900_bt_rx_tty_short)==1 && tty_pushes==2);
    send_result=1;assert(sdio_data_transmit(data[0],1)==1);
    send_result=0;assert(sdio_data_transmit(data[0],1)==0);
    send_result=-EBUSY;assert(sdio_data_transmit(data[0],1)==-EBUSY);
    assert(atomic_read(&e900_bt_tx_errors)==2);
    assert(registered_ops->get(buf,NULL)>0);
    assert(strstr(buf,"tty_short=1") && strstr(buf,"tx_errors=2"));
    return 0;
}
'''
    c = root / 'test.c'
    c.write_text(program)
    for standard in ['gnu89', 'gnu99']:
        executable = root / standard
        subprocess.run([shutil.which('clang') or 'cc', '-std=' + standard,
                        '-Wall', '-Wextra', '-Werror', str(c), '-o', str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
print('PASS: actual BT RX preserves node order, submits every node, recycles once; failure counters/TTY/TX boundaries exercised')
print('PENDING: full ARM module build and paired-remote runtime correlation; no BLE root-cause claim')
