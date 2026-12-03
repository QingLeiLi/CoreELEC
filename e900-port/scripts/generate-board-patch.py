#!/usr/bin/env python3
"""Generate the board addition against the verified pinned DTS Makefile."""
import difflib
import hashlib
import json
import os
import pathlib
import subprocess
import tempfile

BOARD = "gxlx2_p291_1g_e900v21c"
PATCH = "linux/0003-e900v21c-usb-board.patch"


def render(port):
    """Derive the installed patch from the sole maintained board DTS.

    Keep the pinned Makefile hunk as a template; the checked-in DTS hunk is
    never used as build input. No source fixture download is needed here.
    """
    port = pathlib.Path(port)
    destination = f"arch/arm64/boot/dts/amlogic/coreelec-gxl/{BOARD}.dts"
    template = (port / "patches" / PATCH).read_text()
    marker = f"diff --git a/{destination} b/{destination}\n"
    if template.count(marker) != 1:
        raise ValueError("Unexpected generated board patch template")
    prefix = template.split(marker)[0]
    with tempfile.TemporaryDirectory(prefix="e900-board-generate-") as temporary:
        root = pathlib.Path(temporary)
        dts = root / destination
        dts.parent.mkdir(parents=True)
        dts.write_bytes((port / "boards" / (BOARD + ".dts")).read_bytes())
        for later in ["0050-e900-verified-sdio-highspeed.patch", "0049-e900-internal-phy-wol.patch"]:
            subprocess.run(["git", "apply", "--reverse", str(port / "patches/linux" / later)],
                           cwd=root, check=True)
        initial_board = dts.read_text()
    return (prefix + marker + "new file mode 100644\n" + ''.join(difflib.unified_diff(
        [], initial_board.splitlines(True), fromfile="/dev/null", tofile="b/" + destination))).encode()


def main():
    port = pathlib.Path(__file__).resolve().parents[1]
    audit = pathlib.Path(os.environ.get("E900_AUDIT_ROOT", port.parent / "coreelec-audit"))
    makefile = "arch/arm64/boot/dts/amlogic/Makefile"
    base = (audit / "sources" / makefile.replace("/", "__")).read_bytes()
    expected = next(row for row in json.loads((port / "tests/source-fixtures.json").read_text()) if row["path"] == makefile)
    assert hashlib.sha256(base).hexdigest() == expected["sha256"]
    # Independently verify the retained Makefile registration against the pin.
    with tempfile.TemporaryDirectory(prefix="e900-board-template-") as temporary:
        root = pathlib.Path(temporary)
        path = root / makefile
        path.parent.mkdir(parents=True)
        path.write_bytes(base)
        content = render(port)
        subprocess.run(["git", "apply", "--include=" + makefile, "-"], input=content, cwd=root, check=True)
        anchor = b"dtb-$(CONFIG_ARM64) += coreelec-gxl/gxl_p212_1g.dtb\n"
        wanted = base.replace(anchor, anchor + f"dtb-$(CONFIG_ARM64) += coreelec-gxl/{BOARD}.dtb\n".encode())
        assert path.read_bytes() == wanted
    output = port / "patches" / PATCH
    output.write_bytes(content)
    print(output)


if __name__ == "__main__":
    main()
