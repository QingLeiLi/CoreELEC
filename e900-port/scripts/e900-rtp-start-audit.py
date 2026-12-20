#!/usr/bin/env python3
"""Summarize decoder, UDP and Kodi render evidence from RTP startup JSONL."""
import argparse
from bisect import bisect_left
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
from statistics import median

FRAME_COUNT = re.compile(r"frame count\s*:\s*(\d+)")
RENDER = re.compile(
    r"renderPts: (-?[\d.]+) nextFramePts: (-?[\d.]+) -> diff: -?[\d.]+"
    r"\s+render: ([01]) forceNext: ([01])"
)


AUDIO = re.compile(r"OutputPacket: pts:(-?[\d.]+) curr_pts:(-?[\d.]+) clock:(-?[\d.]+)")
RESYNC = re.compile(r"CVideoPlayer(Audio|Video) - CDVDMsg::GENERAL_RESYNC\((-?[\d.]+)")
KODI_THREAD = re.compile(r" T:(\d+)\s")
RTP_EXTRADATA = re.compile(r"RTP stream parameters changed: stream (\d+) extradata (\d+) -> (\d+)")


def startup_phases(lines, begin, candidates):
    """Read native Kodi milestones, preserving unobserved times as null."""
    pending_probes = {}
    probes = []
    demux_changes = []
    extradata_changes = []
    hevc_opens = []

    def elapsed(stamp):
        return round((stamp - begin).total_seconds(), 3)

    for stamp, line in lines:
        thread = KODI_THREAD.search(line)
        if thread is None:
            continue
        thread_id = thread[1]
        if "Open - avformat_find_stream_info starting" in line:
            pending_probes[thread_id] = stamp
        elif "Open - av_find_stream_info finished" in line:
            started = pending_probes.pop(thread_id, None)
            probes.append({
                "start_s": elapsed(started) if started is not None else None,
                "end_s": elapsed(stamp),
                "duration_s": round((stamp - started).total_seconds(), 3)
                if started is not None else None,
            })
        elif "CDVDDemuxFFmpeg::Read() stream change" in line:
            demux_changes.append(elapsed(stamp))
        elif "CAMLCodec::OpenDecoder hints." in line and "hints.codec(173)" in line:
            hevc_opens.append(elapsed(stamp))
        elif match := RTP_EXTRADATA.search(line):
            stream, previous, current = map(int, match.groups())
            extradata_changes.append({"at_s": elapsed(stamp), "stream": stream,
                                      "previous_bytes": previous, "current_bytes": current})

    selected = next((row[0] for row in candidates if row[3] and not row[4]), None)
    return {
        "stream_info_probes": probes,
        "unmatched_probe_starts_s": sorted(map(elapsed, pending_probes.values())),
        "demux_stream_changes_s": demux_changes,
        "rtp_extradata_changes": extradata_changes,
        "hevc_decoder_open_attempts_s": hevc_opens,
        "first_clock_selected_sample_after_decode_sample_s":
            elapsed(selected) if selected is not None else None,
    }


def software_av(render, audio, resyncs, sink_errors):
    """Compare the sink estimate with a clock-selected video candidate."""
    result = {
        "audio_packet_samples": len(audio),
        "alsa_write_errors": sink_errors,
        "resyncs": resyncs,
        "paired_samples": 0,
    }
    if not audio:
        return result

    selections = [row for row in render if row[3] and not row[4]]
    if not selections or not all(resyncs.values()):
        return result

    # Exclude prefill and the first second after picture selection. Log timestamps
    # are only a proximity check; these are separate audio and render threads.
    steady_after = max(selections[0][0], *(rows[0]["time"] for rows in resyncs.values()))
    steady_after += timedelta(seconds=1)
    # A later resync starts a different clock interval.
    steady_until = min((rows[1]["time"] for rows in resyncs.values() if len(rows) > 1),
                       default=datetime.max)
    timestamps = [row[0] for row in audio]
    offsets = []
    for stamp, _, video_pts, _, _ in selections:
        if not steady_after <= stamp < steady_until:
            continue
        position = bisect_left(timestamps, stamp)
        near = audio[max(0, position-1):position+1]
        if not near:
            continue
        audio_stamp, pts = min(near, key=lambda row: abs(row[0]-stamp))
        if steady_after <= audio_stamp < steady_until and abs(audio_stamp-stamp) <= timedelta(milliseconds=25):
            offsets.append(round((pts-video_pts)*1000, 1))

    if offsets:
        result.update(paired_samples=len(offsets),
                      audio_estimate_minus_video_candidate_median_ms=round(median(offsets), 1),
                      audio_estimate_minus_video_candidate_range_ms=[min(offsets),max(offsets)])
    return result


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
    audio = []
    kodi_lines = []
    resyncs = {"audio": [], "video": []}
    sink_errors = 0
    for row in rows:
        if row["kind"] not in ("kodi", "kodi_debug"):
            continue
        line = row["line"]
        stamp = datetime.fromisoformat(line[:23])
        if not begin_time <= stamp <= end_time:
            continue
        kodi_lines.append((stamp, line))
        match = RENDER.search(line)
        if match:
            render.append((stamp, float(match[1]), float(match[2]), match[3] == "1", match[4] == "1"))
        packet = AUDIO.search(line)
        if packet and abs(float(packet[2])) < 1e6:
            audio.append((stamp, float(packet[2])))
        resync = RESYNC.search(line)
        if resync:
            stream = resync[1].lower()
            pts_seconds = float(resync[2])
            if stream == "video":
                pts_seconds /= 1_000_000
            resyncs[stream].append({"time": stamp, "pts_seconds": round(pts_seconds, 6)})
        if "snd_pcm_writei(" in line:
            sink_errors += 1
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
        "startup_phases": startup_phases(kodi_lines, begin_time, candidates),
        "sync_events": sync_branches,
        "software_av": software_av(candidates, sorted(audio), resyncs, sink_errors),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    with args.log.open() as stream:
        rows = [json.loads(line) for line in stream if line.startswith("{")]
    boot = next((r.get("boot") for r in rows if r["kind"] in ("setup", "device")), None)
    result = [report(start, end, subset) for start, end, subset in windows(rows)]
    print(json.dumps({"boot": boot, "runs": result}, indent=2, default=datetime.isoformat))


if __name__ == "__main__":
    main()
