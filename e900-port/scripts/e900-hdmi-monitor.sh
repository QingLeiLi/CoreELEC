#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later

connector=/sys/class/amhdmitx/amhdmitx0
display_mode=/sys/class/display/mode
user_modes=/storage/.kodi/userdata/disp_cap
kodi_start=/run/e900-hdmi-kodi-start
recovery_request=$kodi_start.recovery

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

if [ "${1:-}" = record-kodi-start ]; then
    [ -n "${INVOCATION_ID:-}" ] || exit 1
    startup=waiting
    if snapshot >/dev/null; then
        startup=ready
    fi
    # The restart we requested must not queue another restart if the sink
    # renegotiates while Kodi is coming back up.
    if [ -f "$recovery_request" ]; then
        read -r recovering_invocation < "$recovery_request" || recovering_invocation=
        if [ -n "$recovering_invocation" ] && [ "$recovering_invocation" != "$INVOCATION_ID" ]; then
            rm -f "$recovery_request"
            [ "$startup" != waiting ] || startup=recovery
        fi
    fi
    # Publish both fields together, even if Kodi is restarting on its own.
    printf '%s %s\n' "$INVOCATION_ID" "$startup" > "$kodi_start.tmp" &&
        mv -f "$kodi_start.tmp" "$kodi_start"
    exit $?
fi

invocation=
requested=
previous_hpd=
previous=
stable=0
valid_edid=0
carriage_return=$(printf '\r')
while sleep 1; do
    hpd=
    IFS= read -r hpd 2>/dev/null < "$connector/hpd_state" || :
    hpd=${hpd%"$carriage_return"}
    case "$previous_hpd:$hpd" in
        1:0) echo "e900 HDMI: display disconnected" ;;
        0:1) echo "e900 HDMI: display connected" ;;
    esac
    previous_hpd=$hpd

    [ -r "$kodi_start" ] || continue
    read -r current_invocation startup < "$kodi_start" || continue
    if [ "$current_invocation" != "$invocation" ]; then
        invocation=$current_invocation
        previous=
        stable=0
        valid_edid=0
    fi

    # An ordinary unplug/replug while Kodi was started with a display must not
    # interrupt playback. Recover only the Kodi instance that came up headless.
    [ "$startup" = waiting ] && [ "$invocation" != "$requested" ] || continue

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
        systemctl --quiet is-active kodi.service || continue
        read -r current_invocation startup < "$kodi_start" || continue
        [ "$current_invocation" = "$invocation" ] && [ "$startup" = waiting ] || continue
        requested=$invocation
        if ! printf '%s\n' "$invocation" > "$recovery_request"; then
            echo "e900 HDMI: could not record Kodi recovery request" >&2
            continue
        fi
        echo "e900 HDMI: stable display after headless startup, requesting Kodi recovery"
        if ! systemctl --no-block try-restart kodi.service; then
            rm -f "$recovery_request"
            echo "e900 HDMI: Kodi recovery request failed" >&2
        fi
    fi
done
