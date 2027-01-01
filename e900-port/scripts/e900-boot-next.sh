#!/bin/sh
# Set one request for a compatible E900 internal boot environment.
set -eu

case "${1-}:$#" in
    sd:1|usb:1|emmc:1|default:1) target=$1 ;;
    *) printf 'Usage: sh %s {sd|usb|emmc|default}\n' "$0" >&2; exit 2 ;;
esac

if ! tr '\000' '\n' </proc/device-tree/compatible | grep -Fxq 'skyworth,e900v21c'; then
    printf 'E900V21C device tree is required.\n' >&2
    exit 1
fi
if [ ! -b /dev/env ]; then
    printf 'This system exposes no internal E900 boot environment.\n' >&2
    exit 1
fi

umask 077
config=$(mktemp /run/e900-boot-next.XXXXXX)
trap 'rm -f "$config"' EXIT
printf '/dev/env 0x0000 0x10000\n' >"$config"

bootcmd=$(fw_printenv -c "$config" -n bootcmd)
if [ "$bootcmd" != 'run e900_boot_dispatch; run storeboot' ]; then
    printf 'The installed E900 boot environment must support one-time selection.\n' >&2
    exit 1
fi
setting=$(fw_printenv -c "$config" -n e900_boot_once 2>/dev/null || true)
if [ "$target" = default ]; then
    if [ -n "$setting" ]; then
        fw_setenv -c "$config" e900_boot_once
    fi
    test -z "$(fw_printenv -c "$config" -n e900_boot_once 2>/dev/null || true)"
elif [ "$setting" != "$target" ]; then
    fw_setenv -c "$config" e900_boot_once "$target"
    test "$(fw_printenv -c "$config" -n e900_boot_once)" = "$target"
fi
printf 'Next boot: %s\n' "$target"
