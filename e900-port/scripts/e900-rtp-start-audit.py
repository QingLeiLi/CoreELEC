#!/usr/bin/env python3
"""Summarize decoder, UDP and Kodi render evidence from RTP startup JSONL."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re

FRAME_COUNT = re.compile(r"frame count\s*:\s*(\d+)")
RENDER = re.compile(
    r"renderPts: (-?[\d.]+) nextFramePts: (-?[\d.]+) -> diff: -?[\d.]+"
    r"\s+render: ([01]) forceNext: ([01])"
)


def windows(rows):
    starts = [row for row in rows if row["kind"] == "start"]
    if starts:
        for start in starts:
            run = start["run"]
            subset = [row for row in rows if row.get("run") == run]
            end = next(row for row in subset if row["kind"] == "summary")
            yield start, end, subset
    else:
        start = next(row for row in rows if row["kind"] == "open" and row["result"] == "OK")
        end = next(row for row in rows if row["kind"] == "verified_channel")
        yield start, end, rows


def read_frames(row):
    if row["kind"] == "sample" and row.get("hevc"):
        return row["frames"]
    if row["kind"] == "flow_sample" and "amvdec_h265" in row.get("decoder", ""):
        count = FRAME_COUNT.search(row["decoder"])
        return int(count[1]) if count else None
    return None


def report(start, end, rows):
    begin_ns = start["monotonic_ns"]
    end_ns = end["monotonic_ns"]
    begin_time = datetime.fromisoformat(start["time"])
    end_time = begin_time + timedelta(microseconds=(end_ns - begin_ns) / 1000)
    udp = []
    frames = []
    socket_drops = {}
    max_queue = 0
    for row in rows:
        stamp = row.get("monotonic_ns")
        if stamp is None or not begin_ns <= stamp <= end_ns:
            continue
        count = read_frames(row)
        if count is not None and count > 0:
            frames.append(((stamp - begin_ns) / 1e9, count))
        if row["kind"] == "sample":
            udp.append(row["udp"])
            sockets = [(inode, *stats) for inode, stats in row["sockets"].items()]
        elif row["kind"] == "udp_socket":
            udp.append(row["errors"])
            sockets = [(item["inode"], item["rx_queue"], item["drops"]) for item in row["sockets"]]
        else:
            continue
        for inode, queue, drops in sockets:
            socket_drops[inode] = max(socket_drops.get(inode, 0), drops)
            max_queue = max(max_queue, queue)

    if "udp_before" in start:
        udp.insert(0, start["udp_before"])
    if "udp_before" in start and "udp_delta" in end:
        udp.append(start["udp_before"] + end["udp_delta"])
    sampled_udp_delta = udp[-1] - udp[0] if len(udp) > 1 else None
    udp_decreased = any(a > b for a, b in zip(udp, udp[1:]))
    udp_zero = sampled_udp_delta == 0 and bool(socket_drops) and not any(socket_drops.values())
    if udp_decreased:
        udp_zero = False

    render = []
    sync_branches = []
    for row in rows:
        if row["kind"] not in ("kodi", "kodi_debug"):
            continue
        line = row["line"]
        stamp = datetime.fromisoformat(line[:23])
        if not begin_time <= stamp <= end_time:
            continue
        match = RENDER.search(line)
        if match:
            render.append((stamp, float(match[1]), float(match[2]), match[3] == "1", match[4] == "1"))
        if "VideoPlayer::Sync - Video - Waiting" in line:
            sync_branches.append({"time": stamp.isoformat(), "type": "video_waiting_on_existing_clock"})
        elif "VideoPlayer::Sync - Video - pts:" in line:
            sync_branches.append({"time": stamp.isoformat(), "type": "video_joint_sync"})

    # Ignore the outgoing channel's still-active renderer until HEVC produces a frame.
    # A decoder sample trails the actual event by up to one sampling interval.
    crossing = next((i for i, (_, count) in enumerate(frames) if count > 8), len(frames))
    if frames:
        first_decode = begin_time + timedelta(seconds=frames[0][0])
        before_first = frames[:crossing]
        candidates = [row for row in render if row[0] >= first_decode]
    else:
        before_first, candidates = [], []

    first_wait = next((row for row in candidates if not row[3] and not row[4]), None)
    released = None
    if first_wait is not None:
        released = next((row for row in candidates
                         if row[0] > first_wait[0] and row[3] and not row[4]), None)
    queue_wait = None
    if first_wait:
        queue_wait = {
            "queued_minus_clock_s": round(first_wait[2] - first_wait[1], 3),
            "until_next_clock_selected_sample_s": (
                round((released[0] - first_wait[0]).total_seconds(), 3) if released else None
            ),
        }

    return {
        "run": start.get("run", start.get("attempt")),
        "startup_gate": start.get("gate"),
        "udp_sampled_delta": sampled_udp_delta,
        "udp_counter_decreased": udp_decreased,
        "sampled_sockets": len(socket_drops),
        "sampled_socket_drops_max": max(socket_drops.values(), default=None),
        "max_sampled_socket_queue_bytes": max_queue if socket_drops else None,
        "zero_udp_in_samples": udp_zero,
        "first_decoded_sample_s": round(frames[0][0], 3) if frames else None,
        "last_sample_at_or_below_eight_s": round(before_first[-1][0], 3) if before_first else None,
        "first_sample_above_eight_s": round(frames[crossing][0], 3) if crossing < len(frames) else None,
        "decoded_counter_decreases": sum(a[1] > b[1] for a, b in zip(frames, frames[1:])),
        "render_samples_after_first_decode_sample": len(candidates),
        "queue_wait": queue_wait,
        "sync_events": sync_branches,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    with args.log.open() as stream:
        rows = [json.loads(line) for line in stream if line.startswith("{")]
    boot = next((r.get("boot") for r in rows if r["kind"] in ("setup", "device")), None)
    result = [report(start, end, subset) for start, end, subset in windows(rows)]
    print(json.dumps({"boot": boot, "runs": result}, indent=2))


if __name__ == "__main__":
    main()
