#!/bin/sh
# One bounded software milestone. Logging failure never fails a service.
case " $(cat /proc/cmdline) " in *" e900_boot_timing=0 "*) exit 0;; esac
read -r up idle < /proc/uptime || exit 0
printf '<6>e900-boot: stage=%s uptime=%s rc=0\n' "$1" "$up" > /dev/kmsg 2>/dev/null || :
exit 0
