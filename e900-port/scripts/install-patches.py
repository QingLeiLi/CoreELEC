#!/usr/bin/env python3
"""Install a version-checked patch profile into a dedicated CoreELEC checkout."""
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

PORT = pathlib.Path(__file__).resolve().parent.parent
PINS = json.loads((PORT / "pins.json").read_text())
LINUX_DIR = "projects/Amlogic-ce/devices/Amlogic-ng/patches/linux"
WIRELESS_DIR = "projects/Amlogic-ce/packages/linux-drivers/amlogic/uwe5631-aml/patches"
SETTINGS_DIR = "projects/Amlogic-ce/packages/mediacenter/CoreELEC-settings/patches"
BLUEZ_DIR = "packages/network/bluez/patches"
CONNMAN_DIR = "packages/network/connman/patches"
IPTVSIMPLE_DIR = "packages/mediacenter/kodi-binary-addons/pvr.iptvsimple/patches"
KODI_DIR = "projects/Amlogic-ce/devices/Amlogic-ng/patches/kodi"
FFMPEG_DIR = "packages/multimedia/ffmpeg/patches/libreelec"
MEDIA_DIR = "projects/Amlogic-ce/packages/linux-drivers/amlogic/media_modules-aml/patches"
GPU_DIR = "projects/Amlogic-ce/devices/Amlogic-ng/patches/gpu-aml"
PROFILES = {
    "baseline": [],
    "identify": ["linux/0001-gxlx2-identity.patch",
                 "media/0001-gxlx2-identity-and-firmware-trace.patch"],
}
PROFILES["hdmi"] = PROFILES["identify"] + ["linux/0002-gxlx2-opt-in-hdmi-transport.patch"]
PROFILES["decoder"] = PROFILES["hdmi"] + ["media/0002-gxlx2-experimental-clock-registration.patch",
                                         "linux/0003-e900v21c-usb-board.patch",
                                         "linux/0005-gxlx2-optional-di-clock.patch",
                                         "linux/0006-gxlx2-direct-media-register-buses.patch",
                                         "media/0003-gxlx2-vld-dmc-channel.patch",
                                         "media/0004-gxlx2-hevc-dmc-vpu-port-isolation.patch",
                                         "media/0005-gxlx2-hevc-front-clock-only.patch",
                                         "media/0006-retry-failed-clock-changes.patch",
                                         "media/0007-avoid-vdec-power-reference-underflow.patch",
                                         "media/0008-amstream-instance-power-ownership.patch",
                                         "media/0009-v4l2-decoder-init-rollback.patch",
                                         "media/0010-initialize-decoder-status-ioctl.patch",
                                         "media/0011-tsdemux-release-clock-on-init-failure.patch",
                                         "media/0012-tsdemux-mask-parser-on-irq-failure.patch",
                                         "media/0013-tsdemux-release-only-initialized-parser.patch",
                                         "media/0014-tsdemux-stop-only-owned-pts-on-init-failure.patch",
                                         "media/0015-amstream-stop-pcr-on-subtitle-init-failure.patch",
                                         "media/0016-tsdemux-track-pts-through-audio-reset.patch",
                                         "media/0017-v4l2-handle-stream-clock-enable-failures.patch",
                                         "media/0018-amstream-ts-handle-stream-clock-enable-failures.patch",
                                         "media/0019-share-decoder-mux-clock-state.patch",
                                         "media/0020-vdec-unwind-core-probe-failures.patch",
                                         "media/0021-vdec-balance-runtime-pm-domain-references.patch",
                                         "media/0022-v4l2-propagate-runtime-power-resume-failures.patch",
                                         "media/0023-amstream-propagate-runtime-power-resume-failures.patch",
                                         "media/0024-amstream-preserve-clock-provider-errors.patch",
                                         "media/0025-gxlx2-rollback-legacy-mux-enable-failure.patch",
                                         "media/0026-gxlx2-rollback-legacy-clock-rate-failure.patch",
                                         "media/0027-gxlx2-enable-dos-gates-after-clock-rate.patch",
                                         "media/0028-unwind-media-clock-registration-failure.patch",
                                         "media/0029-clear-mux-rate-on-last-gate-release.patch",
                                         "media/0030-match-codec-in-decoder-clock-source-cache.patch",
                                         "media/0031-serialize-decoder-source-clock-updates.patch",
                                         "media/0032-invalidate-source-cache-on-direct-decode-clock-rate.patch",
                                         "media/0033-drain-decoder-rate-work-before-clock-shutdown.patch",
                                         "media/0034-stop-legacy-decoder-timers-before-work-drain.patch",
                                         "media/0035-quiesce-h264-recovery-and-mvc-allocation-work.patch",
                                         "media/0036-hevc-probe-preserve-shared-mutex-ownership.patch",
                                         "media/0037-initialize-decoder-fence-pool-once.patch",
                                         "media/0038-rollback-decoder-fence-timeline-failures.patch",
                                         "media/0039-require-scheduler-disconnect-before-decoder-reset.patch",
                                         "media/0040-skip-peer-after-decoder-disconnect-ack.patch",
                                         "media/0041-acknowledge-decoder-retirement-before-next-dispatch.patch",
                                         "media/0042-serialize-timed-out-decoder-release-with-dispatch.patch",
                                         "media/0043-drain-hevc-workers-before-freeing-local-buffers.patch",
                                         "media/0044-release-paired-decoders-before-shared-input.patch",
                                         "media/0045-release-v4l2-codec-mm-registrations-per-plane.patch",
                                         "media/0046-retire-v4l2-decoder-before-returning-aborted-buffers.patch",
                                         "media/0047-drain-secure-output-before-returning-dma-buffers.patch",
                                         "media/0048-publish-secure-input-ownership-only-after-acceptance.patch",
                                         "media/0049-serialize-dma-input-completion-with-queue-removal.patch",
                                         "media/0050-preserve-shared-mailbox-irq-callback-ownership.patch",
                                         "media/0051-publish-decoder-irq-after-kernel-registration.patch",
                                         "media/0052-preserve-decoder-owner-through-threaded-irq.patch",
                                         "media/0053-hold-decoder-core-until-mailbox-delivery-ends.patch",
                                         "media/0054-drain-decoder-mailbox-before-timeout-stop.patch",
                                         "media/0055-drain-codec-work-before-timeout-stop.patch",
                                         "media/0056-report-dmc-drain-without-releasing-busy-buffers.patch",
                                         "media/0057-retain-sao-mmu-pages-after-dma-timeout.patch",
                                         "media/0058-skip-h264-sao-completion-after-timeout-stop.patch",
                                         "media/0059-abort-h264-decode-on-sao-map-allocation-failure.patch",
                                         "media/0060-reject-short-decoder-mmu-maps.patch",
                                         "media/0061-rollback-av1-picture-buffer-setup.patch",
                                         "media/0062-track-hevc-scatter-after-mmu-map-failure.patch",
                                         "media/0063-prepare-hevc-v4l-capture-header-before-dequeue.patch",
                                         "media/0064-match-v4l-capture-buffer-to-decoder-slot.patch",
                                         "media/0065-serialize-v4l-capture-queue-publication.patch",
                                         "media/0066-snapshot-v4l-capture-slots-under-queue-lock.patch",
                                         "media/0067-validate-selected-v4l-capture-buffer-before-dequeue.patch",
                                         "media/0068-record-native-hevc-provider-handoff.patch",
                                         "media/0069-reserve-hevc-vframes-before-field-split.patch",
                                         "media/0070-publish-hevc-early-fences-only-with-vframe-slots.patch",
                                         "media/0071-release-only-reserved-vdec-fence-descriptors.patch",
                                         "media/0072-retire-overflowing-hevc-pending-fields-through-vframe-put.patch",
                                         "media/0073-keep-hevc-field-hdr10plus-buffers-independent.patch",
                                         "linux/0007-gxlx2-post2-matrix-guard.patch",
                                         "linux/0008-gxlx2-legacy-video-pipeline.patch",
                                         "linux/0009-gxlx2-mif-selection-probe.patch",
                                         "linux/0010-gxlx2-late-video-init-probe.patch",
                                         "linux/0011-gxlx2-synchronous-frame-capture.patch",
                                         "linux/0017-gxlx2-display-stage-hooks.patch",
                                         "linux/0019-gxlx2-deferred-video-register-init.patch",
                                         "linux/0020-gxlx2-netpoll-no-sleep.patch",
                                         "linux/0021-gxlx2-sr0-capability-guard.patch",
                                         "linux/0022-gxlx2-debug-foundation.patch",
                                         "linux/0023-gxlx2-gen3-source-experiment.patch",
                                         "linux/0024-gxlx2-rmw-and-osd-diagnostics.patch",
                                         "linux/0025-gxlx2-display-transition-evidence.patch",
                                         "linux/0027-gxlx2-intermediate-pixel-probes.patch",
                                         "linux/0028-gxlx2-blend-boundary-experiment.patch",
                                         "linux/0029-gxlx2-blend-transition-recorder.patch",
                                         "linux/0030-gxlx2-runtime-sr-capability-guard.patch",
                                         "linux/0031-gxlx2-pps-csc-transition-evidence.patch",
                                         "linux/0032-gxlx2-independent-video-rdma-watchdog.patch",
                                         "linux/0033-gxlx2-hdr-submission-evidence.patch",
                                         "linux/0035-gxlx2-pps-hdr-submission-tables.patch",
                                         "linux/0036-gxlx2-register-only-transition-observations.patch",
                                         "linux/0037-gxlx2-force-hdr2-reconfig-on-global-output-recovery.patch",
                                         "linux/0038-gxlx2-playback-timeline.patch",
                                         "linux/0040-gxlx2-active-hdr-control-readback.patch",
                                         "linux/0041-gxlx2-vd1-call-boundaries.patch",
                                         "linux/0042-gxlx2-downstream-return-reasons.patch",
                                         "linux/0043-gxlx2-live-playback-windows.patch",
                                         "linux/0044-gxlx2-legacy-sdr-csc-routing.patch",
                                         "linux/0045-gxlx2-all-output-legacy-csc-pq.patch",
                                         "linux/0046-gxlx2-idle-diagnostic-fast-paths.patch",
                                         "linux/0047-aml-bt-optional-host-wake.patch",
                                         "linux/0048-gxlx2-osd-bus-ready-rearm.patch",
                                         "linux/0049-e900-internal-phy-wol.patch",
                                         "linux/0050-e900-verified-sdio-highspeed.patch",
                                         "linux/0051-gxlx2-sdio-bounded-tuning.patch",
                                         "linux/0052-gxlx2-sdio-verified-window.patch",
                                         "linux/0053-gxlx2-emmc-readonly-probe.patch",
                                         "linux/0054-gxlx2-sdio-lower-uhs-modes.patch",
                                         "linux/0055-gxlx2-suspend-result.patch",
                                         "linux/0056-gxlx2-hdmi-resume-reset-isolation.patch",
                                         "linux/0057-gxlx2-pm-timeout-diagnostics.patch",
                                         "linux/0058-gxlx2-one-shot-wake-deadline.patch",
                                         "linux/0059-gxlx2-controlled-emmc-mpt.patch",
                                         "linux/0060-gxlx2-emmc-resume-result.patch",
                                         "linux/0061-gxlx2-hdmi-suspend-phy-order.patch",
                                         "linux/0062-gxlx2-hdmi-before-legacy-phy-off.patch",
                                         "linux/0063-gxlx2-emmc-v3-contract.patch",
                                         "linux/0064-e900-poweroff-wol-opt-in.patch",
                                         "linux/0065-gxlx2-legacy-di-capabilities.patch",
                                         "linux/0066-gxlx2-central-media-capabilities.patch",
                                         "linux/0067-gxlx2-di-irq-aggregation.patch",
                                         "linux/0068-dwmac-reject-missing-register-map.patch",
                                         "linux/0069-rdma-use-conflict-slot-index.patch",
                                         "linux/0070-cuva-queue-optional-drm.patch",
                                         "linux/0071-canvas-preserve-packed-zero-slots.patch",
                                         "linux/0072-vadj-preserve-legacy-pq-enable-bits.patch",
                                         "linux/0073-vpp-write-full-whitebalance-selector.patch",
                                         "linux/0074-vpp-allow-partial-lut-reloads.patch",
                                         "linux/0075-canvas-search-contiguous-slots-under-lock.patch",
                                         "linux/0076-rdma-discard-staged-writes-on-clear.patch",
                                         "linux/0077-gxlx2-di-post-handoff-trace.patch",
                                         "linux/0078-gxlx2-di-post-if2-capability.patch",
                                         "linux/0079-gxlx2-di-kdeint-trial.patch",
                                         "linux/0080-gxlx2-di-field-provenance.patch",
                                         "linux/0081-di-release-forced-weave-fields.patch",
                                         "linux/0082-trace-di-post-rdma-order.patch",
                                         "linux/0083-di-validation-abi.patch",
                                         "linux/0084-di-field-irq-and-canvas-provenance.patch",
                                         "linux/0085-di-sample-completed-cma-fields.patch",
                                         "linux/0086-di-log-pre-writers-and-post-mifs.patch",
                                         "linux/0087-di-reader-live-and-submit-coverage.patch",
                                         "linux/0088-di-reader-canvas-lut-readback.patch",
                                         "linux/0089-di-inline-motion-gate-trial.patch",
                                         "linux/0090-di-runtime-fifo-trial.patch",
                                         "linux/0091-gxlx2-di-motion-compensation-trial.patch",
                                         "linux/0092-vd-retry-delayed-sram-poweroff.patch",
                                         "linux/0093-gxlx2-keep-boot-hdmi-link.patch",
                                         "linux/0094-amlvideo-headless-recycle.patch",
                                         "linux/0095-gpu-cooling-handle-registration-errors.patch",
                                         "linux/0096-di-roll-back-partial-canvas-allocation.patch",
                                         "linux/0097-di-unwind-early-probe-failures.patch",
                                         "linux/0098-di-unwind-probe-on-canvas-exhaustion.patch",
                                         "linux/0099-di-reject-missing-buffer-size.patch",
                                         "linux/0100-di-normalize-rdma-bitfield-reads.patch",
                                         "linux/0101-playback-mark-recorder-freeze.patch",
                                         "linux/0102-pts-recover-from-allocation-failure.patch",
                                         "linux/0103-meson-mux-propagate-alternate-parent-rate-errors.patch",
                                         "linux/0104-meson-mux-guard-unresolved-parent.patch",
                                         "linux/0105-gxl-decoder-mux-balance-parent-holds.patch",
                                         "linux/0106-clk-composite-reject-unusable-rate-candidates.patch",
                                         "linux/0107-playback-record-safe-read-rejection.patch",
                                         "linux/0108-playback-sample-compressed-4k-pps.patch",
                                         "linux/0109-playback-record-osd-completion-table.patch",
                                         "linux/0110-playback-record-di-post-control-writes.patch",
                                         "linux/0111-playback-mark-kept-frame-di-if0-handoff.patch",
                                         "linux/0112-gxlx2-keep-di-scope-on-retained-vd1-frame.patch",
                                         "gpu-aml/0001-mali-check-cooling-registration.patch",
                                         "gpu-aml/0002-mali-bind-mpgpu-sysfs-to-probe.patch",
                                         "gpu-aml/0003-mali-propagate-early-probe-errors.patch",
                                         "gpu-aml/0004-mali-release-init-pm-reference-on-reset-error.patch",
                                         "wireless/0001-wcnlog-dynamic-major.patch",
                                         "wireless/0002-gxlx2-hci-bounded-wait.patch",
                                         "wireless/0003-gxlx2-wcn-wake-error-state.patch",
                                         "wireless/0004-gxlx2-bt-pm-error-propagation.patch",
                                         "wireless/0005-gxlx2-wcn-resume-irq-trigger.patch",
                                         "wireless/0006-bt-rx-batch-delivery.patch",
                                         "wireless/0007-p291-wowlan-opt-in.patch",
                                         "wireless/0008-gxlx2-disconnect-filter-lifetime.patch",
                                         "wireless/0009-aml-sdio-driver-lifetime.patch",
                                         "wireless/0010-e900-use-host-wifi-scan.patch",
                                         "connman/0001-e900-close-ap-before-station-scan.patch",
                                         "settings/0001-bluetooth-localized-prompts.patch",
                                         "settings/0002-wizard-offline-chinese.patch",
                                         "bluez/0001-opt-in-att-mtu23.patch",
                                         "ffmpeg/0001-rtp-demuxer-honor-url-buffer-size.patch",
                                         "ffmpeg/0002-e900-log-udp-receive-buffer.patch",
                                         "kodi/0002-e900-rtp-video-start-trial.patch",
                                         "kodi/0003-pvr-channel-lookup-readiness.patch",
                                         "kodi/0004-e900-pvr-close-outgoing-video-trial.patch",
                                         "kodi/0005-e900-pvr-rtp-receive-buffer-trial.patch",
                                         "kodi/0006-e900-rtp-start-clock-preroll-trial.patch",
                                         "kodi/0007-e900-align-configured-rtp-hevc-start-trial.patch",
                                         "kodi/0008-e900-limit-seekable-http-vod-queue.patch",
                                         "kodi/0009-e900-apply-calibration-to-all-mode-aliases.patch",
                                         "kodi/0010-amlogic-check-decoder-status-queries.patch",
                                         "kodi/0011-amlogic-use-steady-decoder-timing.patch",
                                         "kodi/0012-synchronize-log-settings.patch",
                                         "kodi/0013-amlogic-reject-invalid-input-before-buffer-query.patch",
                                         "kodi/0014-guard-multi-info-table-access.patch",
                                         "kodi/0015-keep-iptv-socket-capacity-in-default-log.patch",
                                         "kodi/0016-e900-observe-video-render-handoff.patch",
                                         "pvr.iptvsimple/0001-reject-incomplete-compressed-content.patch",
                                         "pvr.iptvsimple/0002-refresh-xmltv-in-background.patch",
                                         "pvr.iptvsimple/0003-reload-guide-cache-after-clock-adjustment.patch",
                                         "pvr.iptvsimple/0004-reject-nonpositive-programme-duration.patch",
                                         "pvr.iptvsimple/0005-lock-refresh-schedule-settings.patch",
                                         "pvr.iptvsimple/0006-reject-unreadable-programme-timestamps.patch",
                                         "pvr.iptvsimple/0007-handle-short-start-dates-in-first-aired.patch"]
BOARD = "gxlx2_p291_1g_e900v21c"
HOST_CODEGEN = dict(schema=1, cflags="-march=x86-64 -mtune=generic",
                    upstream_optimize_sha256="8291f139ca78f0d949cc85e6f94b6d48c946fd28485c8ba12d5c810aaec61429")


CAPTURE_PATCHES = [
    "linux/0012-gxlx2-vdin-routing.patch",
    "linux/0013-gxlx2-vdin-dma-lifecycle.patch",
    "linux/0014-gxlx2-vdin-ready-snapshot.patch",
    "linux/0015-e900-vdin-clock-bindings.patch",
    "linux/0016-gxlx2-vdin-builtin-linkage.patch",
    "linux/0018-gxlx2-vdin-observe-before-ack.patch",
    "linux/0026-gxlx2-vdin-fresh-request-evidence.patch",
    "linux/0039-gxlx2-vdin-slot-completion-evidence.patch",
]
CAPTURE_CONFIG = "projects/Amlogic-ce/devices/Amlogic-ng/linux/linux.aarch64.conf"
CAPTURE_CONFIG_BASE_SHA256 = "9bf441cc9ed301de8b3be8ab05cdf2e3d0de9fc4fd50f8e02ec848f378088362"
CAPTURE_CONFIG_PREVIOUS_EXTRA = "\n# E900 optional completed-frame VDIN diagnostics\nCONFIG_AMLOGIC_MEDIA_TVIN=y\nCONFIG_AMLOGIC_MEDIA_VDIN=y\nCONFIG_AMLOGIC_MEDIA_VIUIN=y\n"
# Enabling VIN exposes these sibling prompts; they are not required for capture.
CAPTURE_DISABLED_INPUTS = ("TVIN_BT656", "TVIN_HDMI_EXT", "TVIN_HDMI",
                           "TVIN_AFE", "TVIN_CSI", "ADC")
CAPTURE_CONFIG_EXTRA = CAPTURE_CONFIG_PREVIOUS_EXTRA + "".join(
    f"# CONFIG_AMLOGIC_MEDIA_{name} is not set\n" for name in CAPTURE_DISABLED_INPUTS)
CAPTURE_BUILTIN_DEPS = ("MEDIA_SUPPORT", "VIDEO_DEV", "VIDEO_V4L2",
                        "VIDEOBUF2_CORE", "VIDEOBUF2_MEMOPS", "VIDEOBUF2_DMA_CONTIG")
CAPTURE_CONFIG_LEGACY_EXTRA = CAPTURE_CONFIG_PREVIOUS_EXTRA.replace("CONFIG_AMLOGIC_MEDIA_VDIN=y", "CONFIG_AMLOGIC_MEDIA_VDIN=m").replace("CONFIG_AMLOGIC_MEDIA_VIUIN=y", "CONFIG_AMLOGIC_MEDIA_VIUIN=m")


def patch_content(relative):
    if relative == "linux/0003-e900v21c-usb-board.patch":
        spec = importlib.util.spec_from_file_location("e900_board_generator", PORT / "scripts/generate-board-patch.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        return generator.render(PORT)
    return (PORT / "patches" / relative).read_bytes()


def selected_patches(profile):
    selected = list(PROFILES[profile])
    if os.environ.get("E900_SOURCE_TRACE", "0") == "1":
        if profile != "decoder":
            raise RuntimeError("Source tracing requires the decoder board profile")
        selected.append("linux/0004-e900-source-boot-trace.patch")
    capture = os.environ.get("E900_VDIN_CAPTURE", "0")
    if capture not in {"0", "1"}:
        raise ValueError("E900_VDIN_CAPTURE must be 0 or 1")
    if capture == "1":
        if profile != "decoder":
            raise RuntimeError("VDIN diagnostics require the decoder board profile")
        selected.extend(CAPTURE_PATCHES)
    return selected


def capture_config_fix(repo, enabled):
    content = (repo / CAPTURE_CONFIG).read_text()
    base = content
    for managed_block in (CAPTURE_CONFIG_EXTRA, CAPTURE_CONFIG_PREVIOUS_EXTRA, CAPTURE_CONFIG_LEGACY_EXTRA):
        if content.endswith(managed_block):
            base = content[:-len(managed_block)].replace(
                "CONFIG_AMLOGIC_MEDIA_VIN=y", "# CONFIG_AMLOGIC_MEDIA_VIN is not set", 1)
            if (hashlib.sha256(base.encode()).hexdigest() != CAPTURE_CONFIG_BASE_SHA256 and
                    managed_block in (CAPTURE_CONFIG_EXTRA, CAPTURE_CONFIG_PREVIOUS_EXTRA) and
                    all(f"CONFIG_{name}=y" in base.splitlines() for name in CAPTURE_BUILTIN_DEPS)):
                for name in CAPTURE_BUILTIN_DEPS:
                    base = base.replace(f"CONFIG_{name}=y", f"CONFIG_{name}=m", 1)
            break
    if hashlib.sha256(base.encode()).hexdigest() != CAPTURE_CONFIG_BASE_SHA256:
        raise RuntimeError("Unmanaged or locally edited capture kernel configuration")
    updated = base
    metadata = None
    if enabled:
        updated = base.replace("# CONFIG_AMLOGIC_MEDIA_VIN is not set", "CONFIG_AMLOGIC_MEDIA_VIN=y", 1)
        for name in CAPTURE_BUILTIN_DEPS:
            if updated.splitlines().count(f"CONFIG_{name}=m") != 1:
                raise RuntimeError("Unexpected capture builtin dependency: " + name)
            updated = updated.replace(f"CONFIG_{name}=m", f"CONFIG_{name}=y", 1)
        updated += CAPTURE_CONFIG_EXTRA
        metadata = dict(destination=CAPTURE_CONFIG, base_sha256=CAPTURE_CONFIG_BASE_SHA256,
                        sha256=hashlib.sha256(updated.encode()).hexdigest())
    return CAPTURE_CONFIG, updated, metadata


def invalidated_packages(previous, state):
    if previous["pins"] != state["pins"] or previous["profile"] != state["profile"]:
        raise RuntimeError("Incompatible cached pins or profile")
    if previous.get("host_codegen") != state.get("host_codegen"):
        raise RuntimeError("Incompatible host code generation policy; use a fresh binary build cache")
    old = {entry["source"]: entry["sha256"] for entry in previous["patches"]}
    new = {entry["source"]: entry["sha256"] for entry in state["patches"]}
    changed = {name for name in old.keys() | new.keys() if old.get(name) != new.get(name)}
    packages = set()
    if any(name.startswith("linux/") for name in changed):
        packages.update(["linux", "media_modules-aml"])
    if any(name.startswith("media/") for name in changed):
        packages.add("media_modules-aml")
    if any(name.startswith("gpu-aml/") for name in changed):
        packages.add("gpu-aml")
    if any(name.startswith("wireless/") for name in changed):
        packages.add("uwe5631-aml")
    if any(name.startswith("bluez/") for name in changed):
        packages.add("bluez")
    if any(name.startswith("settings/") for name in changed):
        packages.add("CoreELEC-settings")
    if any(name.startswith("connman/") for name in changed):
        packages.add("connman")
    if any(name.startswith("pvr.iptvsimple/") for name in changed):
        packages.add("pvr.iptvsimple")
    if any(name.startswith("kodi/") for name in changed):
        packages.add("kodi")
    if any(name.startswith("ffmpeg/") for name in changed):
        packages.add("ffmpeg")
    old_sources = {entry["package"]: entry for entry in previous.get("source_downloads", [])}
    new_sources = {entry["package"]: entry for entry in state.get("source_downloads", [])}
    changed_sources = {name for name in old_sources.keys() | new_sources.keys()
                       if old_sources.get(name) != new_sources.get(name)}
    if changed_sources - set(new_sources.keys()):
        raise RuntimeError("Unexpected source download override")
    packages.update(changed_sources)
    old_install = {entry["package"]: entry for entry in previous.get("package_install_fixes", [])}
    new_install = {entry["package"]: entry for entry in state.get("package_install_fixes", [])}
    changed_install = {name for name in old_install.keys() | new_install.keys()
                       if old_install.get(name) != new_install.get(name)}
    if changed_install - set(new_install.keys()):
        raise RuntimeError("Unexpected package installation policy change")
    packages.update(changed_install)
    if (previous.get("build_options") != state.get("build_options") or
            previous.get("capture_config") != state.get("capture_config")):
        packages.update(["linux", "media_modules-aml"])
    old_timing = {e["destination"]: e for e in previous.get("boot_timing", [])}
    new_timing = {e["destination"]: e for e in state.get("boot_timing", [])}
    for name in old_timing.keys() | new_timing.keys():
        if old_timing.get(name) != new_timing.get(name):
            for entry in [old_timing.get(name), new_timing.get(name)]:
                if entry:
                    packages.update(entry["packages"])
    if "linux" in packages and "uwe5631-aml" in new_install:
        packages.add("uwe5631-aml")
    return sorted(packages)


def validate_packages(repo):
    for relative, key in [
        ("projects/Amlogic-ce/packages/linux/package.mk", "linux"),
        ("projects/Amlogic-ce/packages/linux-drivers/amlogic/media_modules-aml/package.mk", "media_modules"),
    ]:
        content = (repo / relative).read_text()
        if not re.search(r'PKG_VERSION="' + PINS[key] + '"', content):
            raise RuntimeError(f"Unexpected package revision: {relative}")


def keyutils_download_fix(repo):
    relative = "packages/sysutils/keyutils/package.mk"
    original = (repo / relative).read_text()
    digest = "a61d5706136ae4c05bd48f86186bcfdbd88dd8bd5107e3e195c924cfc1b39bb4"
    upstream = "https://git.kernel.org/pub/scm/linux/kernel/git/dhowells/keyutils.git/snapshot/${PKG_NAME}-${PKG_VERSION}.tar.gz"
    mirror = "https://deb.debian.org/debian/pool/main/k/keyutils/keyutils_${PKG_VERSION}.orig.tar.gz"
    source_name = 'PKG_SOURCE_NAME="${PKG_NAME}-${PKG_VERSION}.tar.gz"'
    if ('PKG_VERSION="1.6.3"' not in original or f'PKG_SHA256="{digest}"' not in original):
        raise RuntimeError("Unexpected keyutils version or checksum; refusing source URL override")
    urls = re.findall(r'^PKG_URL="([^"]*)"$', original, re.M)
    if len(urls) != 1 or urls[0] not in {upstream, mirror}:
        raise RuntimeError("Unexpected keyutils URL; refusing to overwrite local changes")
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    if names and names != [source_name]:
        raise RuntimeError("Unexpected keyutils source filename")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    metadata = dict(package="keyutils", version="1.6.3", archive_sha256=digest,
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def usbutils_download_fix(repo):
    relative = "packages/sysutils/usbutils/package.mk"
    original = (repo / relative).read_text()
    digest = "a6a25ffdcf9103e38d7a44732aca17073f4e602b92e4ae55625231a82702e05b"
    upstream = "http://kernel.org/pub/linux/utils/usb/usbutils/${PKG_NAME}-${PKG_VERSION}.tar.xz"
    mirror = "https://mirrors.edge.kernel.org/pub/linux/utils/usb/usbutils/${PKG_NAME}-${PKG_VERSION}.tar.xz"
    if ('PKG_VERSION="017"' not in original or f'PKG_SHA256="{digest}"' not in original):
        raise RuntimeError("Unexpected usbutils version or checksum; refusing source URL override")
    urls = re.findall(r'^PKG_URL="([^"]*)"$', original, re.M)
    if len(urls) != 1 or urls[0] not in {upstream, mirror}:
        raise RuntimeError("Unexpected usbutils URL; refusing to overwrite local changes")
    source_name = 'PKG_SOURCE_NAME="${PKG_NAME}-${PKG_VERSION}.tar.xz"'
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    if names and names != [source_name]:
        raise RuntimeError("Unexpected usbutils source filename")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    metadata = dict(package="usbutils", version="017", archive_sha256=digest,
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def connman_download_fix(repo):
    relative = "packages/network/connman/package.mk"
    original = (repo / relative).read_text()
    snapshot_digest = "22acfe9d5958d7983090232334a692eee66a12f3077e09e4f360276608156738"
    release_digest = "b8f5ab5d109d033edebe5b0564d20c9b7b9546a607195cdadc6754eb328b6f6e"
    upstream = "https://git.kernel.org/pub/scm/network/connman/connman.git/snapshot/connman-${PKG_VERSION}.tar.gz"
    mirror = "https://mirrors.edge.kernel.org/pub/linux/network/connman/connman-${PKG_VERSION}.tar.gz"
    source_name = 'PKG_SOURCE_NAME="connman-${PKG_VERSION}-release.tar.gz"'
    versions = re.findall(r'^PKG_VERSION="([^"]*)"$', original, re.M)
    urls = re.findall(r'^PKG_URL="([^"]*)"$', original, re.M)
    digests = re.findall(r'^PKG_SHA256="([^"]*)"$', original, re.M)
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    # The release archive has identical common source files plus autotools output.
    # It is a different archive, with its own checksum and distinct cache filename.
    if versions != ["1.43"] or not (
            (urls == [upstream] and digests == [snapshot_digest] and not names)
            or (urls == [mirror] and digests == [release_digest] and names == [source_name])):
        raise RuntimeError("Unexpected connman source configuration; refusing release archive override")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    content = re.sub(r'^PKG_SHA256="[^"]*"$', f'PKG_SHA256="{release_digest}"', content, flags=re.M)
    metadata = dict(package="connman", version="1.43", archive_sha256=release_digest,
                    original_snapshot_sha256=snapshot_digest, archive_kind="official-release",
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def wireguard_download_fix(repo):
    relative = "packages/network/wireguard-linux-compat/package.mk"
    original = (repo / relative).read_text()
    digest = "362d412693c8fe82de00283435818d5c5def7f15e2433a07a9fe99d0518f63c0"
    upstream = "https://git.zx2c4.com/wireguard-linux-compat/snapshot/wireguard-linux-compat-$PKG_VERSION.tar.xz"
    mirror = "https://sources.buildroot.net/wireguard-linux-compat/wireguard-linux-compat-${PKG_VERSION}.tar.xz"
    source_name = 'PKG_SOURCE_NAME="${PKG_NAME}-${PKG_VERSION}.tar.xz"'
    if (re.findall(r'^PKG_VERSION="([^"]*)"$', original, re.M) != ["1.0.20220627"]
            or re.findall(r'^PKG_SHA256="([^"]*)"$', original, re.M) != [digest]
            or re.findall(r'^PKG_URL="([^"]*)"$', original, re.M) not in [[upstream], [mirror]]):
        raise RuntimeError("Unexpected WireGuard source configuration; refusing download override")
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    if names and names != [source_name]:
        raise RuntimeError("Unexpected WireGuard source filename")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    metadata = dict(package="wireguard-linux-compat", version="1.0.20220627", archive_sha256=digest,
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def wireguard_tools_download_fix(repo):
    relative = "packages/network/wireguard-tools/package.mk"
    original = (repo / relative).read_text()
    old_digest = "69de713458a887cddb46b2fd1d43bf20548f693136af95792e65ec925538c770"
    digest = "97ff31489217bb265b7ae850d3d0f335ab07d2652ba1feec88b734bc96bd05ac"
    upstream = "https://git.zx2c4.com/wireguard-tools/snapshot/wireguard-tools-v${PKG_VERSION}.tar.xz"
    mirror = "https://sources.buildroot.net/wireguard-tools/wireguard-tools-${PKG_VERSION}.tar.xz"
    source_name = 'PKG_SOURCE_NAME="wireguard-tools-${PKG_VERSION}-buildroot.tar.xz"'
    versions = re.findall(r'^PKG_VERSION="([^"]*)"$', original, re.M)
    urls = re.findall(r'^PKG_URL="([^"]*)"$', original, re.M)
    digests = re.findall(r'^PKG_SHA256="([^"]*)"$', original, re.M)
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    if versions != ["1.0.20210914"] or not (
            (urls == [upstream] and digests == [old_digest] and not names)
            or (urls == [mirror] and digests == [digest] and names == [source_name])):
        raise RuntimeError("Unexpected WireGuard tools source configuration")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    content = re.sub(r'^PKG_SHA256="[^"]*"$', f'PKG_SHA256="{digest}"', content, flags=re.M)
    metadata = dict(package="wireguard-tools", version="1.0.20210914", archive_sha256=digest,
                    original_archive_sha256=old_digest, url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def u_boot_tools_download_fix(repo):
    relative = "projects/Amlogic-ce/packages/tools/u-boot-tools/package.mk"
    original = (repo / relative).read_text()
    digest = "e49337262ecac44dbdeac140f2c6ebd1eba345e0162b0464172e7f05583ed7bb"
    upstream = "ftp://ftp.denx.de/pub/u-boot/u-boot-$PKG_VERSION.tar.bz2"
    mirror = "https://sources.buildroot.net/u-boot-${PKG_VERSION}.tar.bz2"
    source_name = 'PKG_SOURCE_NAME="${PKG_NAME}-${PKG_VERSION}.tar.bz2"'
    if (re.findall(r'^PKG_VERSION="([^"]*)"$', original, re.M) != ["2016.03"]
            or re.findall(r'^PKG_SHA256="([^"]*)"$', original, re.M) != [digest]
            or re.findall(r'^PKG_URL="([^"]*)"$', original, re.M) not in [[upstream], [mirror]]):
        raise RuntimeError("Unexpected u-boot-tools source configuration; refusing download override")
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    if names and names != [source_name]:
        raise RuntimeError("Unexpected u-boot-tools source filename")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    metadata = dict(package="u-boot-tools", version="2016.03", archive_sha256=digest,
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def megatools_download_fix(repo):
    relative = "packages/tools/megatools/package.mk"
    original = (repo / relative).read_text()
    digest = "8dc1ca348633fd49de7eb832b323e8dc295f1c55aefb484d30e6475218558bdb"
    upstream = "https://megatools.megous.com/builds/megatools-${PKG_VERSION}.tar.gz"
    mirror = "https://deb.debian.org/debian/pool/main/m/megatools/megatools_${PKG_VERSION}.orig.tar.gz"
    source_name = 'PKG_SOURCE_NAME="${PKG_NAME}-${PKG_VERSION}.tar.gz"'
    if (re.findall(r'^PKG_VERSION="([^"]*)"$', original, re.M) != ["1.10.3"]
            or re.findall(r'^PKG_SHA256="([^"]*)"$', original, re.M) != [digest]
            or re.findall(r'^PKG_URL="([^"]*)"$', original, re.M) not in [[upstream], [mirror]]):
        raise RuntimeError("Unexpected megatools source configuration; refusing download override")
    names = re.findall(r'^PKG_SOURCE_NAME=.*$', original, re.M)
    if names and names != [source_name]:
        raise RuntimeError("Unexpected megatools source filename")
    replacement = f'PKG_URL="{mirror}"'
    if not names:
        replacement += "\n" + source_name
    content = re.sub(r'^PKG_URL="[^"]*"$', lambda _: replacement, original, flags=re.M)
    metadata = dict(package="megatools", version="1.10.3", archive_sha256=digest,
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def nano_download_fix(repo):
    relative = "packages/tools/nano/package.mk"
    original = (repo / relative).read_text()
    digest = "86f3442768bd2873cec693f83cdf80b4b444ad3cc14760b74361474fc87a4526"
    upstream = "https://www.nano-editor.org/dist/v${PKG_VERSION%%.*}/${PKG_NAME}-${PKG_VERSION}.tar.xz"
    mirror = "https://mirrors.kernel.org/gnu/nano/${PKG_NAME}-${PKG_VERSION}.tar.xz"
    if (re.findall(r'^PKG_VERSION="([^"]*)"$', original, re.M) != ["7.2"]
            or re.findall(r'^PKG_SHA256="([^"]*)"$', original, re.M) != [digest]
            or re.findall(r'^PKG_URL="([^"]*)"$', original, re.M) not in [[upstream], [mirror]]):
        raise RuntimeError("Unexpected nano source configuration; refusing download override")
    content = original.replace(f'PKG_URL="{upstream}"', f'PKG_URL="{mirror}"')
    metadata = dict(package="nano", version="7.2", archive_sha256=digest,
                    url=mirror, destination=relative,
                    package_file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def host_codegen_fix(repo):
    relative = "config/optimize"
    original = (repo / relative).read_text()
    native = 'HOST_CFLAGS="-march=native -O2 -Wall -pipe -I$TOOLCHAIN/include"'
    portable = 'HOST_CFLAGS="' + HOST_CODEGEN["cflags"] + ' -O2 -Wall -pipe -I$TOOLCHAIN/include"'
    normalized = original.replace(portable, native)
    if (hashlib.sha256(normalized.encode()).hexdigest() != HOST_CODEGEN["upstream_optimize_sha256"]
            or normalized.count(native) != 1):
        raise RuntimeError("Unexpected host optimization config; refusing to overwrite local edits")
    content = normalized.replace(native, portable)
    metadata = dict(HOST_CODEGEN, destination=relative,
                    file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def media_module_install_fix(repo):
    relative = "projects/Amlogic-ce/packages/linux-drivers/amlogic/media_modules-aml/package.mk"
    original = (repo / relative).read_text()
    old = r"""    find $PKG_BUILD/ -name \*.ko -not -path '*/\.*' -exec cp {} $INSTALL/$(get_full_module_dir)/$PKG_NAME \;"""
    new = r"""  (
    cd "$PKG_BUILD" || exit 1
    find . -path '*/.*' -prune -o -type f -name \*.ko -exec cp {} "$INSTALL/$(get_full_module_dir)/$PKG_NAME" \;
  )
  if [ -z "$(find "$INSTALL/$(get_full_module_dir)/$PKG_NAME" -maxdepth 1 -type f -name \*.ko -print -quit)" ]; then
    echo "No media modules were installed" >&2
    return 1
  fi"""
    normalized = original.replace(new, old)
    if (hashlib.sha256(normalized.encode()).hexdigest() != "c6b45a180ceea205066c255f2fabe8329c35eae05baebb2b65054e3583597438"
            or normalized.count(old) != 1):
        raise RuntimeError("Unexpected media module package recipe; refusing local edits")
    content = normalized.replace(old, new)
    metadata = dict(package="media_modules-aml", policy="relative-module-discovery-v1", destination=relative,
                    file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


def uwe_module_install_fix(repo):
    """Keep the pinned CE driver, fixing discovery below a hidden work root."""
    relative = "projects/Amlogic-ce/packages/linux-drivers/amlogic/uwe5631-aml/package.mk"
    original = (repo / relative).read_text()
    old = r"""  find $PKG_BUILD/ -name \*.ko -not -path '*/\.*' \
    -exec cp {} ${INSTALL}/$(get_full_module_dir)/${PKG_NAME} \;"""
    new = r"""  (
    cd "$PKG_BUILD" || exit 1
    find . -path '*/.*' -prune -o -type f -name \*.ko -exec cp {} "$INSTALL/$(get_full_module_dir)/$PKG_NAME" \;
  )
  local module
  for module in uwe5621_bsp_sdio sprdwl_ng sprdbt_tty; do
    if [ ! -s "$INSTALL/$(get_full_module_dir)/$PKG_NAME/$module.ko" ]; then
      echo "Missing Unisoc module: $module.ko" >&2
      return 1
    fi
  done"""
    normalized = original.replace(new, old)
    if (hashlib.sha256(normalized.encode()).hexdigest() != "30fcfca1f15776b3d5fbc89ef1ca23394462233611b36944f7ec87d16ca7daae"
            or normalized.count(old) != 1):
        raise RuntimeError("Unexpected Unisoc package recipe; refusing local edits")
    content = normalized.replace(old, new)
    metadata = dict(package="uwe5631-aml", policy="required-sdio-modules-v1", destination=relative,
                    file_sha256=hashlib.sha256(content.encode()).hexdigest())
    return relative, content, metadata


IMAGE_SCRIPT_SHA256 = "2bbd3ecc28388562360b20eaa86527a91f601eb731d1de59689c688b179d22ee"
PREVIOUS_HWDB_IMAGE_HOOK = ('# E900: precompile final vendor hardware rules before SquashFS assembly.\n'
                   'python3 "${ROOT}/scripts/e900-prebuild-hwdb.py" "${INSTALL}"\n\n')
LANGUAGE_HWDB_IMAGE_HOOK = ('# E900: register the offline language addon before SquashFS assembly.\n'
                  'python3 "${ROOT}/scripts/e900-language-image.py" "${INSTALL}"\n'
                  + PREVIOUS_HWDB_IMAGE_HOOK)
HWDB_IMAGE_HOOK = LANGUAGE_HWDB_IMAGE_HOOK + '# E900 USB image system partition size in MiB.\nSYSTEM_SIZE=2048\n\n'


def image_build_fix(repo, enabled, previous):
    relative = "scripts/image"
    if not enabled and not previous:
        return None
    original = (repo / relative).read_text()
    digest = hashlib.sha256(original.encode()).hexdigest()
    if previous and digest != previous["sha256"]:
        raise RuntimeError("Locally edited image assembly script")
    base = original.replace(HWDB_IMAGE_HOOK, "", 1)
    base = base.replace(LANGUAGE_HWDB_IMAGE_HOOK, "", 1)
    base = base.replace(PREVIOUS_HWDB_IMAGE_HOOK, "", 1)
    if hashlib.sha256(base.encode()).hexdigest() != IMAGE_SCRIPT_SHA256:
        raise RuntimeError("Unknown CoreELEC image assembly script")
    anchor = "# Create squashfs file, default to gzip if no compression configured\n"
    if base.count(anchor) != 1:
        raise RuntimeError("Missing image assembly hook")
    content = base.replace(anchor, HWDB_IMAGE_HOOK + anchor) if enabled else base
    return relative, content, dict(destination=relative, sha256=hashlib.sha256(content.encode()).hexdigest()) if enabled else None


def boot_timing_policy():
    spec = importlib.util.spec_from_file_location("e900_boot_timing_policy", PORT / "scripts/boot-timing-policy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def boot_timing_inputs(profile):
    if profile != "decoder":
        return {}
    return {name: hashlib.sha256((PORT / name).read_bytes()).hexdigest()
            for name in ["scripts/boot-timing-policy.py", "patches/kodi/0001-e900-boot-timing.patch"]}


def image_overlay_files(profile):
    """Managed image overlay and build-only helper; no compiler invalidation."""
    if profile != "decoder":
        return {}
    language_spec = importlib.util.spec_from_file_location("e900_language_image", PORT / "scripts/language-image.py")
    language = importlib.util.module_from_spec(language_spec)
    language_spec.loader.exec_module(language)
    spec = importlib.util.spec_from_file_location("e900_boot_image", PORT / "scripts/e900-osd-rdma-boot.py")
    boot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(boot)
    if (boot.SOURCE_CONTRACT["linux_revision"] != PINS["linux"] or
            boot.SOURCE_CONTRACT["coreelec_revision"] != PINS["coreelec"]):
        raise RuntimeError("Boot recovery requires an audit for the new source pins")
    prefix = "projects/Amlogic-ce/devices/Amlogic-ng/filesystem/"
    files = {
        **language.overlay(PORT),
        "usr/share/kodi/config/e900-hdmi-calibration.json": (PORT / "config/e900-hdmi-calibration.json").read_bytes(),
        "usr/lib/e900-boot/e900-hdmi-calibration.py": (PORT / "scripts/e900-hdmi-calibration.py").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/35-e900-hdmi-calibration.conf": (PORT / "config/35-e900-hdmi-calibration.conf").read_bytes(),
        "usr/share/kodi/config/e900-iptv-simple-default.xml": (PORT / "config/e900-iptv-simple-default.xml").read_bytes(),
        "usr/lib/e900-boot/e900-iptv-default.py": (PORT / "scripts/e900-iptv-default.py").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/45-e900-iptv-default.conf": (PORT / "config/45-e900-iptv-default.conf").read_bytes(),
        "usr/share/kodi/addons/repository.xbmc.org/addon.xml": (PORT / "config/repository.xbmc.org/addon.xml").read_bytes(),
        # build.sh starts from pinned upstream, not this repository's projects/.
        # Explicitly export the backup-derived keymap and its selection rule.
        "usr/lib/e900-boot/e900-boot-mark.sh": (PORT / "scripts/e900-boot-mark.sh").read_bytes(),
        "usr/lib/e900-boot/e900-boot-next.sh": (PORT / "scripts/e900-boot-next.sh").read_bytes(),
        "usr/lib/e900-boot/e900-boot-timing.py": (PORT / "scripts/e900-boot-timing.py").read_bytes(),
        "usr/lib/systemd/system/e900-boot-timing.service": (PORT / "config/e900-boot-timing.service").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/40-e900-boot-timing.conf": (PORT / "config/40-e900-boot-timing.conf").read_bytes(),
        "usr/lib/e900-boot/e900-libmali-overlay-setup.sh": (PORT / "scripts/e900-libmali-overlay-setup.sh").read_bytes(),
        "usr/lib/systemd/system/libmali.service.d/20-e900-libmali-overlay.conf": (PORT / "config/20-e900-libmali-overlay.conf").read_bytes(),
        "usr/lib/e900-boot/e900-hdmi-monitor.py": (PORT / "scripts/e900-hdmi-monitor.py").read_bytes(),
        "usr/lib/systemd/system/kodi-aml-hdmimonitor.service.d/20-e900-hdmi-monitor.conf": (PORT / "config/20-e900-hdmi-monitor.conf").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/46-e900-hdmi-monitor.conf": (PORT / "config/46-e900-hdmi-monitor.conf").read_bytes(),
        "etc/rc_maps.cfg": (PORT / "config/e900-rc_maps.cfg").read_bytes(),
        "usr/lib/udev/rules.d/99-e900-unicom-ble-remote.rules": (PORT / "config/99-e900-unicom-ble-remote.rules").read_bytes(),
        "usr/lib/e900-boot/e900-bt-att-policy.sh": (PORT / "scripts/e900-bt-att-policy.sh").read_bytes(),
        "usr/lib/systemd/system/bluetooth.service.d/30-e900-att-mtu.conf": (PORT / "config/30-e900-att-mtu.conf").read_bytes(),
        "usr/lib/systemd/system/connman.service.d/30-e900-tether-recovery.conf": (PORT / "config/30-e900-tether-recovery.conf").read_bytes(),
        "usr/lib/udev/rc_keymaps/e900v21c.toml": (PORT / "config/e900v21c.toml").read_bytes(),
        "usr/lib/sysctl.d/90-e900-linkdown-routes.conf": (PORT / "config/90-e900-linkdown-routes.conf").read_bytes(),
        "usr/lib/sysctl.d/90-e900-pvr-rtp-buffer.conf": (PORT / "config/90-e900-pvr-rtp-buffer.conf").read_bytes(),
        "usr/lib/tmpfiles.d/e900-pvr-rtp-buffer.conf": (PORT / "config/e900-pvr-rtp-buffer-tmpfiles.conf").read_bytes(),
        "usr/lib/e900-boot/e900-iptv-events.py": (PORT / "scripts/e900-iptv-events.py").read_bytes(),
        "usr/lib/systemd/system/e900-iptv-events.service": (PORT / "config/e900-iptv-events.service").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/47-e900-iptv-events.conf": (PORT / "config/47-e900-iptv-events.conf").read_bytes(),
        "usr/lib/modules-load.d/e900-unisoc.conf": (PORT / "config/e900-unisoc.conf").read_bytes(),
        "usr/lib/e900-boot/e900-wol.sh": (PORT / "scripts/e900-wol.sh").read_bytes(),
        "usr/lib/e900-boot/e900-netconsole-service.py": (PORT / "scripts/e900-netconsole-service.py").read_bytes(),
        "usr/lib/systemd/system/e900-netconsole.service": (PORT / "config/e900-netconsole.service").read_bytes(),
        "usr/lib/systemd/system/e900-wol.service": (PORT / "config/e900-wol.service").read_bytes(),
        "usr/lib/e900-boot/e900-osd-rdma-boot.py": (PORT / "scripts/e900-osd-rdma-boot.py").read_bytes(),
        "usr/lib/e900-boot/source-contract.json": (json.dumps(boot.SOURCE_CONTRACT, indent=2) + "\n").encode(),
        "usr/lib/systemd/system/e900-osd-rdma-image.service": (PORT / "config/e900-osd-rdma-image.service").read_bytes(),
        "usr/lib/systemd/system/kodi-waitonnetwork.service.d/20-e900-fast-boot.conf": (PORT / "config/20-e900-fast-boot.conf").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/30-e900-osd-rdma-image.conf": (PORT / "config/30-e900-osd-rdma-image.conf").read_bytes(),
        "usr/lib/e900-boot/e900-usb-readahead.sh": (PORT / "scripts/e900-usb-readahead.sh").read_bytes(),
        "usr/lib/systemd/system/kodi.service.d/25-e900-usb-readahead.conf": (PORT / "config/25-e900-usb-readahead.conf").read_bytes(),
        "usr/lib/systemd/system/nmbd.service.d/25-e900-samba-parallel-boot.conf": (PORT / "config/25-e900-samba-parallel-boot.conf").read_bytes(),
        "usr/lib/systemd/system/smbd.service.d/25-e900-samba-parallel-boot.conf": (PORT / "config/25-e900-samba-parallel-boot.conf").read_bytes(),
        "usr/lib/systemd/system/systemd-hwdb-update.service.d/20-e900-hwdb-prebuilt.conf": (PORT / "config/20-e900-hwdb-prebuilt.conf").read_bytes(),
    }
    return {**{prefix + name: data for name, data in files.items()},
            "scripts/e900-language-image.py": (PORT / "scripts/language-image.py").read_bytes(),
            "scripts/e900-prebuild-hwdb.py": (PORT / "scripts/prebuild-hwdb.py").read_bytes()}


def image_overlay_metadata(profile):
    return [dict(destination=name, sha256=hashlib.sha256(data).hexdigest())
            for name, data in sorted(image_overlay_files(profile).items())]


def install(repo, profile):
    if profile not in PROFILES:
        raise ValueError("Unknown profile")
    head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    if head != PINS["coreelec"]:
        raise RuntimeError(f"Refusing unpinned checkout: {head}")
    selected = selected_patches(profile)
    image_files = image_overlay_files(profile)
    marker = repo / ".e900-profile.json"
    previous = json.loads(marker.read_text()) if marker.exists() else None
    image_fix = image_build_fix(repo, profile == "decoder", (previous or {}).get("image_builder"))
    timing_fixes = boot_timing_policy().plan(PORT, repo, profile == "decoder", (previous or {}).get("boot_timing"))
    capture_enabled = os.environ.get("E900_VDIN_CAPTURE", "0") == "1"
    capture_fix = capture_config_fix(repo, capture_enabled) if capture_enabled or (previous or {}).get("capture_config") else None
    validate_packages(repo)
    host_path, host_content, host_metadata = host_codegen_fix(repo)
    media_path, media_content, media_metadata = media_module_install_fix(repo)
    uwe_fix = uwe_module_install_fix(repo) if profile == "decoder" else None
    source_fixes = [f for f in [keyutils_download_fix(repo), usbutils_download_fix(repo), connman_download_fix(repo),
                    wireguard_download_fix(repo), wireguard_tools_download_fix(repo),
                    u_boot_tools_download_fix(repo), megatools_download_fix(repo), nano_download_fix(repo)] if f is not None]
    options = PORT / "boards/usb-build.options"
    option_content = options.read_text() if profile == "decoder" else None
    option_destination = repo / ".coreelec/options"
    option_metadata = dict(destination=".coreelec/options", sha256=hashlib.sha256(option_content.encode()).hexdigest()) if option_content else None
    entries = []
    for relative in selected:
        source = PORT / "patches" / relative
        dest_dir = {"linux": LINUX_DIR, "media": MEDIA_DIR, "gpu-aml": GPU_DIR,
                    "wireless": WIRELESS_DIR, "settings": SETTINGS_DIR, "bluez": BLUEZ_DIR,
                    "connman": CONNMAN_DIR, "ffmpeg": FFMPEG_DIR, "kodi": KODI_DIR,
                    "pvr.iptvsimple": IPTVSIMPLE_DIR}[relative.split("/", 1)[0]]
        destination = repo / dest_dir / ("9000-e900-" + source.name)
        entries.append(dict(source=relative, destination=str(destination.relative_to(repo)),
                            sha256=hashlib.sha256(patch_content(relative)).hexdigest()))
    state = dict(profile=profile, pins=PINS, patches=entries,
                 capture_config=capture_fix[2] if capture_fix else None,
                 source_downloads=[entry[2] for entry in source_fixes],
                 package_install_fixes=[media_metadata] + ([uwe_fix[2]] if uwe_fix else []),
                 host_codegen=host_metadata,
                 build_options=option_metadata, board_dtb=BOARD if profile == "decoder" else None,
                 image_files=image_overlay_metadata(profile),
                 image_builder=image_fix[2] if image_fix else None,
                 boot_timing=[f[2] for f in timing_fixes],
                 status="experimental-unvalidated")

    old_host = (previous or {}).get("host_codegen")
    if old_host and hashlib.sha256((repo / host_path).read_bytes()).hexdigest() != old_host["file_sha256"]:
        raise RuntimeError("Locally edited host optimization config; refusing binary cache reuse")
    if any(repo.glob("build.*")) and (previous or {}).get("host_codegen") != host_metadata:
        raise RuntimeError("Incompatible native/unknown host binary cache; use a fresh build tree. "
                           "Source downloads can still be reused.")
    old_options = (previous or {}).get("build_options")
    if option_destination.exists():
        if not old_options or hashlib.sha256(option_destination.read_bytes()).hexdigest() != old_options["sha256"]:
            raise RuntimeError("Unmanaged or locally edited .coreelec/options")
    invalidate = []
    if previous and previous != state and any(repo.glob("build.*")):
        if os.environ.get("E900_INCREMENTAL_REUSE") != "1":
            raise RuntimeError("Patch profile changed after building. Use a fresh build volume "
                               "or explicitly enable checked incremental reuse.")
        invalidate = invalidated_packages(previous, state)
    old_image_files = {entry["destination"]: entry for entry in (previous or {}).get("image_files", [])}
    for name, entry in old_image_files.items():
        dest = repo / name
        if dest.is_symlink() or (dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() != entry["sha256"]):
            raise RuntimeError("Locally edited image overlay: " + name)
    for name in image_files:
        dest = repo / name
        if dest.is_symlink() or (dest.exists() and name not in old_image_files):
            raise RuntimeError("Unmanaged image overlay: " + name)
    # Do not overwrite a user's edits, even in files this script installed before.
    for entry in (previous or {}).get("patches", []):
        dest = repo / entry["destination"]
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() != entry["sha256"]:
            raise RuntimeError(f"Local patch edits found: {dest}")
    for entry in entries:
        dest = repo / entry["destination"]
        if dest.exists() and not previous:
            raise RuntimeError(f"Unmanaged patch already exists: {dest}")
    for entry in (previous or {}).get("patches", []):
        if entry["destination"] not in {e["destination"] for e in entries}:
            (repo / entry["destination"]).unlink(missing_ok=True)
    for entry in entries:
        dest = repo / entry["destination"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(patch_content(entry["source"]))
    for name in old_image_files.keys() - image_files.keys():
        (repo / name).unlink(missing_ok=True)
    for name, data in image_files.items():
        dest = repo / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    if image_fix:
        (repo / image_fix[0]).write_text(image_fix[1])
    for name, data, _ in timing_fixes:
        dest = repo / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(data)
    for source_path, source_content, _ in source_fixes:
        (repo / source_path).write_text(source_content)
    (repo / host_path).write_text(host_content)
    (repo / media_path).write_text(media_content)
    if uwe_fix:
        (repo / uwe_fix[0]).write_text(uwe_fix[1])
    if capture_fix:
        (repo / capture_fix[0]).write_text(capture_fix[1])
    if option_content:
        option_destination.parent.mkdir(exist_ok=True)
        option_destination.write_text(option_content)
    elif old_options:
        option_destination.unlink(missing_ok=True)
    if invalidate:
        pending = repo / ".e900-invalidate.json"
        existing = json.loads(pending.read_text()) if pending.exists() else []
        pending.write_text(json.dumps(sorted(set(existing) | set(invalidate))) + "\n")
        print("Incremental update: rebuild " + ", ".join(invalidate) + "; toolchain preserved")
    marker.write_text(json.dumps(state, indent=2) + "\n")
    print(f"Profile {profile}: {len(entries)} candidate patches installed; board DTB: {state['board_dtb'] or 'none'}.")


if __name__ == "__main__":
    try:
        install(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2])
    except (RuntimeError, ValueError, IndexError) as exc:
        sys.exit(str(exc))
