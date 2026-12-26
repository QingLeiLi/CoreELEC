"""Compare the effective and candidate HEVC DMC call sequences on a host."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[2]
FILE = "drivers/frame_provider/decoder/utils/vdec.c"


def function(text, name):
    signature = re.search(
        r"^(?:static )?(?:void|unsigned int) " + name + r"\([^;]*?\)\s*\{",
        text,
        re.M,
    )
    assert signature, name
    start = text.index("{", signature.start())
    end = start + 1
    depth = 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[signature.start():end] + "\n"


PRELUDE = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define AM_MESON_CPU_MAJOR_ID_M8B 0x1b
#define AM_MESON_CPU_MAJOR_ID_G12A 0x28
#define AM_MESON_CPU_MAJOR_ID_G12B 0x29
#define AM_MESON_CPU_MAJOR_ID_GXLX2 0x2a
#define AM_MESON_CPU_MAJOR_ID_SM1 0x2b
#define AM_MESON_CPU_MAJOR_ID_TL1 0x2e
#define AM_MESON_CPU_MAJOR_ID_TM2 0x2f
#define AM_MESON_CPU_MAJOR_ID_SC2 0x32
#define DMC_REQ_CTRL 1
#define DMC_CHAN_STS 2
#define TM2_REVB_DMC_CHAN_STS 3
#define HEVC_STREAM_CONTROL 1
#define HEVC_SAO_MMU_RESET_CTRL 2
#define DOS_SW_RESET3 3
#define HEVC_WRRSP_LMEM 4
#define RESET7_REGISTER_LEVEL 1
#define P_RESETCTRL_RESET5_LEVEL 2
#define VFORMAT_AVS2 14
#define VDEC_INPUT_TARGET_VLD 0
#define VDEC_INPUT_TARGET_HEVC 1
#define IS_ERR_OR_NULL(p) (!(p))
#define pr_debug(...) ((void)0)
#define spin_lock_irqsave(lock, flags) ((flags)=0)
#define spin_unlock_irqrestore(lock, flags) ((void)(flags))
#define pr_info(...) ((void)0)
struct vdec_input_s { unsigned target; };
struct vdec_s { int format, frame_based; void *dev; struct vdec_input_s input; };
struct event { unsigned kind, addr, value; };
static struct event events[64];
static unsigned req, count, cpu, tm2b;
static bool staged_status;
static unsigned status_reads, first_status, later_status;
static int get_cpu_major_id(void) { return cpu; }
static int get_cpu_type(void) { return cpu; }
static bool is_meson_rev_b(void) { return tm2b; }
static bool is_cpu_tm2_revb(void) { return tm2b; }
static bool input_frame_based(struct vdec_s *v) { return v->frame_based; }
static void note(unsigned kind, unsigned addr, unsigned value) {
    assert(count < 64);
    events[count++] = (struct event){kind, addr, value};
}
static void vdec_stop_armrisc(unsigned target) { note(7, target, 0); }
static void vdec_dmc_pipeline_reset(void) { note(8, 0, 0); }
static unsigned codec_dmcbus_read(int reg) {
    unsigned value = reg == DMC_REQ_CTRL ? req : 0xffffffffu;
    if (staged_status && (reg == DMC_CHAN_STS || reg == TM2_REVB_DMC_CHAN_STS))
        value = status_reads++ == 0 ? first_status : later_status;
    note(1, reg, value);
    return value;
}
static void codec_dmcbus_write(int reg, unsigned value) { note(2, reg, value); req = value; }
static unsigned READ_VREG(int reg) { note(3, reg, 0); return 0; }
static void WRITE_VREG(int reg, unsigned value) { note(4, reg, value); }
static unsigned READ_RESET_REG(int reg) { note(5, reg, 0); return 0; }
static void WRITE_RESET_REG(int reg, unsigned value) { note(6, reg, value); }
'''

MAIN = r'''
typedef void (*operation)(struct vdec_s *);
static void original_wait(struct vdec_s *v) { (void)v; original_hevc_wait_ddr(); }
static void candidate_wait(struct vdec_s *v) { (void)v; candidate_hevc_wait_ddr(); }

int main(void) {
    const operation original[] = {original_vdec_disable_DMC, original_vdec_enable_DMC,
        original_wait, original_hevc_reset_core};
    const operation candidate[] = {candidate_vdec_disable_DMC, candidate_vdec_enable_DMC,
        candidate_wait, candidate_hevc_reset_core};
    const unsigned seeds[] = {0, 0x100, 0xdeef, 0xdfef, 0xffff, 0x12345678};
    unsigned cases = 0, affected = 0;
    for (cpu = 0; cpu < 128; cpu++)
        for (tm2b = 0; tm2b < 2; tm2b++)
            for (unsigned op = 0; op < 4; op++)
                for (unsigned target = 0; target < 2; target++)
                    for (unsigned cfg = 0; cfg < 4; cfg++)
                        for (unsigned s = 0; s < sizeof(seeds) / sizeof(seeds[0]); s++) {
                            struct vdec_s v = {cfg & 1 ? VFORMAT_AVS2 : 0,
                                cfg & 2, cfg & 2 ? &v : NULL, {target}};
                            struct event expected[64];
                            unsigned n;
                            bool preserve = cpu == 0x2a && op >= 2;
                            req = seeds[s]; count = 0;
                            original[op](&v);
                            n = count;
                            memcpy(expected, events, n * sizeof(*events));
                            req = seeds[s]; count = 0;
                            candidate[op](&v);
                            assert(count == n);
                            for (unsigned i = 0; i < n; i++) {
                                unsigned val = expected[i].value;
                                assert(events[i].kind == expected[i].kind);
                                assert(events[i].addr == expected[i].addr);
                                if (preserve && events[i].kind <= 2 && events[i].addr == DMC_REQ_CTRL)
                                    val = (val & ~0x100) | (seeds[s] & 0x100);
                                assert(events[i].value == val);
                            }
                            if (preserve)
                                assert((req & 0x100) == (seeds[s] & 0x100));
                            cases++;
                            affected += preserve;
                        }
    printf("%u scenarios passed; %u GXLX2 reset/drain comparisons preserve bit8\n",
        cases, affected);

    /* A bit8-only idle sample satisfied the old wait before HEVC bit4 changed. */
    cpu = AM_MESON_CPU_MAJOR_ID_GXLX2;
    staged_status = true;
    first_status = 1u << 8;
    later_status = first_status | (1u << 4);
    for (unsigned op = 2; op < 4; op++)
        for (tm2b = 0; tm2b < 2; tm2b++) {
            struct vdec_s v = {0, 1, NULL, {VDEC_INPUT_TARGET_HEVC}};
            req = 0xffff;
            count = status_reads = 0;
            original[op](&v);
            assert(status_reads == 1);

            req = 0xffff;
            count = status_reads = 0;
            candidate[op](&v);
            assert(status_reads == 2);
            assert((req & (1u << 8)) != 0);
        }
    puts("GXLX2 reset/drain waits for HEVC idle after a bit8-only sample");
}
'''


def check(audit):
    fixture = audit / "sources" / FILE.replace("/", "__")
    item = next(row for row in json.loads((PORT / "tests/source-fixtures.json").read_text())
                if row["path"] == FILE)
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == item["sha256"]
    with tempfile.TemporaryDirectory(prefix="e900-hevc-mask-test-") as temp:
        root = Path(temp)
        source = root / FILE
        source.parent.mkdir(parents=True)
        shutil.copyfile(fixture, source)

        for patch in sorted((PORT / "patches/media").glob("*.patch")):
            subprocess.run(["git", "apply", "--include=" + FILE, str(patch)],
                           cwd=root, check=True)
        baseline = source.read_text()
        subprocess.run(["git", "apply", "--unidiff-zero", str(HERE / "candidate-hevc-dmc-mask.diff")],
                       cwd=root, check=True)
        updated = source.read_text()
        names = ["vdec_disable_DMC", "vdec_enable_DMC", "hevc_wait_ddr", "hevc_reset_core"]
        code = PRELUDE + function(baseline, "vdec_vld_dmc_mask")
        code += function(updated, "vdec_hevc_dmc_mask")
        for label, text in [("original", baseline), ("candidate", updated)]:
            code += "".join(function(text, name).replace(name, f"{label}_{name}", 1)
                            for name in names)
        (root / "model.c").write_text(code + MAIN)
        subprocess.run([shutil.which("clang") or "cc", "-std=gnu99", "-Wall", "-Wextra",
                        "-Werror", "model.c", "-o", "model"], cwd=root, check=True)
        subprocess.run([root / "model"], check=True)


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
