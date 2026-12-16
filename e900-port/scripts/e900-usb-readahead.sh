#!/bin/sh
# Raise read-ahead for the USB disk holding the running SquashFS image.
flash_device=$(awk '$2 == "/flash" { print $1; exit }' /proc/mounts)
case "$flash_device" in /dev/sd*[0-9]) ;; *) exit 0 ;; esac
partition=$(readlink -f "/sys/class/block/${flash_device##*/}") || exit 0
case "$partition" in /sys/devices/*/usb[0-9]*/*/block/sd*/*) ;; *) exit 0 ;; esac
read_ahead="${partition%/*}/queue/read_ahead_kb"
read -r current < "$read_ahead" || exit 0
case "$current" in ''|*[!0-9]*) exit 0 ;; esac
[ "$current" -lt 512 ] || exit 0
printf '%s\n' 512 > "$read_ahead"
