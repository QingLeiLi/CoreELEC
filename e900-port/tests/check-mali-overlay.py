#!/usr/bin/env python3
"""Run the installed Mali selector against binary DT compatibility lists."""

import importlib.util
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("install", PORT / "scripts/install-patches.py")
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)

PREFIX = "projects/Amlogic-ce/devices/Amlogic-ng/filesystem/"
SCRIPT = PREFIX + "usr/lib/e900-boot/e900-libmali-overlay-setup.sh"
SERVICE = PREFIX + "usr/lib/systemd/system/libmali.service.d/20-e900-libmali-overlay.conf"
overlay = installer.image_overlay_files("decoder")
assert overlay[SERVICE].decode().splitlines() == [
    "[Service]", "ExecStart=", "ExecStart=/bin/sh /usr/lib/e900-boot/e900-libmali-overlay-setup.sh",
]
assert not {SCRIPT, SERVICE} & installer.image_overlay_files("hdmi").keys()

with tempfile.TemporaryDirectory(prefix="e900-mali-overlay-") as temporary:
    root = Path(temporary)
    compatible = root / "compatible"
    link = root / "var/lib/libMali.so"
    link.parent.mkdir(parents=True)
    selector = root / "selector.sh"
    selector.write_text(overlay[SCRIPT].decode()
                        .replace("/proc/device-tree/compatible", str(compatible))
                        .replace("/usr/lib/libMali.", str(root / "libMali."))
                        .replace("/var/lib/libMali.so", str(link)))
    libraries = {variant: root / f"libMali.{variant}.so"
                 for variant in ("m450", "dvalin", "gondul")}
    for library in libraries.values():
        library.touch()

    def run(board):
        compatible.write_bytes(b"\0".join(item.encode() for item in board) + b"\0")
        return subprocess.run(["sh", str(selector)], capture_output=True, text=True)

    for board, expected in [
        (("skyworth,e900v21c", "amlogic,gxlx2"), "m450"),
        (("skyworth,e900v21c-extra", "amlogic,g12b"), "gondul"),
        (("amlogic,g12a", "amlogic,g12b"), "gondul"),
        (("amlogic,g12a",), "dvalin"),
        (("amlogic,sc2",), "dvalin"),
        (("amlogic, Gxl",), "m450"),
    ]:
        result = run(board)
        assert result.returncode == 0 and link.readlink() == libraries[expected], result.stderr
    link.unlink()
    result = run(("amlogic,gxlx2",))
    assert result.returncode and "no library matches" in result.stderr and not link.is_symlink()
    result = run(("skyworth,e900v21c",))
    assert result.returncode == 0 and link.readlink() == libraries["m450"]

    libraries["gondul"].unlink()
    result = run(("amlogic,g12b",))
    assert result.returncode and "missing or unreadable" in result.stderr
    assert link.readlink() == libraries["m450"]

    link.unlink()
    link.mkdir()
    result = run(("skyworth,e900v21c",))
    assert result.returncode and "found a directory" in result.stderr
    assert not list(link.iterdir())

print("PASS: shipped Mali selector binds E900 without alias, preserves supported variants and reports unresolved links")
