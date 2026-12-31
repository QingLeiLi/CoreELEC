#!/usr/bin/env python3
"""Fault-inject the pinned and patched V4L2 adapter's initialization path."""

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
ADAPTER = Path("drivers/amvdec_ports/aml_vcodec_adapt.c")
CORE = Path("drivers/frame_provider/decoder/utils/vdec.c")

STUBS = r"""
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include <errno.h>
#define BIT(n) (1U << (n))
#define IS_ERR_OR_NULL(p) (!(p))
#define v4l_dbg(...) ((void)0)
#define container_of(p, type, member) ((type *)((char *)(p) - offsetof(type, member)))

enum vdec_type_e { VDEC_1, VDEC_HEVC };
enum {
    PORT_TYPE_VIDEO = 1, PORT_TYPE_FRAME = 2, PORT_TYPE_MPTS = 4,
    PORT_TYPE_HEVC = 8, PORT_TYPE_ES = 16, PORT_FLAG_VFORMAT = 1,
    MESON_CPU_MAJOR_ID_M6 = 6, MESON_CPU_MAJOR_ID_M8 = 8,
    MESON_CPU_MAJOR_ID_TXLX = 38, VFORMAT_H264 = 2, VFORMAT_H264_4K2K = 3,
    VFORMAT_HEVC = 4, VFORMAT_VP9 = 5, BUF_TYPE_VIDEO = 0, BUF_TYPE_HEVC = 1,
    BUF_FLAG_IN_USE = 1
};
struct stream_port_s { int type, flag, vformat, pcr_inited; bool is_4k; };
struct stream_buf_s { int type, flag; };
struct sysinfo { int width, height; };
struct vdec_s {
    struct stream_port_s *port;
    struct sysinfo *sys_info;
    struct vdec_s *slave;
    int port_flag;
};
struct aml_vdec_adapt {
    struct vdec_s *vdec;
    struct stream_buf_s *active_stream_buf;
    unsigned int decoder_power_mask;
    bool hardware_enabled, decoder_init_started, parser_ready;
    struct stream_port_s port;
};
int video_decoder_release(struct aml_vdec_adapt *adapt);

static struct stream_buf_s bufs[2] = {{BUF_TYPE_VIDEO, 0}, {BUF_TYPE_HEVC, 0}};
static struct sysinfo size = {3840, 2160};
static struct vdec_s decoder;
enum {
    FAIL_NONE, FAIL_CREATE, FAIL_BUFFER, FAIL_DECODER, FAIL_PARSER,
    FAIL_UNSUPPORTED_CPU, FAIL_VDEC_POWER, FAIL_HEVC_POWER, FAIL_VDEC_GATE
};
static int cpu = 42, fail_at, live, gates, refs[2], buffers, parser, connects;
static int destroys, releases;

static int get_cpu_type(void) { return cpu; }
static bool has_hevc_vdec(void) { return true; }
static bool vdec_dual(struct vdec_s *d) { return !!d->slave; }
static int vdec_power_get(enum vdec_type_e core)
{
    if ((fail_at == FAIL_VDEC_POWER && core == VDEC_1) ||
        (fail_at == FAIL_HEVC_POWER && core == VDEC_HEVC))
        return -ENODEV;
    refs[core]++;
    return 0;
}
static void vdec_poweroff(enum vdec_type_e core) { assert(refs[core] > 0); refs[core]--; }
static void amports_switch_gate(const char *gate, int on)
{
    (void)gate;
    gates += on ? 1 : -1;
    assert(gates >= 0);
}
static int amports_enable_stream_gate(const char *gate)
{
    if (fail_at == FAIL_VDEC_GATE && !strcmp(gate, "vdec"))
        return -EIO;
    amports_switch_gate(gate, 1);
    return 0;
}
static struct vdec_s *vdec_create(struct stream_port_s *port, struct vdec_s *master)
{
    (void)master;
    if (fail_at == FAIL_CREATE)
        return NULL;
    assert(!live);
    live++;
    decoder = (struct vdec_s){.port = port, .sys_info = &size,
                               .port_flag = PORT_FLAG_VFORMAT};
    return &decoder;
}
static void vdec_destroy(struct vdec_s *d) { assert(d && live-- == 1); destroys++; }
static void vdec_release_pair(struct vdec_s *d) { assert(d && live-- == 1 && gates); releases++; }
static void vdec_connect(struct vdec_s *d) { assert(d && live); connects++; }
static void stbuf_fetch_init(void) {}
static void user_buffer_init(void) {}
static void change_vbufsize(struct vdec_s *d, struct stream_buf_s *b) { assert(d && b); }
static void set_default_params(struct aml_vdec_adapt *a) { assert(a); }
static void set_vdec_properity(struct vdec_s *d, struct aml_vdec_adapt *a)
{
    a->vdec = d;
    a->port.flag |= 8;
}
static int stbuf_init(struct stream_buf_s *b, struct vdec_s *d)
{
    assert(b && d && gates);
    if (fail_at == FAIL_BUFFER)
        return -EIO;
    buffers++;
    return 0;
}
static void stbuf_release(struct stream_buf_s *b) { assert(b && buffers-- == 1); }
static int vdec_init(struct vdec_s *d, int is_4k)
{
    assert(d && is_4k && refs[VDEC_HEVC]);
    return fail_at == FAIL_DECODER ? -EIO : 0;
}
static int esparser_init(struct stream_buf_s *b, struct vdec_s *d)
{
    assert(b && d && buffers);
    if (fail_at == FAIL_PARSER)
        return -EIO;
    parser++;
    return 0;
}
static void esparser_release(struct stream_buf_s *b) { assert(b && parser-- == 1); }
"""

CASES = r"""
int main(void)
{
    const int expected_errors[] = {
        [FAIL_CREATE] = -1,
        [FAIL_BUFFER] = -EIO,
        [FAIL_DECODER] = -EIO,
        [FAIL_PARSER] = -EIO,
        [FAIL_UNSUPPORTED_CPU] = -1,
        [FAIL_VDEC_POWER] = -ENODEV,
        [FAIL_HEVC_POWER] = -ENODEV,
        [FAIL_VDEC_GATE] = -EIO,
    };

    for (int failure = FAIL_CREATE; failure <= FAIL_VDEC_GATE; ++failure) {
        struct aml_vdec_adapt adapt = {
            .port = {.type = PORT_TYPE_VIDEO | PORT_TYPE_ES, .vformat = VFORMAT_H264, .flag = 4}
        };
        fail_at = failure;
        cpu = failure == FAIL_UNSUPPORTED_CPU ? 5 : 42;
        refs[VDEC_HEVC] = 1;  /* An unrelated owner stays powered. */
        assert(video_decoder_init(&adapt) == expected_errors[failure]);
        assert(adapt.port.flag == 4);
        assert(!adapt.vdec && !adapt.active_stream_buf && !adapt.decoder_power_mask);
        assert(!adapt.hardware_enabled && !adapt.decoder_init_started && !adapt.parser_ready);
        assert(!live && !gates && !buffers && !parser && !connects);
        assert(!refs[VDEC_1] && refs[VDEC_HEVC] == 1);
    }
    assert(destroys == 5 && releases == 2);

    for (int frame = 0; frame <= 1; ++frame) {
        struct aml_vdec_adapt adapt = {
            .port = {.type = PORT_TYPE_VIDEO | (frame ? PORT_TYPE_FRAME : PORT_TYPE_ES),
                     .vformat = VFORMAT_H264}
        };
        fail_at = FAIL_NONE;
        cpu = 42;
        connects = 0;
        assert(!video_decoder_init(&adapt));
        assert(video_decoder_init(&adapt) == -EBUSY);
        assert(connects == 1 && gates == 3 && refs[VDEC_1] == 1 && refs[VDEC_HEVC] == 2);
        assert(buffers == !frame && parser == !frame);
        assert(!video_decoder_release(&adapt));
        assert(!video_decoder_release(&adapt));
        assert(!live && !gates && !buffers && !parser);
        assert(!refs[VDEC_1] && refs[VDEC_HEVC] == 1);
    }
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="e900-v4l2-rollback-") as temporary:
    root = Path(temporary)
    files = {ADAPTER, ADAPTER.with_suffix(".h"), CORE}
    for row in json.loads((PORT / "tests/source-fixtures.json").read_text()):
        path = Path(row["path"])
        if path not in files:
            continue
        data = (AUDIT / "sources" / row["path"].replace("/", "__")).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["sha256"]
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for patch in sorted((PORT / "patches/media").glob("*.patch")):
        subprocess.run(["git", "apply", *("--include=" + str(path) for path in files), str(patch)],
                       cwd=root, check=True)
    adapter = (root / ADAPTER).read_text()
    core = (root / CORE).read_text()
    assert "if (!IS_ERR_OR_NULL(vdec->dev))\n\t\tplatform_device_unregister" in core
    assert "if (initialized) {\n\t\tmutex_lock(&vdec_mutex)" in core
    names = ("v4l2_get_decoder_power", "v4l2_put_decoder_power", "enable_hardware",
             "disable_hardware", "release_decoder_instance", "video_component_init",
             "vdec_ports_init", "video_decoder_init", "video_decoder_release")
    functions = []
    for name in names:
        expression = rf"^(?:static )?(?:void|int) {name}\([^;]*?\)\n\{{.*?^\}}"
        functions.append(re.search(expression, adapter, re.M | re.S).group())
    test = root / "test.c"
    binary = root / "test"
    test.write_text(STUBS + "\n".join(functions) + CASES)
    subprocess.run([shutil.which("clang") or "cc", "-std=gnu99", "-Wall", "-Wextra", "-Werror",
                    str(test), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)

print("PASS: V4L2 allocation, admission, clock, power, buffer, decoder and parser failures unwind owned resources")
