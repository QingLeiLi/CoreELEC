#!/bin/sh
# Run on the E900 while the local interlaced sample is already playing.
set -eu

params=/sys/module/di/parameters
regs=/sys/kernel/debug/di/dumpreg
canvas=/sys/class/amcanvas/canvas_pool_map
states=/sys/class/amcanvas/canvas_pool_states
decoder=/sys/class/vdec/vdec_status
for path in "$params/post_blend" "$params/debug_blend_mode" "$params/bypass_all" \
    "$params/e900_di_legacy" "$regs" "$canvas" "$states" "$decoder"; do
    if [ ! -r "$path" ]; then
        echo "DI snapshot source unavailable: $path" >&2
        exit 1
    fi
done

case "$(cat "$params/e900_di_legacy"):$(cat "$params/bypass_all"):$(cat "$params/post_blend")" in
    Y:0:3|Y:0:4|Y:0:5) ;;
    *) echo 'Collect only during active legacy DI weave, EI or normal blending.' >&2; exit 1 ;;
esac

decoder_before=$(cat "$decoder")
if ! printf '%s\n' "$decoder_before" | grep -q 'ammvdec_h264'; then
    echo 'Collect only during local H.264 playback through amcodec.' >&2
    exit 1
fi

printf 'BOOT %s\n' "$(cat /proc/sys/kernel/random/boot_id)"
printf 'HDMI %s\n' "$(cat /sys/class/display/mode)"
for name in di_pre_rdma_enable mcpre_en pulldown_enable; do
    if [ -r "$params/$name" ]; then
        printf '%s=%s\n' "$name" "$(cat "$params/$name")"
    fi
done
printf 'DECODER BEFORE\n%s\n' "$decoder_before"

sample_registers() {
    printf 'REGISTERS %s %s\n' "$1" "$(cut -d' ' -f1 /proc/uptime)"
    printf 'debug_blend_mode=%s post_blend=%s\n' \
        "$(cat "$params/debug_blend_mode")" "$(cat "$params/post_blend")"
    # Capture one dump before filtering it.
    # Kernel RDMA_RD may return staged pre values. Entries are not atomic.
    register_dump=$(cat "$regs")
    printf '%s\n' "$register_dump" | awk '
        {
            while (match($0, /\[0x[[:xdigit:]]+\]\[0x[[:xdigit:]]+\]=0x[[:xdigit:]]+/)) {
                entry = substr($0, RSTART, RLENGTH)
                $0 = substr($0, RSTART + RLENGTH)
                sub(/^\[0x[[:xdigit:]]+\]/, "", entry)
                # Include DI arbitration/clock, blend regions and FIFO depth.
                if (entry ~ /^\[0x(170[0-3df]|171[0-9]|17b3|17c[0-5b-d]|17d8|17e[589ab]|17f2|1a5[0134]|1a63|201[0-3a]|2022)\]=/)
                    print entry
            }
        }
    ' | sort -u
}

sample_registers before
printf 'CANVAS START %s\n' "$(cut -d' ' -f1 /proc/uptime)"
cat "$states"
# The driver paginates cyclically, at up to 64 entries per read.
# Sixteen reads leave margin for short pages on a 256-entry E900 pool.
for page in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do
    printf 'CANVAS PAGE %s\n' "$page"
    cat "$canvas"
done
printf 'CANVAS END %s\n' "$(cut -d' ' -f1 /proc/uptime)"
cat "$states"
sample_registers after
printf 'DECODER AFTER\n'
cat "$decoder"
