#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later

if ! compatible=$(tr '\000' '\n' </proc/device-tree/compatible); then
    echo 'libmali: unable to read the board compatible list' >&2
    exit 1
fi

if printf '%s\n' "$compatible" | grep -Fxq 'skyworth,e900v21c'; then
    variant=m450
else
    # Preserve the Amlogic-ng package's fallbacks and precedence.
    case "$compatible" in
        *g12b*) variant=gondul ;;
        *g12a*|*sc2*) variant=dvalin ;;
        *Gxl*) variant=m450 ;;
        *)
            echo 'libmali: no library matches the board compatible list' >&2
            exit 1
            ;;
    esac
fi

library=/usr/lib/libMali.$variant.so
link=/var/lib/libMali.so
if [ ! -f "$library" ] || [ ! -r "$library" ]; then
    echo "libmali: selected library is missing or unreadable: $library" >&2
    exit 1
fi
if [ -d "$link" ] && [ ! -L "$link" ]; then
    echo "libmali: expected a library link, found a directory: $link" >&2
    exit 1
fi
ln -sfn "$library" "$link"
