#!/usr/bin/env python3
"""Exercise decoder allocation, publication and power ownership on open/close."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get("E900_AUDIT_ROOT", PORT.parent / "coreelec-audit"))
AMPORTS = Path("drivers/stream_input/amports")
VDEC = Path("drivers/frame_provider/decoder/utils/vdec.c")
PATCH = PORT / "patches/media/0008-amstream-instance-power-ownership.patch"


def function(source, name):
    found = re.search(r"^static (?:int|void) " + name + r"\([^;]*?\)\n\{.*?^\}",
                      source, re.M | re.S)
    assert found, name
    return found.group()


STUBS = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

typedef unsigned int u32;
typedef int s32;
enum vdec_type_e { VDEC_1, VDEC_HEVC };
enum {
    PORT_TYPE_VIDEO = 1, PORT_TYPE_AUDIO = 2, PORT_TYPE_FRAME = 4,
    PORT_TYPE_DUALDEC = 8, PORT_TYPE_HEVC = 16, PORT_TYPE_MPTS = 32,
    PORT_FLAG_IN_USE = 1, AM_MESON_CPU_MAJOR_ID_M6 = 6, AM_MESON_CPU_MAJOR_ID_M8 = 8
};

#define BIT(n) (1u << (n))
#define GFP_KERNEL 0
#define pr_info(...) ((void)0)
#define pr_err(...) ((void)0)
#define pr_debug(...) ((void)0)
#define VDEC_PRINT_FUN_LINENO(...) ((void)0)

struct mutex { bool held; };
struct inode { int minor; };
struct file { void *private_data; const void *f_op; };
struct stream_port_s {
    int type, flag, vid, aid, sid, pcrid, pcr_inited;
    const void *fops;
};
struct vdec_s { struct vdec_s *slave; };
static struct mutex amstream_mutex;
static const int vframe_fops;
static struct stream_port_s ports[2];
static const int amstream_port_num = 2;
static int gates, power[2], creates, fail_create, live, force_dv_mode;
static void mutex_init(struct mutex *m) { m->held = false; }
static void mutex_lock(struct mutex *m) { assert(!m->held); m->held = true; }
static void mutex_unlock(struct mutex *m) { assert(m->held); m->held = false; }
static void mutex_destroy(struct mutex *m) { assert(!m->held); }
static int iminor(struct inode *node) { return node->minor; }
static int vdec_get_debug_flags(void) { return 0; }
static bool is_mult_inc(int type) { return !!(type & PORT_TYPE_FRAME); }
static bool is_support_no_parser(void) { return true; }
static bool has_hevc_vdec(void) { return true; }
static int get_cpu_major_id(void) { return 0x2a; }
static void timestamp_firstvpts_set(int pts) { assert(!pts); }
static void *kzalloc(size_t bytes, int flags) { assert(!flags); return calloc(1, bytes); }
static void kfree(void *ptr) { free(ptr); }
static struct vdec_s *vdec_create(struct stream_port_s *port, struct vdec_s *master)
{
    (void)port;
    (void)master;
    assert(amstream_mutex.held && gates == 0);
    if (++creates == fail_create)
        return NULL;
    ++live;
    return calloc(1, sizeof(struct vdec_s));
}
static void vdec_destroy(struct vdec_s *vdec) { assert(vdec && live-- > 0); free(vdec); }
static void vdec_release(struct vdec_s *vdec) { assert(gates > 0); vdec_destroy(vdec); }
static void amports_switch_gate(const char *name, int enable)
{
    (void)name;
    assert(amstream_mutex.held && (enable || gates > 0));
    gates += enable ? 1 : -1;
}
static void vdec_poweron(enum vdec_type_e core) { ++power[core]; }
static void vdec_poweroff(enum vdec_type_e core) { assert(power[core] > 0); --power[core]; }
"""

CASES = r"""
static bool port_get_inited(struct port_priv_s *priv) { (void)priv; return false; }
static void amstream_port_release(struct port_priv_s *priv) { (void)priv; assert(0); }

int main(void)
{
    int fops;
    struct inode inode = {0};
    struct file file = {0};
    ports[0].type = PORT_TYPE_VIDEO | PORT_TYPE_MPTS | PORT_TYPE_DUALDEC;
    ports[0].fops = &fops;
    for (fail_create = 1; fail_create <= 2; ++fail_create) {
        creates = 0;
        assert(amstream_open(&inode, &file) == -ENOMEM);
        assert(!live && !gates && !power[0] && !power[1]);
        assert(!file.private_data && !file.f_op && !ports[0].flag && !amstream_mutex.held);
    }

    fail_create = 0;
    assert(!amstream_open(&inode, &file));
    struct port_priv_s *priv = file.private_data;
    assert(live == 2 && gates == 3 && power[VDEC_1] == 1 && power[VDEC_HEVC] == 1);
    amstream_put_decoder_power(priv, VDEC_1);
    amstream_put_decoder_power(priv, VDEC_1);
    assert(!power[VDEC_1] && power[VDEC_HEVC] == 1);
    ++power[VDEC_1];  /* Represents a separate live instance. */
    ++power[VDEC_HEVC];
    priv->h264_4k_power_held = true;
    assert(!amstream_release(&inode, &file));
    assert(!live && !gates && power[VDEC_1] == 1 && !power[VDEC_HEVC]);
    assert(!ports[0].flag && !amstream_mutex.held);

    power[VDEC_1] = 0;
    ports[0].type = PORT_TYPE_VIDEO | PORT_TYPE_FRAME;
    assert(!amstream_open(&inode, &file));
    assert(live == 1 && power[VDEC_1] == 1 && !power[VDEC_HEVC]);
    assert(!amstream_release(&inode, &file));
    assert(!live && !gates && !power[VDEC_1] && !power[VDEC_HEVC]);
}
"""

with tempfile.TemporaryDirectory(prefix="e900-amstream-") as tmp:
    root = Path(tmp)
    files = {AMPORTS / "amports_priv.h", AMPORTS / "amstream.c", VDEC}
    for row in json.loads((PORT / "tests/source-fixtures.json").read_text()):
        name = Path(row["path"])
        if name not in files:
            continue
        data = (AUDIT / "sources" / row["path"].replace("/", "__")).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["sha256"]
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(data)
    subprocess.run(["git", "apply", str(PATCH)], cwd=root, check=True)
    amstream = (root / AMPORTS / "amstream.c").read_text()
    header = (root / AMPORTS / "amports_priv.h").read_text()
    private = re.search(r"^struct port_priv_s \{[^}]+\};", header, re.M).group()
    constructor = (root / VDEC).read_text().split("/* construct vdec strcture */", 1)[1]
    assert re.search(r"if \(!vdec\) \{\s*ida_simple_remove\(&vdec_core->ida, id\);"
                     r"\s*return NULL;\s*\}", constructor.split("EXPORT_SYMBOL(vdec_create);", 1)[0])
    init = function(amstream, "video_port_init")
    assert "&& !priv->h264_4k_power_held" in init
    assert "amstream_put_decoder_power(priv, VDEC_HEVC)" in init
    source = root / "test.c"
    source.write_text(STUBS + private + "\n"
                      "static bool port_get_inited(struct port_priv_s *priv);\n"
                      "static void amstream_port_release(struct port_priv_s *priv);\n"
                      + "\n".join(function(amstream, name) for name in (
                          "amstream_get_decoder_power", "amstream_put_decoder_power",
                          "amstream_release_decoder_power", "amstream_open", "amstream_release"))
                      + CASES)
    binary = root / "test"
    subprocess.run([shutil.which("clang") or "cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror",
                    str(source), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print("PASS: failed master/slave allocation leaves no port state or gates; close drops only held decoder refs")
