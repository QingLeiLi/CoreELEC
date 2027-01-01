#!/usr/bin/env bash
# Shared native patch gate for Actions and local commits.
set -euo pipefail

port=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cache="$port/local/test-patches"
export E900_AUDIT_ROOT=${E900_AUDIT_ROOT:-"$cache/fixtures"}
export E900_CE_REFERENCE=${E900_CE_REFERENCE:-"$cache/CoreELEC"}
pin=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["coreelec"])' "$port/pins.json")

case "${1:-}" in
  --prepare)
    python3 "$port/scripts/fetch-test-fixtures.py"
    if [ ! -e "$E900_CE_REFERENCE/.git" ]; then
      mkdir -p "$E900_CE_REFERENCE"
      git -C "$E900_CE_REFERENCE" init --quiet
    fi
    if ! git -C "$E900_CE_REFERENCE" cat-file -e "$pin^{commit}" 2>/dev/null; then
      git -C "$E900_CE_REFERENCE" fetch --depth=1 https://github.com/CoreELEC/CoreELEC.git "$pin"
    fi
    if ! git -C "$E900_CE_REFERENCE" rev-parse --verify HEAD >/dev/null 2>&1; then
      git -C "$E900_CE_REFERENCE" checkout --quiet --detach "$pin"
    fi
    if [ "$(git -C "$E900_CE_REFERENCE" rev-parse HEAD)" != "$pin" ]; then
      echo "Reference checked out at another commit: $E900_CE_REFERENCE" >&2
      exit 1
    fi
    exit 0
    ;;
  --install-hook)
    root=$(git -C "$port" rev-parse --show-toplevel)
    hook_path=$(git -C "$root" config --get core.hooksPath || true)
    if [ -n "$hook_path" ] && [ "$hook_path" != e900-port/hooks ]; then
      echo "An existing hooks directory is configured: $hook_path" >&2
      exit 1
    fi
    if [ -z "$hook_path" ]; then
      for name in pre-commit pre-merge-commit pre-applypatch; do
        existing=$(git -C "$root" rev-parse --git-path "hooks/$name")
        case "$existing" in /*) ;; *) existing="$root/$existing" ;; esac
        if [ -e "$existing" ]; then
          echo "An existing $name hook must be integrated first: $existing" >&2
          exit 1
        fi
      done
    fi
    git -C "$root" config --local core.hooksPath e900-port/hooks
    echo 'Installed the staged patch gate for this checkout.'
    exit 0
    ;;
  '') ;;
  *)
    echo "Usage: bash $0 [--prepare|--install-hook]" >&2
    exit 2
    ;;
esac

if [ ! -d "$E900_AUDIT_ROOT/sources" ] ||
   [ "$(git -C "$E900_CE_REFERENCE" rev-parse HEAD 2>/dev/null || true)" != "$pin" ]; then
  echo 'Pinned test fixtures or reference are missing. Run test-patches.sh --prepare.' >&2
  exit 1
fi

compiler=${E900_TEST_CC:-}
if [ -z "$compiler" ]; then
  if [ -x "$cache/cc" ]; then
    compiler="$cache/cc"
  else
    compiler=$(command -v gcc-12 || command -v cc)
  fi
fi
E900_TEST_CC_REAL=$(command -v "$compiler")
export E900_TEST_CC_REAL
if [ "${E900_TEST_REQUIRE_GCC:-0}" = 1 ]; then
  macros=$("$E900_TEST_CC_REAL" -dM -E -x c /dev/null)
  if ! grep -q '^#define __GNUC__ ' <<<"$macros" ||
     grep -q '^#define __clang__ ' <<<"$macros"; then
    echo 'The commit gate requires GNU GCC. Set E900_TEST_CC to its executable.' >&2
    exit 1
  fi
fi
printf 'Patch gate compiler: %s\n' "$("$E900_TEST_CC_REAL" --version | sed -n '1p')"

work=$(mktemp -d "${TMPDIR:-/tmp}/e900-patch-gate.XXXXXX")
trap 'rm -rf "$work"' EXIT
cat >"$work/cc" <<'CC_WRAPPER'
#!/bin/sh
exec "$E900_TEST_CC_REAL" "$@"
CC_WRAPPER
chmod +x "$work/cc"
export PATH="$work:$PATH:$port/local/tools/aml-native"
export PYTHONDONTWRITEBYTECODE=1

checks=(
  check-board-preflight
  check-cpu-dispatch
  check-local
  check-board-source
  check-di-clock
  check-media-buses
  check-hevc-dmc-isolation
  check-vdec-dmc-wait
  check-hevc-mmu-dma
  check-h264-sao-timeout
  check-h264-sao-map
  check-decoder-mmu-map
  check-hevc-scatter-ownership
  check-hevc-v4l-capture-header
  check-v4l-capture-slot
  check-v4l-capture-publication
  check-v4l-capture-snapshot
  check-v4l-capture-index
  check-av1-picture-rollback
  check-hevc-back-clock
  check-vdec-fence-pool
  check-vdec-disconnect
  check-vdec-irq-owner
  check-hevc-stop-work
  check-hevc-handoff
  check-hevc-field-reservation
  check-hevc-early-fence
  check-vdec-fence-ownership
  check-hevc-field-metadata
  check-decoder-stop-dma
  check-amstream-power-ownership
  check-v4l2-decoder-rollback
  check-v4l2-codec-mm-cleanup
  check-v4l2-stop-order
  check-v4l2-dma-submission
  check-post2
  check-video-pipeline
  check-vd-sram-poweroff
  check-hdmi-handoff-headless
  check-mali-overlay
  check-hdmi-monitor
  check-kodi-multi-info
  check-legacy-csc-routing
  check-all-output-legacy
  check-idle-diagnostics
  check-video-init-order
  check-netconsole
  check-display-stage-hooks
  check-debug-foundation
  check-gen3-rmw-osd
  check-intermediate-pixels
  check-blend-boundary
  check-blend-transition
  check-transition-client
  check-register-transition-client
  check-loopback-pair
  check-di-compare
  check-runtime-sr
  check-video-rdma-watchdog
  check-canvas-allocation
  check-hdr-evidence
  check-submit-tables
  check-submit-client
  check-hdr-recovery
  check-csc-signal-hold
  check-stop-hdr-whitebox
  check-playback-timeline
  check-playback-osd-table
  check-playback-audit
  check-kept-di-scope
  check-playback-session
  check-iptv-events
  check-vd1-call-boundaries
  check-downstream-returns
  check-pixel-preview
  check-toolchain-cache
  check-frame-capture
  check-vdin-capture
  check-media-install
  check-wireless
  check-wireless-major
  check-hci-wait
  check-bt-disconnect-filter
  check-bt-att-mtu
  check-bt-pm-status
  check-bt-rx-batch
  check-chinese-ui
  check-sdio-tuning
  check-sdio-uhs-modes
  check-pm-suspend-result
  check-pm-state-once
  check-pm-timeout
  check-pm-radio-errors
  check-wcn-irq-restore
  check-sdio-driver-lifetime
  check-wifi-tether-recovery
  check-di-legacy
  check-di-irq-onepulse
  check-di-irq-mode
  check-media-capabilities
  check-wowlan-host
  check-hdmi-resume-reset
  check-hdmi-suspend-order
  check-hdmi-preoff
  check-poweroff-wol
  check-emmc-probe
  check-emmc-mpt
  check-emmc-resume
  check-emmc-v3
  check-aml-inputs
  check-emmc-boot-plan
  check-aml-components
  check-internal-installer
  check-osd-boot-recovery
  check-osd-bus-rearm
  check-osd-image-overlay
  check-boot-timing
  check-hwdb-image
  check-build-cache
  check-usb-image
  check-host-policy
)
# Each check uses its own temporary directory. Keep output in manifest order.
jobs=${E900_TEST_JOBS:-4}
case "$jobs" in
  ''|0*|*[!0-9]*) echo 'E900_TEST_JOBS must be a positive integer.' >&2; exit 2 ;;
esac
failed=()
for ((offset=0; offset<${#checks[@]}; offset+=jobs)); do
  pids=()
  for ((i=offset; i<offset+jobs && i<${#checks[@]}; i++)); do
    name=${checks[i]}
    python3 "$port/tests/$name.py" >"$work/$name.log" 2>&1 &
    pids+=("$!")
  done
  for ((i=0; i<${#pids[@]}; i++)); do
    name=${checks[offset+i]}
    if wait "${pids[i]}"; then
      printf 'PASS %s\n' "$name"
    else
      printf '\nFAIL %s\n' "$name" >&2
      cat "$work/$name.log" >&2
      failed+=("$name")
    fi
  done
done
if (("${#failed[@]}" > 0)); then
  printf '\nFailed checks: %s\n' "${failed[*]}" >&2
  exit 1
fi
printf 'Patch gate passed (%s checks).\n' "${#checks[@]}"
