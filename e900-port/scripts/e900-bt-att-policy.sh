#!/bin/sh
# Select the ATT-only workaround by board. Never reduce L2CAP socket MTU.
set -eu
policy_root=${E900_BT_POLICY_ROOT:-}
board_file="$policy_root/proc/device-tree/coreelec-dt-id"
setting="$policy_root/storage/.config/e900-bt-att-mtu23"
output="$policy_root/run/e900-bt-att-policy.env"
value=0
if [ -r "$board_file" ] && [ "$(tr -d '\000' < "$board_file")" = gxlx2_p291_1g_e900v21c ]; then
    value=1
    if [ -f "$setting" ]; then
        case "$(cat "$setting")" in
            0) value=0 ;;
            1) value=1 ;;
            *) echo 'e900-bt: invalid ATT MTU setting; policy disabled' >&2; value=0 ;;
        esac
    fi
fi
umask 022
printf 'E900_BT_ATT_MTU23=%s\n' "$value" > "$output.tmp.$$"
mv "$output.tmp.$$" "$output"
