#!/usr/bin/env python3
"""Check linked DI diagnostic markers and identify the exact ARM64 Image."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path

MARKERS = {
    "di.e900_di_weave_ref_api": b"di.e900_di_weave_ref_api\0",
    "rdma_mgr.gxlx2_submit_di_api": b"rdma_mgr.gxlx2_submit_di_api\0",
    "rdma_mgr.gxlx2_playback_scan": b"rdma_mgr.gxlx2_playback_scan\0",
    "di_field_ready": b"E900-DI-FIELD ready seq=",
    "di_field_request": b"E900-DI-FIELD request call=",
    "di_field_live": b"E900-DI-FIELD live call=",
    "di.e900_di_sample": b"di.e900_di_sample\0",
    "di.e900_di_motion_read_trial": b"di.e900_di_motion_read_trial\0",
    "di.e900_di_mc_trial": b"di.e900_di_mc_trial\0",
    "di.e900_di_mc_mode": b"di.e900_di_mc_mode\0",
    "di_mc_pre_submit": b"E900-DI-MC pre stage=",
    "di_mc_irq_update": b"E900-DI-MC done pre=",
    "di_mc_post_live": b"E900-DI-MC live call=",
    "di_field_pixels": b"E900-DI-PIXEL seq=",
    "di_pre_writers": b"E900-DI-WR pre=",
    "di_post_owners": b"E900-DI-OWN call=",
    "di_post_read_mifs": b"E900-DI-READ call=",
    "di_live_read_ports": b"E900-DI-PORT live call=",
    "di_canvas_lut": b"E900-DI-LUT call=",
    "di_post_mix": b"E900-DI-MIX call=",
}
CONFIG = ("CONFIG_AMLOGIC_MEDIA_DEINTERLACE=y", "CONFIG_AMLOGIC_MEDIA_RDMA=y")


VDIN_CONFIG = ('CONFIG_AMLOGIC_MEDIA_VDIN=y', 'CONFIG_AMLOGIC_MEDIA_VIUIN=y')
VDIN_MARKERS = {'vdin_runtime_opt_in': b'tvin_vdin.gxlx2_capture\0',
                'vdin_capture_ready': b'capture_ready\0'}


def verify(image, config, require_vdin=False):
    raw = image.read_bytes()
    if raw[56:60] != b"ARMd":
        raise ValueError("Expected the raw linked ARM64 Image")
    entries = set(config.read_text().splitlines())
    required_config = CONFIG + (VDIN_CONFIG if require_vdin else ())
    markers = {**MARKERS, **VDIN_MARKERS} if require_vdin else MARKERS
    missing_config = set(required_config) - entries
    missing_markers = [name for name, marker in markers.items() if marker not in raw]
    if missing_config or missing_markers:
        raise ValueError(
            f"Missing linked DI diagnostics, config={sorted(missing_config)}, "
            f"markers={missing_markers}"
        )
    return {
        "schema": 1,
        "image": str(image),
        "image_sha256": sha256(raw).hexdigest(),
        "config_sha256": sha256(config.read_bytes()).hexdigest(),
        "markers": sorted(markers),
        "commit": os.environ.get("GITHUB_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "hardware_validation": "pending",
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--require-vdin", action="store_true")
    args = parser.parse_args()
    images = list(args.repo.glob("build.*/build/linux-*/arch/arm64/boot/Image"))
    if len(images) != 1:
        parser.error(f"Expected one raw ARM64 Image, found {len(images)}")
    image = images[0]
    try:
        kernel = image.parents[3]
        report = verify(image, kernel / ".config", args.require_vdin)
        for name in ("Module.symvers", "include/config/kernel.release"):
            path = kernel / name
            data = path.read_bytes()
            if not data.strip():
                raise ValueError(f"Empty linked kernel ABI metadata: {name}")
            report[name + "_sha256"] = sha256(data).hexdigest()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print("Verified linked DI markers:", ", ".join(report["markers"]))


if __name__ == "__main__":
    main()
