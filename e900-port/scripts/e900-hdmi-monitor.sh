#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later

connector=/sys/class/amhdmitx/amhdmitx0
display_mode=/sys/class/display/mode
user_modes=/storage/.kodi/userdata/disp_cap

value() {
    tr -d '\r' 2>/dev/null < "$1"
}

snapshot() {
    [ "$(value "$connector/hpd_state")" = 1 ] || return 1
    [ "$(value "$connector/ready")" = 1 ] || return 1
    mode=$(value "$display_mode") || return 1
    case "$mode" in
        ''|null|invalid|none|dummy*|panel) return 1 ;;
    esac

    for path in "$user_modes" "$connector/disp_cap"; do
        modes=$(tr -d '\r*' 2>/dev/null < "$path") || continue
        printf '%s\n' "$modes" | grep -Fqx -- "$mode" || continue
        # Recheck the mode and link after reading the independent sysfs files.
        [ "$mode" = "$(value "$display_mode")" ] || return 1
        [ "$(value "$connector/hpd_state")" = 1 ] || return 1
        [ "$(value "$connector/ready")" = 1 ] || return 1
        printf '%s\n' "$mode" "$modes"
        return 0
    done
    return 1
}

# The monitor is one-shot. If Kodi already started with a usable link,
# leave normal in-session hotplug to Kodi and the HDMI driver.
snapshot >/dev/null && exit 0

previous=
stable=0
valid_edid=0
while sleep 1; do
    if ! current=$(snapshot); then
        previous=
        stable=0
        valid_edid=0
        continue
    fi

    if [ "$current" != "$previous" ]; then
        previous=$current
        stable=0
        valid_edid=0
    fi
    stable=$((stable + 1))
    if [ "$(value "$connector/edid_parsing")" = ok ]; then
        valid_edid=$((valid_edid + 1))
    else
        valid_edid=0
    fi

    # Some older sinks rely on fallback modes. Give EDID more time to
    # settle in that case, while still requiring a usable current mode.
    if [ "$valid_edid" -ge 3 ] || [ "$stable" -ge 9 ]; then
        echo "e900 HDMI: stable display mode, restarting Kodi once"
        exec systemctl --no-block restart kodi.service
    fi
done
