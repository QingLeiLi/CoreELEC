#!/usr/bin/env python3
"""Exercise the actual VD SRAM worker with late hardware blend commits."""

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
SOURCE = "drivers/amlogic/media/video_sink/video_hw.c"
PATCH = "0092-vd-retry-delayed-sram-poweroff.patch"


def worker(source, name):
    function = re.search(r"^static void do_vpu_delay_work\([^\n]+\)\n\{.*?^\}",
                         source, flags=re.M | re.S)
    assert function, name
    return function.group().replace("do_vpu_delay_work", name, 1)


def power_macros(source):
    return "\n".join(re.findall(
        r"^#define (?:VPU_DELAYWORK_\w+|VPU_VIDEO_LAYER\d_CHANGED|"
        r"VPU_MEM_POWEROFF_DELAY|DV_MEM_POWEROFF_DELAY)[ \t]+[^\n]+", source, re.M))


PRELUDE = r"""
#include <assert.h>
#include <stdbool.h>

#define VPP_MISC 100
#define VPP_VD1_PREBLEND  (1u << 0)
#define VPP_VD1_POSTBLEND (1u << 1)
#define VPP_VD2_PREBLEND  (1u << 2)
#define VPP_VD2_POSTBLEND (1u << 3)
#define VPU_MEM_POWER_ON 0
#define VPU_MEM_POWER_DOWN 1

enum bank {
    VPU_VIU_VD1, VPU_AFBC_DEC, VPU_DI_POST, VPU_VD1_SCALE, VPU_FGRAIN0,
    VPU_VIU_VD2, VPU_AFBC_DEC1, VPU_VD2_SCALE, VPU_FGRAIN1,
    VPU_DOLBY0, VPU_DOLBY1A, VPU_DOLBY1B, VPU_DOLBY2, VPU_DOLBY_CORE3, VPU_PRIME_DOLBY_RAM,
    BANK_COUNT
};
struct work_struct { int unused; };
static struct { unsigned int vpp_off; } dev = {32}, *cur_dev = &dev;
static struct { bool fgrain_support; } glayer_info[2];
static int vpu_delay_work_flag, vpu_mem_power_off_count, dv_mem_power_off_count;
static int vpu_vd1_clk_level;
static bool legacy_vpp = true, locked;
static unsigned int misc, reads, powerdowns[BANK_COUNT], powerups[BANK_COUNT];

#define spin_lock_irqsave(lock, flags) do { assert(!locked); locked = true; (flags) = 1; } while (0)
#define spin_unlock_irqrestore(lock, flags) do { assert(locked && (flags)); locked = false; } while (0)
static unsigned int READ_VCBUS_REG(unsigned int reg)
{
    assert(locked && reg == VPP_MISC + cur_dev->vpp_off);
    reads++;
    return misc;
}
static void switch_vpu_mem_pd_vmod(enum bank bank, int mode)
{
    if (mode == VPU_MEM_POWER_ON) {
        assert(!locked);
        powerups[bank]++;
    } else {
        assert(locked && mode == VPU_MEM_POWER_DOWN);
        powerdowns[bank]++;
    }
}
static void request_vpu_clk_vmod(int frequency, enum bank bank)
{
    assert(!locked && frequency == 360000000 && bank == VPU_VIU_VD1);
}
static void release_vpu_clk_vmod(enum bank bank)
{
    assert(!locked && bank == VPU_VIU_VD1);
}
"""


CASES = r"""
int main(void)
{
    struct work_struct work = {0};
    const int vd1 = VPU_DELAYWORK_MEM_POWER_OFF_VD1;
    const int vd2 = VPU_DELAYWORK_MEM_POWER_OFF_VD2;

    vpu_delay_work_flag = vd1;
    vpu_mem_power_off_count = 1;
    misc = VPP_VD1_PREBLEND;
    baseline(&work);
    misc = 0;
    baseline(&work);
    assert(vpu_delay_work_flag == vd1 && !powerdowns[VPU_VIU_VD1]);

    vpu_delay_work_flag = vd1 | vd2;
    vpu_mem_power_off_count = VPU_MEM_POWEROFF_DELAY;
    misc = VPP_VD1_PREBLEND | VPP_VD2_POSTBLEND;
    for (int index = 0; index < VPU_MEM_POWEROFF_DELAY; index++)
        candidate(&work);
    assert(vpu_mem_power_off_count == 0 && vpu_delay_work_flag == (vd1 | vd2));
    assert(!powerdowns[VPU_VIU_VD1] && !powerdowns[VPU_VIU_VD2]);

    misc = VPP_VD2_POSTBLEND;
    candidate(&work);
    assert(vpu_delay_work_flag == vd2);
    assert(powerdowns[VPU_VIU_VD1] == 1 && powerdowns[VPU_AFBC_DEC] == 1);
    assert(!powerdowns[VPU_VD1_SCALE] && !powerdowns[VPU_VIU_VD2]);

    /* A new enable cancels the pending shutdown before the worker retries. */
    VD2_MEM_POWER_ON();
    misc = 0;
    reads = 0;
    candidate(&work);
    assert(!reads && !powerdowns[VPU_VIU_VD2]);
    assert(powerups[VPU_VIU_VD2] == 1 && powerups[VPU_AFBC_DEC1] == 1);

    vpu_delay_work_flag = vd2 | VPU_DELAYWORK_MEM_POWER_OFF_DOLBY0;
    vpu_mem_power_off_count = 2;
    dv_mem_power_off_count = 1;
    legacy_vpp = false;
    glayer_info[1].fgrain_support = true;
    candidate(&work);
    assert(!reads && !powerdowns[VPU_VIU_VD2] && powerdowns[VPU_DOLBY0] == 1);
    candidate(&work);
    candidate(&work);
    assert(!vpu_delay_work_flag && reads == 1 && !locked);
    assert(powerdowns[VPU_VIU_VD2] == 1 && powerdowns[VPU_AFBC_DEC1] == 1);
    assert(powerdowns[VPU_VD2_SCALE] == 1 && powerdowns[VPU_FGRAIN1] == 1);
    assert(powerdowns[VPU_DOLBY0] == 1);
    return 0;
}
"""


with tempfile.TemporaryDirectory(prefix="e900-vd-sram-") as tmp:
    root = Path(tmp)
    expected = next(row["sha256"] for row in json.loads(
        (PORT / "tests/source-fixtures.json").read_text()) if row["path"] == SOURCE)
    data = (AUDIT / "sources" / SOURCE.replace("/", "__")).read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected
    target = root / SOURCE
    target.parent.mkdir(parents=True)
    target.write_bytes(data)
    for patch in sorted((PORT / "patches/linux").glob("*.patch")):
        if "+++ b/" + SOURCE not in patch.read_text():
            continue
        if patch.name == PATCH:
            before = target.read_text()
        subprocess.run(["git", "apply", "--include=" + SOURCE, str(patch)],
                       cwd=root, check=True)
        if patch.name == PATCH:
            after = target.read_text()
    assert "VPU_VIDEO_LAYER1_CHANGED" not in after
    enable_vd2 = re.search(r"^#define VD2_MEM_POWER_ON\(\).*?while \(0\)$",
                           after, re.M | re.S)
    assert enable_vd2
    source = root / "test.c"
    source.write_text(PRELUDE + "\n" + power_macros(before) + "\n"
                      + enable_vd2.group() + "\n" + worker(before, "baseline") + "\n"
                      + worker(after, "candidate") + CASES)
    binary = root / "test"
    subprocess.run([shutil.which("clang") or "cc", "-std=gnu99", "-Wall", "-Wextra",
                    "-Wno-unused-parameter", "-Werror", str(source), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True)

print("PASS: real VD worker retries after expiry, protects both blend inputs, respects cancellation and preserves Dolby timing")
