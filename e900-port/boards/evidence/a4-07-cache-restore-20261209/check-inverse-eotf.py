"""Run the actual inverse-EOTF selector and tables after the decoder patches."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PORT = Path(__file__).resolve().parents[3]
FILE = "drivers/amlogic/media/enhancement/amvecm/amcsc.c"

PRELUDE = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
enum { VPP_XVYCC_MISC, ADDRESS, DATA, CONTROL };
static unsigned address, programmed[65], data_writes, control, latches;
static void write_reg(unsigned port, unsigned value)
{
    if (port == ADDRESS) {
        address = value;
    } else {
        assert(port == DATA && address < 65);
        programmed[address] = value;
        ++data_writes;
    }
}
static void write_bits(unsigned port, unsigned value, unsigned offset, unsigned bits)
{
    assert(bits == 3);
    if (port == VPP_XVYCC_MISC) {
        assert(value == 7 && offset == 4);
        ++latches;
    } else {
        assert(port == CONTROL && offset == 12);
        control = value;
    }
}
#define VSYNC_WRITE_VPP_REG write_reg
#define WRITE_VPP_REG_BITS write_bits
"""

CHECKS = r"""
static void verify_curve(const unsigned *expected)
{
    assert(data_writes == 65 && control == 4);
    for (int i = 0; i < EOTF_INV_LUT_NEG2048_SIZE; i++)
        assert(programmed[i] == (unsigned)invlut_y_neg[i]);
    for (int i = 0; i < EOTF_INV_LUT_SIZE; i++)
        assert(programmed[EOTF_INV_LUT_NEG2048_SIZE + i] == expected[i]);
    for (int i = 0; i < EOTF_INV_LUT_1024_SIZE; i++)
        assert(programmed[EOTF_INV_LUT_NEG2048_SIZE + EOTF_INV_LUT_SIZE + i] ==
               (unsigned)invlut_y_1024[i]);
    data_writes = 0;
}

int main(void)
{
    unsigned initial[EOTF_INV_LUT_SIZE];
    unsigned command = INVLUT_HLG;
    memcpy(initial, invlut_y, sizeof(initial));
    assert(memcmp(initial, invlut_hlg_y, sizeof(initial)) != 0);

    replay(NULL, 1);
    verify_curve(initial);
    replay(&command, 0);
    assert(command == INVLUT_HLG && control == 0 && data_writes == 0);

    replay(&command, 1);
    assert(command == 0);
    verify_curve(invlut_hlg_y);
    replay(NULL, 0);
    assert(control == 0 && data_writes == 0);
    replay(NULL, 1);
    verify_curve(invlut_hlg_y);
    replay(&command, 1);
    verify_curve(invlut_hlg_y);
    assert(latches == 6);
    puts("PASS: inverse EOTF default replay, explicit HLG, cached HLG replay and disable");
}
"""


def check(fixtures):
    fixture = fixtures / "sources" / FILE.replace("/", "__")
    data = fixture.read_bytes()
    manifest = json.loads((PORT / "tests/source-fixtures.json").read_text())
    expected = next(entry["sha256"] for entry in manifest if entry["path"] == FILE)
    assert hashlib.sha256(data).hexdigest() == expected

    with tempfile.TemporaryDirectory(prefix="e900-inverse-eotf-") as name:
        work = Path(name)
        source = work / FILE
        source.parent.mkdir(parents=True)
        source.write_bytes(data)
        for patch in sorted((PORT / "patches/linux").glob("*.patch")):
            subprocess.run(["git", "apply", "--include=" + FILE, str(patch)], cwd=work, check=True)
        source = source.read_text()

        macros = re.findall(r"^#define (?:EOTF_INV_LUT_\w+|INVLUT_HLG) \d\w*$", source, re.M)
        assert len(macros) == 4
        arrays = re.findall(r"^static (?:unsigned )?int invlut_(?:y|hlg_y|y_neg|y_1024)\["
                            r"\w+\] = \{[\s\S]+?^\};", source, re.M)
        assert len(arrays) == 4
        setter = source[source.index("void set_vpp_lut("):]
        selector = setter.rindex("} else if (lut_sel == VPP_LUT_INV_EOTF)", 0, setter.index("\n}"))
        branch = setter[setter.index("{", selector) + 1:setter.index("\n\t}\n\tif (debug_csc", selector)]
        replay = ("static void replay(unsigned *r, int on)\n"
                  "{\n\tint i;\n\tunsigned addr_port = ADDRESS, data_port = DATA, ctrl_port = CONTROL;"
                  + branch + "\n}\n")
        (work / "inverse-eotf.c").write_text("\n".join([PRELUDE, *macros, *arrays, replay, CHECKS]))
        subprocess.run(["cc", "-std=gnu99", "-Werror", "inverse-eotf.c", "-o", "inverse-eotf"],
                       cwd=work, check=True)
        subprocess.run([work / "inverse-eotf"], check=True)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
