#!/usr/bin/env python3
"""Exercise the BL33 handoff predicate and headless frame ownership."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get("E900_AUDIT_ROOT", PORT.parent.parent / "coreelec-audit"))
LINUX = PORT / "patches/linux"
HDMI = "drivers/amlogic/media/vout/hdmitx/hdmi_tx_20"
MAIN = f"{HDMI}/hdmi_tx_main.c"
HW = f"{HDMI}/hw/hdmi_tx_hw.c"
HEADER = "include/linux/amlogic/media/vout/hdmi_tx/hdmi_tx_module.h"
VIDEO = f"{HDMI}/hdmi_tx_video.c"
AMLVIDEO = "drivers/amlogic/media/video_processor/video_dev/amlvideo.c"


def function(source, name):
    return re.search(r"^[^\n]*\b" + name + r"\([^;]*?\)\n\{.*?^\}",
                     source, flags=re.M | re.S).group()


PRELUDE = r"""
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#define pr_info(...) do { if (false) printf(__VA_ARGS__); } while (0)
#define SYS ""
#define READ_ONCE(x) (x)
#define IS_BUILTIN(x) (x)
#define CONFIG_AMLOGIC_HDMITX 1
#define ATRACE_COUNTER(name, count) ((void)(count))
enum hdmi_vic { HDMI_UNKNOWN = 0, HDMI_1080p50 = 31 };
enum {
    HDMI_IEEEOUI = 0xc03, HDMI_TX_HPD_PLUGOUT = 2, EOTF_T_NULL = 0,
    MISC_HPD_GPI_ST, STAT_VIDEO_VIC, P_HHI_HDMI_PHY_CNTL0,
    HDMITX_DWC_FC_AVICONF0, HDMITX_DWC_VP_PR_CD, HDMITX_DWC_VP_REMAP,
};
enum { COLORSPACE_RGB444, COLORSPACE_YUV422, COLORSPACE_YUV444, COLORSPACE_YUV420 };
enum { COLORDEPTH_24B = 4, COLORDEPTH_30B, COLORDEPTH_36B, COLORDEPTH_48B };
struct hdmi_format_para { unsigned int cs, cd; };
struct hdmitx_vidpara { unsigned int color, color_depth; };
struct hdmitx_dev {
    bool gxlx2_direct_hdmi, edid_parsing, flag_3dfp, flag_3dss, flag_3dtb;
    int hdmi_current_eotf_type, hdmitx_event, chip_type;
    struct { unsigned int ieeeoui, native_Mode; } rxcap;
    struct {
        int (*cntlmisc)(struct hdmitx_dev *, int, unsigned int);
        int (*getstate)(struct hdmitx_dev *, int, unsigned int);
    } hwop;
    struct hdmi_format_para *para;
    struct hdmitx_vidpara *cur_video_param;
};
static unsigned int registers[16];
static int hpd, actual_vic, hpd_reads, frame_returns, notifications;
static int return_notifications;
static bool bl_active, e900_headless_recycle, e900_frame_stats;
static unsigned int e900_q_direct, e900_q_display;
static void atomic_inc(unsigned int *value) { (*value)++; }
static struct hdmitx_vidpara video_param;
static unsigned int hdmitx_rd_reg(unsigned int reg) { return registers[reg]; }
static unsigned int hd_read_reg(unsigned int reg) { return registers[reg]; }
static bool hdmitx_uboot_already_display(int chip_type) { return chip_type == 3 && bl_active; }
static int read_hpd(struct hdmitx_dev *dev, int cmd, unsigned int arg)
{
    assert(dev && cmd == MISC_HPD_GPI_ST && !arg);
    return hpd;
}
static int read_state(struct hdmitx_dev *dev, int cmd, unsigned int arg)
{
    assert(dev && cmd == STAT_VIDEO_VIC && !arg);
    return actual_vic;
}
static struct hdmitx_vidpara *hdmi_get_video_param(enum hdmi_vic vic)
{
    return vic == HDMI_1080p50 ? &video_param : NULL;
}

typedef unsigned int u32;
struct vframe_s { u32 pts_us64; bool returned; };
struct queue { struct vframe_s *frames[16]; unsigned int in, out; };
struct vivi_dev { struct queue q_omx, q_ready; int inst; const char *vf_provider_name, *vf_receiver_name; };
struct file { struct vivi_dev *dev; };
struct v4l2_buffer { u32 index; };
#define VFRAME_EVENT_PROVIDER_VFRAME_READY 7
#define VFRAME_EVENT_RECEIVER_PUT 8
static struct vivi_dev *video_drvdata(struct file *file) { return file->dev; }
static int get_hpd_state(void) { hpd_reads++; return hpd; }
static struct vframe_s *vfq_pop(struct queue *q)
{
    return q->in == q->out ? NULL : q->frames[q->out++];
}
static void vfq_push(struct queue *q, struct vframe_s *vf) { q->frames[q->in++] = vf; }
static unsigned int vfq_level(struct queue *q) { return q->in - q->out; }
static void vf_put(struct vframe_s *vf, const char *receiver)
{
    assert(receiver && !strcmp(receiver, "amlvideo-receiver") && !vf->returned);
    vf->returned = true;
    frame_returns++;
}
static void vf_notify_provider(const char *receiver, int event, void *data)
{
    assert(receiver && !strcmp(receiver, "amlvideo-receiver"));
    assert(event == VFRAME_EVENT_RECEIVER_PUT && !data);
    return_notifications++;
    assert(frame_returns == return_notifications);
}
static void vf_notify_receiver(const char *name, int event, void *data)
{
    assert(name && event == VFRAME_EVENT_PROVIDER_VFRAME_READY && !data);
    notifications++;
}
"""

CASES = r"""
static void test_handoff(void)
{
    struct hdmi_format_para para = { COLORSPACE_RGB444, COLORDEPTH_24B };
    struct hdmitx_dev h = {
        .gxlx2_direct_hdmi = true, .edid_parsing = true, .chip_type = 3,
        .rxcap = { HDMI_IEEEOUI, 0x30 }, .hwop = { read_hpd, read_state },
        .para = &para,
    };
    hpd = 1;
    bl_active = true;
    actual_vic = HDMI_1080p50;
    registers[P_HHI_HDMI_PHY_CNTL0] = 1;
    assert(e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    assert(hdmitx_adopt_display(&h, HDMI_1080p50));
    assert(h.cur_video_param == &video_param && video_param.color_depth == para.cd);
    assert(!hdmitx_adopt_display(&h, HDMI_UNKNOWN));
    assert(!e900_keep_boot_hdmi(&h, HDMI_UNKNOWN, &para));

    h.gxlx2_direct_hdmi = false;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    h.gxlx2_direct_hdmi = true;
    h.edid_parsing = false;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    h.edid_parsing = true;
    h.hdmitx_event = HDMI_TX_HPD_PLUGOUT;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    h.hdmitx_event = 0;
    hpd = 0;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    hpd = 1;
    bl_active = false;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    bl_active = true;
    registers[P_HHI_HDMI_PHY_CNTL0] = 0;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    registers[P_HHI_HDMI_PHY_CNTL0] = 1;
    actual_vic = 16;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    actual_vic = HDMI_1080p50;
    registers[HDMITX_DWC_VP_PR_CD] = 6 << 4;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    para.cd = COLORDEPTH_36B;
    assert(e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    registers[HDMITX_DWC_FC_AVICONF0] = COLORSPACE_YUV422;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    para.cs = COLORSPACE_YUV422;
    registers[HDMITX_DWC_VP_REMAP] = 2;
    assert(e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
    h.rxcap.native_Mode = 0x20;
    assert(!e900_keep_boot_hdmi(&h, HDMI_1080p50, &para));
}

static void test_qbuf(bool enabled, int plugged, int inst, bool expect_recycle)
{
    struct vivi_dev dev = { .inst = inst, .vf_provider_name = "amlvideo",
                            .vf_receiver_name = "amlvideo-receiver" };
    struct file file = { &dev };
    struct v4l2_buffer buffer = { 4 };
    struct vframe_s a = {3, false}, b = {4, false}, c = {5, false};

    e900_frame_stats = true;
    hpd = plugged;
    hpd_reads = frame_returns = notifications = 0;
    return_notifications = 0;
    e900_q_direct = e900_q_display = 0;
    e900_headless_recycle = enabled;
    vfq_push(&dev.q_omx, &a);
    vfq_push(&dev.q_omx, &b);
    vfq_push(&dev.q_omx, &c);
    assert(!vidioc_qbuf(&file, NULL, &buffer));
    assert(vfq_level(&dev.q_omx) == 1 && !c.returned);
    assert(a.returned == expect_recycle && b.returned == expect_recycle);
    assert(frame_returns == (expect_recycle ? 2 : 0));
    assert(return_notifications == frame_returns);
    assert(notifications == (expect_recycle ? 0 : 2));
    assert(vfq_level(&dev.q_ready) == (expect_recycle ? 0 : 2));
    assert(hpd_reads == (enabled && !inst));
    assert(e900_q_direct == (unsigned int)(!inst && expect_recycle ? 2 : 0));
    assert(e900_q_display == (unsigned int)(!inst && !expect_recycle ? 2 : 0));
}

static void test_qbuf_reconnect(void)
{
    struct vivi_dev dev = { .vf_provider_name = "amlvideo", .vf_receiver_name = "amlvideo-receiver" };
    struct file file = { &dev };
    struct v4l2_buffer buffer = { 3 };
    struct vframe_s before = {3, false}, after = {4, false};

    e900_headless_recycle = e900_frame_stats = true;
    hpd = 0;
    frame_returns = notifications = hpd_reads = 0;
    return_notifications = 0;
    vfq_push(&dev.q_omx, &before);
    vfq_push(&dev.q_omx, &after);
    assert(!vidioc_qbuf(&file, NULL, &buffer));
    assert(before.returned && !after.returned && !notifications);
    hpd = 1;
    buffer.index = 4;
    assert(!vidioc_qbuf(&file, NULL, &buffer));
    assert(!after.returned && frame_returns == 1 && notifications == 1 && hpd_reads == 2);
    assert(vfq_pop(&dev.q_ready) == &after && !vfq_level(&dev.q_omx));
}

int main(void)
{
    test_handoff();
    test_qbuf(false, 0, 0, false);
    test_qbuf(true, 1, 0, false);
    test_qbuf(true, 0, 1, false);
    test_qbuf(true, 0, 0, true);
    test_qbuf_reconnect();
    return 0;
}
"""

paths = (MAIN, HW, HEADER, VIDEO, AMLVIDEO)
fixtures = {row["path"]: row for row in json.loads((PORT / "tests/source-fixtures.json").read_text())}

with tempfile.TemporaryDirectory(prefix="e900-handoff-headless-") as temp:
    root = Path(temp)
    for path in paths:
        data = (AUDIT / "sources" / path.replace("/", "__")).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[path]["sha256"]
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for patch in sorted(LINUX.glob("*.patch")):
        old_paths = set(re.findall(r"^--- a/(.+)$", patch.read_text(), re.M))
        includes = [f"--include={p}" for p in paths if p in old_paths]
        if includes:
            subprocess.run(["git", "apply", *includes, str(patch)], cwd=root, check=True)
    main, hw, _, video, amlvideo = ((root / p).read_text() for p in paths)
    assert main.count("set_disp_mode_auto_inner(xchg(") == 1
    plugin = function(main, "hdmitx_hpd_plugin_handler")
    assert plugin.index("set_disp_mode_auto_inner(xchg(") < plugin.index("e900 HDMI plugin result:")
    dqbuf = function(amlvideo, "vidioc_dqbuf")
    for branch, counter in (
        ("AMLVIDEO_POOL_SIZE - 1) {", "e900_dq_full"),
        ("if (!vf_peek(dev->vf_receiver_name)) {", "e900_dq_no_provider_frame"),
        ("if (!dev->vf) {", "e900_dq_get_empty"),
        ("vfq_push(&dev->q_omx, dev->vf);", "e900_dq_ok"),
    ):
        fragment = dqbuf.split(branch, 1)[1].split("atomic_inc(", 1)[1]
        assert fragment.startswith("&" + counter + ")"), counter
    irq = function(hw, "intr_handler")
    assert irq.index("xchg(&hdev->e900_boot_handoff, 0)") < irq.index("/* check HPD status */")
    set_mode = function(main, "set_disp_mode_auto_inner")
    assert set_mode.index("hdmitx_adopt_display(hdev, vic)") < set_mode.index("hdmitx_pre_display_init()")
    assert set_mode.index("hdmitx_set_display(hdev, vic)") < set_mode.index("hdmitx_set_audio(hdev,")
    c = root / "test.c"
    c.write_text("\n".join((PRELUDE, function(main, "e900_keep_boot_hdmi"),
                            function(video, "hdmitx_adopt_display"), function(amlvideo, "amlvideo_vf_put"),
                            function(amlvideo, "vidioc_qbuf"), CASES)))
    binary = root / "test"
    subprocess.run([shutil.which("clang") or "cc", "-std=gnu89", "-Wall", "-Wextra",
                    "-Werror", "-Wno-unused-parameter", str(c), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)

print("PASS: pinned HDMI/amlvideo patch stack, BL33 HDMI eligibility and fallback, QBUF ownership")
