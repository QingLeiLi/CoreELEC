#!/usr/bin/env python3
"""Copy build outputs and provenance into the persistent Linux work volume."""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import sys

repo = pathlib.Path(sys.argv[1]).resolve()
profile = sys.argv[2]
if profile not in {"baseline", "identify", "hdmi", "decoder"}:
    raise SystemExit("Unknown profile")
work_root = pathlib.Path(os.environ.get("E900_WORK_ROOT", "/work"))
dest = work_root / "export" / profile
dest.mkdir(parents=True, exist_ok=True)
state = json.loads((repo / ".e900-profile.json").read_text())
state["status"] = "experimental-not-hardware-validated"
state["last_action"] = sys.argv[3]
state["last_action_exit_code"] = int(sys.argv[4])
artifacts = []
paths = []
state["usb_image_prepared"] = False
marker = repo / ".e900-usb-image.json"
if state["last_action"] == "image" and state["last_action_exit_code"] == 0 and marker.exists():
    spec = importlib.util.spec_from_file_location("usb_image", pathlib.Path(__file__).with_name("prepare-usb-image.py"))
    usb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(usb)
    prepared = json.loads(marker.read_text())
    relative = pathlib.Path(prepared["image"])
    if relative.is_absolute() or ".." in relative.parts or relative.parent != pathlib.Path("target"):
        raise ValueError("Unexpected prepared image path")
    image = repo / relative
    if (prepared.get("schema") == 2
            and prepared["run_id"] == os.environ.get("GITHUB_RUN_ID", "local")
            and prepared["run_attempt"] == os.environ.get("GITHUB_RUN_ATTEMPT", "local")
            and prepared["profile_state_sha256"] == usb.sha256(repo / ".e900-profile.json")
            and prepared["boot_script_sha256"] == usb.sha256(usb.PORT / "boards/e900-usb-image.src")
            and prepared["sha256"] == usb.sha256(image)
            and prepared["board"]["sha256"] == usb.board.validate(usb.board.find_board(repo))["sha256"]):
        paths.extend([image, image.with_name(image.name + ".sha256"), image.with_name(image.name + ".json")])
        state["usb_image_prepared"] = True
        state["usb_image"] = prepared
# Keep previously exported images or kernel ABI files from a failed retry
# from being paired with output from the current attempt.
old_metadata = dest / "build-metadata.json"
if old_metadata.exists():
    for entry in json.loads(old_metadata.read_text()).get("artifacts", []):
        relative = pathlib.Path(entry["path"])
        if (not relative.is_absolute() and ".." not in relative.parts and relative.parts
                and (relative.parts[0] == "target" or relative.name in {"Module.symvers", "kernel.release"})):
            old = dest / relative
            if old.is_file() and not old.is_symlink():
                old.unlink()

paths.extend(repo.glob("build.*/build/media_modules-aml-*/drivers/**/*.ko"))
for build in repo.glob("build.*/build/linux-*"):
    paths.extend(build.glob("drivers/net/netconsole.ko"))
    paths.extend(build.glob("arch/arm64/boot/Image*"))
    paths.extend(build.glob(".config"))
    if state["last_action_exit_code"] == 0 and state["last_action"] in {"linux", "image"}:
        paths.extend(build.glob("Module.symvers"))
        paths.extend(build.glob("include/config/kernel.release"))
    paths.extend(build.glob("arch/arm64/boot/dts/amlogic/coreelec-gxl/gxlx2_p291_1g_e900v21c.dtb"))
for source in paths:
    if not source.is_file() or source.is_symlink():
        continue
    relative = source.relative_to(repo)
    target = dest / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    artifacts.append(dict(path=str(relative), sha256=digest.hexdigest(), size=source.stat().st_size))
# Ship the same revision's standalone diagnostic tool and instructions with
# both kernel-only and image builds; this does not install or enable them.
port = pathlib.Path(__file__).resolve().parents[1]
for relative, source in [
    ("debug-tools/e900-debug.py", port / "scripts/e900-debug.py"),
    ("debug-tools/e900-submit-trace.py", port / "scripts/e900-submit-trace.py"),
    ("debug-tools/e900-collect-di-motion.sh", port / "scripts/e900-collect-di-motion.sh"),
    ("debug-tools/e900-di-compare.py", port / "scripts/e900-di-compare.py"),
    ("debug-tools/check-usb-kernel-abi.py", port / "scripts/check-usb-kernel-abi.py"),
    ("debug-tools/DI-FACTORY-WHITEBOX-20261213.md", port / "boards/DI-FACTORY-WHITEBOX-20261213.md"),
    ("debug-tools/DI-POST-RDMA-VALIDATION.md", port / "boards/DI-POST-RDMA-VALIDATION.md"),
    ("debug-tools/e900-playback-audit.py", port / "scripts/e900-playback-audit.py"),
    ("debug-tools/e900-playback-session.py", port / "scripts/e900-playback-session.py"),
    ("debug-tools/PLAYBACK-AUDIT-20261127.md", port / "boards/PLAYBACK-AUDIT-20261127.md"),
    ("debug-tools/FULL-CHAIN-OBSERVABILITY-20261127.md", port / "boards/FULL-CHAIN-OBSERVABILITY-20261127.md"),
    ("debug-tools/VD1-VPP-CONVERGENCE.md", port / "boards/VD1-VPP-CONVERGENCE.md"),
    ("debug-tools/VD1-VPP-CONVERGENCE-HISTORY.md", port / "boards/VD1-VPP-CONVERGENCE-HISTORY.md"),
    ("debug-tools/SUBMISSION-TABLES.md", port / "boards/SUBMISSION-TABLES.md"),
    ("debug-tools/e900-loopback.py", port / "scripts/e900-loopback.py"),
    ("debug-tools/e900-register-transition.py", port / "scripts/e900-register-transition.py"),
    ("debug-tools/REGISTER-ONLY-TRANSITIONS.md", port / "boards/REGISTER-ONLY-TRANSITIONS.md"),
    ("debug-tools/e900-transition.py", port / "scripts/e900-transition.py"),
    ("debug-tools/BLEND-SOURCE-AUDIT-20261125.md", port / "boards/BLEND-SOURCE-AUDIT-20261125.md"),
    ("debug-tools/RUNTIME-SR-FIX.md", port / "boards/RUNTIME-SR-FIX.md"),
    ("debug-tools/BLEND-TRANSITION-RECORDER.md", port / "boards/BLEND-TRANSITION-RECORDER.md"),
    ("debug-tools/e900-pixel-probe.py", port / "scripts/e900-pixel-probe.py"),
    ("debug-tools/INTERMEDIATE-PIXEL-PROBES.md", port / "boards/INTERMEDIATE-PIXEL-PROBES.md"),
    ("debug-tools/DEBUG-FOUNDATION.md", port / "boards/DEBUG-FOUNDATION.md"),
    *[("debug-tools/" + name, port / "boards" / name) for name in
      ("GEN3-OSD-EXPERIMENT.md", "GEN3-RESEARCH-20261124.md", "BUILD287-VALIDATION.md")],
    ("debug-tools/DISPLAY-CHAIN-ANALYSIS.md", port / "boards/DISPLAY-CHAIN-ANALYSIS.md"),
    ("debug-tools/LEGACY-LOOPBACK-CALIBRATION-20261124.md", port / "boards/LEGACY-LOOPBACK-CALIBRATION-20261124.md"),
    *[("debug-tools/evidence/" + name, port / "boards/evidence" / name) for name in
      ["loopback285-first.png", "loopback285-repeat.png", "loopback285-repeat-canvas.png", "loopback285-metadata.json"]],
    *[("debug-tools/evidence/" + f.name, f) for f in sorted((port / "boards/evidence").glob("*287*"))],
    ("debug-tools/e900-calibrate-loopback.py", port / "scripts/e900-calibrate-loopback.py"),
    ("debug-tools/e900-start-capture.sh", port / "scripts/e900-start-capture.sh"),
    ("debug-tools/e900-capture-ready.sh", port / "scripts/e900-capture-ready.sh"),
    ("debug-tools/inspect-vdin-snapshot.py", port / "scripts/inspect-vdin-snapshot.py"),
]:
    target = dest / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    artifacts.append(dict(path=relative, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                          size=source.stat().st_size))
state["artifacts"] = artifacts
(dest / "build-metadata.json").write_text(json.dumps(state, indent=2) + "\n")
(dest / "NOT-READY-TO-FLASH.txt").unlink(missing_ok=True)
(dest / "USB-TEST-STATUS.txt").write_text(
    "Experimental build output. Hardware validation remains pending.\n"
    f"Prepared USB test image in this run: {state['usb_image_prepared']}\n"
    "Only a prepared *-E900V21C-USB-TEST.img.gz is intended for external USB testing.\n"
    "Do not install to eMMC or use generic target output as a board image.\n")
logs = dest / "logs"
logs.mkdir(exist_ok=True)
for source in (work_root / "logs").glob(profile + "-*.log"):
    shutil.copy2(source, logs / source.name)
print(f"Exported {len(artifacts)} artifacts to {dest}")
