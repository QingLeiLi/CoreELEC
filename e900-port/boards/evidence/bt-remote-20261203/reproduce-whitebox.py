#!/usr/bin/env python3
"""Offline reproduction against supplied, unmodified UWE/BlueZ sources.

Usage: python3 reproduce-whitebox.py UWE_SOURCE_ROOT BLUEZ_5_75_ROOT
No Bluetooth access. These reproduce source behavior, not the box's root cause.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


def function(path, name):
    source = path.read_text()
    match = re.search(r"^[\w *]+\b" + name + r"\([^;]*?\)\s*\{", source, re.M)
    if not match:
        raise ValueError(f"Missing function {name} in {path}")
    start = match.start()
    pos = source.index("{", match.start())
    depth = 1
    end = pos + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


uwe, bluez = map(pathlib.Path, sys.argv[1:])
common = "#include <stdint.h>\n#include <stdlib.h>\n#include <string.h>\n#include <assert.h>\n"
rx = common + r"""
struct mbuf_t { unsigned char *buf; struct mbuf_t *next; };
struct sdio_puh_t { int type, subtype; };
struct sdiohal_list_t {
    int node_num, type, subtype; struct mbuf_t *mbuf_head, *mbuf_tail;
};
static struct sdiohal_list_t list;
static struct sdiohal_list_t *sdiohal_get_rx_channel_list(int ch) {
    (void)ch; return &list;
}
static int delivered, returned;
struct callbacks { int (*recv)(unsigned char *, int); };
static int recv_data(unsigned char *p, int len) {
    assert(len == 1); assert(*p == 0xa1); delivered++; return len;
}
static struct callbacks cb = {recv_data}, *bt_data_if_cb = &cb;
static int sprdwcn_bus_push_list(int ch, struct mbuf_t *h,
                                struct mbuf_t *t, int num) {
    (void)ch; (void)h; (void)t; returned += num; return 0;
}
#define BT_SDIO_HEAD_LEN 4
#define BT_VER(...) ((void)0)
#define BT_VERDUMP(...) ((void)0)
"""
rx += function(uwe / "BSP/sdio/sdiohal_rx.c", "sdiohal_data_list_assignment")
rx += function(uwe / "BT/tty-sdio/sdio.c", "marlin_sdio_rx_cb")
rx += r"""
int main(void) {
    unsigned char data[3][5] = {{0x80,0,0,0,0xa1},
                               {0x80,0,0,0,0xa2}, {0x80,0,0,0,0xa3}};
    struct mbuf_t nodes[3]; struct sdio_puh_t puh = {0,0};
    int n, i;
    for (n=1; n<=3; n++) {
        memset(&list, 0, sizeof(list)); delivered=returned=0;
        for (i=0; i<n; i++) {
            nodes[i].buf=data[i]; nodes[i].next=NULL;
            sdiohal_data_list_assignment(&nodes[i], &puh, 17);
        }
        assert(list.node_num==n);
        assert(marlin_sdio_rx_cb(17,list.mbuf_head,list.mbuf_tail,n)==0);
        assert(delivered==1 && returned==n);
    }
    return 0;
}
"""
att = common + r"""
typedef uint8_t guint8;
#define BT_ATT_OP_ERROR_RSP 1
#define BT_ATT_ERROR_UNLIKELY 14
#define malloc0(n) calloc(1,(n))
struct attrib_callbacks {
    void (*result_func)(guint8,uint8_t *,uint16_t,void *); void *user_data;
};
struct att_send_op {
    void (*callback)(uint8_t,const void *,uint16_t,void *); void *user_data;
};
static int status_seen=-1;
static void result(guint8 status,uint8_t *p,uint16_t n,void *ctx) {
    (void)p; (void)n; (void)ctx; status_seen=status;
}
static void destroy_att_send_op(struct att_send_op *op) { (void)op; }
"""
for name in ("construct_full_pdu", "attrib_callback_result"):
    att += function(bluez / "attrib/gattrib.c", name)
att += function(bluez / "src/shared/att.c", "disc_att_send_op")
att += r"""
int main(void) {
    struct attrib_callbacks cb={result,NULL};
    struct att_send_op op={attrib_callback_result,&cb};
    unsigned char remote_error[4]={0x0a,3,0,5};
    disc_att_send_op(&op); assert(status_seen==14);
    attrib_callback_result(1,remote_error,4,&cb); assert(status_seen==5);
    return 0;
}
"""
with tempfile.TemporaryDirectory(prefix="e900-bt-whitebox-") as tmp:
    for name, source in (("rx", rx), ("att", att)):
        path = pathlib.Path(tmp) / (name + ".c")
        path.write_text(source)
        executable = path.with_suffix("")
        subprocess.run([shutil.which("clang") or "cc", "-std=c99", "-Wall",
                        "-Wextra", "-Werror", str(path), "-o", str(executable)], check=True)
        subprocess.run([str(executable)], check=True)
print("REPRODUCED: original RX callback delivers 1 but recycles N (N=1,2,3)")
print("REPRODUCED: original BlueZ disconnect maps NULL/0 to local ATT 0x0e")
print("PENDING: runtime RX batch size/loss and causal link to connection timeout")
