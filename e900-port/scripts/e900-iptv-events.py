#!/usr/bin/env python3
"""Record bounded IPTV anomaly summaries using existing read-only counters."""
from collections import deque
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time

PROC = Path("/proc")
DECODER = Path("/sys/class/vdec/vdec_status")
HEVC_PARAMETERS = Path("/sys/module/amvdec_h265/parameters")
HEVC_COUNTERS = ("run_count", "input_empty", "not_run_ready",
                 "decode_frame_count", "display_frame_count")
KODI_LOG = Path("/storage/.kodi/temp/kodi.log")
DISPLAY_MODE = Path("/sys/class/display/mode")
HDMI = Path("/sys/class/amhdmitx/amhdmitx0")
LOG_EVENTS = (
    ("rtp_gap", re.compile(r"RTP: missed (\d+) packets", re.I)),
    ("ts_continuity", re.compile(r"Continuity check failed", re.I)),
    ("player_rebuffer", re.compile(r"Stream stalled|rebuffering", re.I)),
    ("player_output_stall", re.compile(r"Output stalled", re.I)),
    ("renderer_config_failed", re.compile(r"OutputPicture - failed to configure renderer")),
    ("decoder_reset", re.compile(r"CAMLCodec::Reset", re.I)),
    ("decoder_frame_timeout", re.compile(r"CAMLCodec::GetPicture: time elapsed since last frame")),
)
AV_QUEUE = re.compile(r"Audio:\s*(\d+)\s*-\s*Video:\s*(\d+)")
UDP_BUFFER = re.compile(r"E900 UDP receive buffer inode=(\d+) port=(\d+) requested=(\d+) actual=(\d+)")
DECODER_FIELDS = ("frame count", "drop count", "fra err count", "hw err count")
LOG_READ_LIMIT = 128 * 1024
REPORT_INTERVAL = 5
REPORT_CONTEXT = 12


def display_state():
    result = {}
    for key, path in (("mode", DISPLAY_MODE), ("hpd", HDMI / "hpd_state"),
                      ("ready", HDMI / "ready")):
        try:
            result[key] = path.read_text().strip()
        except OSError:
            result[key] = None
    return result


def kodi_sockets(process):
    inodes = set()
    for fd in (process / "fd").iterdir():
        try:
            target = fd.readlink().as_posix()
        except FileNotFoundError:
            continue
        if target.startswith("socket:["):
            inodes.add(target[8:-1])
    sockets = {}
    for table in ("udp", "udp6"):
        try:
            rows = (PROC / "net" / table).read_text().splitlines()[1:]
        except FileNotFoundError:
            continue
        for row in rows:
            fields = row.split()
            if len(fields) < 13 or fields[9] not in inodes:
                continue
            sockets[fields[9]] = {
                "port": int(fields[1].rsplit(":", 1)[1], 16),
                "queue_bytes": int(fields[4].split(":")[1], 16),
                "drops": int(fields[12]),
            }
    return sockets


def decoder_counters(text):
    instances = {}
    for block in re.split(r"(?m)^\s*device name\s*:\s*", text)[1:]:
        device, _, counters = block.partition("\n")
        fields = dict(re.findall(r"(?m)^[ \t]*([^:\n]+?)\s*:\s*(\d+)\b", counters))
        if all(key in fields for key in DECODER_FIELDS):
            instances[device.strip()] = {
                key: int(fields[key]) for key in (*DECODER_FIELDS, "frame width", "frame height")
                if key in fields}
    return instances


def hevc_module_counters(parameters):
    counters = {}
    for name in HEVC_COUNTERS:
        try:
            values = tuple(map(int, (parameters / name).read_text().strip().split(",")))
        except (OSError, ValueError):
            continue
        counters[name] = values
    return counters


class LogCursor:
    def __init__(self):
        self.identity = None
        self.offset = 0
        self.partial = b""

    def read(self, process):
        with KODI_LOG.open("rb") as source:
            stat = os.fstat(source.fileno())
            identity = (stat.st_dev, stat.st_ino)
            initial = self.identity is None
            if self.identity != identity or stat.st_size < self.offset:
                # The first socket can be open and logged before the first
                # poll. Recover its buffer line only from a log Kodi owns.
                for fd in (process / "fd").iterdir():
                    try:
                        opened = fd.stat()
                    except FileNotFoundError:
                        continue
                    if (opened.st_dev, opened.st_ino) == identity:
                        break
                else:
                    return {}, None, {}
                self.identity = identity
                self.offset = 0
                self.partial = b""
            skipped = max(0, stat.st_size - self.offset - LOG_READ_LIMIT)
            if skipped:
                self.offset += skipped
                self.partial = b""
            source.seek(self.offset)
            chunk = source.read(LOG_READ_LIMIT)
            self.offset = source.tell()
        lines = (self.partial + chunk).split(b"\n")
        self.partial = lines.pop()[-1024:]
        counts, av_queue, buffers = {}, None, {}
        for line in lines:
            message = line.decode(errors="replace")
            buffer = UDP_BUFFER.search(message)
            if buffer and buffer[1] != "0":
                buffers[buffer[1]] = dict(port=int(buffer[2]), requested=int(buffer[3]), actual=int(buffer[4]))
            if initial:
                continue
            for label, pattern in LOG_EVENTS:
                match = pattern.search(message)
                if match:
                    counts[label] = counts.get(label, 0) + (int(match[1]) if match.groups() else 1)
                    queue = AV_QUEUE.search(message) if label == "player_rebuffer" else None
                    if queue:
                        av_queue = dict(audio=int(queue[1]), video=int(queue[2]))
                    break
        if skipped:
            counts["kodi_log_bytes_skipped"] = skipped
        return counts, av_queue, buffers


class Events:
    def __init__(self):
        self.sockets = {}
        self.decoders = {}
        self.frame_progress = {}
        self.stalled = set()
        self.pending = {}
        self.queue_peaks = {}
        self.window_start = None
        self.display = None
        self.buffers = {}
        self.unmatched_buffers = {}
        self.window_buffers = {}

    def sample(self, now, sockets, decoders, logs, av_queue=None, display=None, buffers=None):
        stamp = round(now, 3)
        # A log line can precede the first /proc observation. Keep it for one
        # reporting interval, or discard it once that inode is observed.
        pending_buffers = {inode: (seen, info) for inode, (seen, info) in self.unmatched_buffers.items()
                           if now - seen < REPORT_INTERVAL}
        pending_buffers.update({inode: (now, info) for inode, info in (buffers or {}).items()})
        candidates = {**self.buffers, **{inode: info for inode, (_, info) in pending_buffers.items()}}
        self.buffers = {inode: info for inode, info in candidates.items()
                        if inode in sockets and info["port"] == sockets[inode]["port"]}
        self.unmatched_buffers = {inode: item for inode, item in pending_buffers.items()
                                  if inode not in sockets}
        self.window_buffers.update(self.buffers)
        decoders = decoders or {}
        logs = logs or {}
        if self.window_start is None:
            self.window_start = now
        if self.display is not None and display is not None and display != self.display:
            self.pending.setdefault("display_changes", []).append(
                dict(boottime=stamp, before=self.display, after=display))
        self.display = display
        for inode, values in sockets.items():
            previous = self.sockets.get(inode)
            if previous is None and values["drops"]:
                self.pending.setdefault("drops_already_present", {})[inode] = {
                    "port": values["port"], "count": values["drops"], "first_observed": stamp}
            elif previous is not None and values["drops"] > previous["drops"]:
                entry = self.pending.setdefault("udp_drops", {}).setdefault(
                    inode, {"port": values["port"], "count": 0, "first_observed": stamp})
                entry["count"] += values["drops"] - previous["drops"]
            self.queue_peaks[inode] = max(self.queue_peaks.get(inode, 0), values["queue_bytes"])

        continuous_udp = any(inode in self.sockets and values["port"] == self.sockets[inode]["port"]
                             for inode, values in sockets.items())
        if not continuous_udp:
            self.frame_progress = dict.fromkeys(decoders, now)
            self.stalled.clear()
        for name, values in decoders.items():
            previous = self.decoders.get(name)
            if previous is None or any(values[key] < previous[key] for key in DECODER_FIELDS):
                self.frame_progress[name] = now
                self.stalled.discard(name)
                continue
            for key in DECODER_FIELDS[1:]:
                delta = values[key] - previous[key]
                if delta:
                    fields = self.pending.setdefault("decoder_errors", {}).setdefault(name, {})
                    fields[key] = fields.get(key, 0) + delta
            if values["frame count"] != previous["frame count"]:
                self.frame_progress[name] = now
                if name in self.stalled:
                    self.stalled.remove(name)
                    self.pending.setdefault("decoder_resumed", {})[name] = now
            elif continuous_udp and name not in self.stalled:
                gap = now - self.frame_progress[name]
                if gap >= 2:
                    self.stalled.add(name)
                    self.pending.setdefault("decoder_no_progress_seconds", {})[name] = round(gap, 3)

        self.stalled.intersection_update(decoders)
        self.frame_progress = {name: self.frame_progress[name] for name in decoders}
        self.sockets, self.decoders = sockets, decoders
        for label, count in logs.items():
            counters = self.pending.setdefault("kodi_events", {})
            counters[label] = counters.get(label, 0) + count
        if av_queue is not None:
            self.pending["last_rebuffer_queue"] = av_queue

        if now - self.window_start < REPORT_INTERVAL:
            return None
        # Keep a measured 50% headroom violation even if no UDP drops or
        # playback errors occurred. A requested buffer size is not capacity.
        pressure = [inode for inode, info in self.window_buffers.items()
                    if 0 < info['actual'] <= 2 * self.queue_peaks[inode]]
        if pressure:
            self.pending['udp_queue_at_least_half_capacity'] = pressure
        report = None
        if self.pending:
            report = dict(from_boottime=round(self.window_start, 3), to_boottime=round(now, 3),
                          queue_peak_bytes=self.queue_peaks,
                          receive_buffer=self.window_buffers, **self.pending)
        self.window_start = now
        self.pending, self.queue_peaks, self.window_buffers = {}, {}, {}
        return report


def main():
    cursor = LogCursor()
    events = Events()
    boot = (PROC / "sys/kernel/random/boot_id").read_text().strip()
    identity = None
    history = deque(maxlen=REPORT_CONTEXT)
    visual_markers = deque(maxlen=1)

    def mark_visual_event(_signum, _frame):
        visual_markers.append(time.clock_gettime(time.CLOCK_BOOTTIME))

    signal.signal(signal.SIGUSR1, mark_visual_event)
    while True:
        sockets = logs = av_queue = buffers = decoders = hevc = None
        try:
            pid, = subprocess.check_output(["pidof", "kodi.bin"], text=True,
                                           stderr=subprocess.DEVNULL).split()
            process = PROC / pid
            current = (pid, (process / "stat").read_text().rsplit(")", 1)[1].split()[19])
            if identity != current:
                identity = current
                events, cursor = Events(), LogCursor()
            sockets = kodi_sockets(process)
            if sockets or events.sockets or visual_markers:
                # A rotating log or unavailable decoder must not suppress HDMI
                # evidence or consume the prior samples for this Kodi process.
                try:
                    logs, av_queue, buffers = cursor.read(process)
                except OSError:
                    pass
                try:
                    decoders = decoder_counters(DECODER.read_text())
                except OSError:
                    pass
                if decoders and any(name.startswith(("amvdec_h265", "ammvdec_h265"))
                                    for name in decoders):
                    begin = time.clock_gettime(time.CLOCK_BOOTTIME)
                    counters = hevc_module_counters(HEVC_PARAMETERS)
                    if counters:
                        hevc = dict(from_boottime=round(begin, 3),
                                    to_boottime=round(time.clock_gettime(time.CLOCK_BOOTTIME), 3),
                                    counters=counters)
        except (OSError, ValueError, subprocess.CalledProcessError):
            identity = None
        now = time.clock_gettime(time.CLOCK_BOOTTIME)
        display = display_state()
        report = None
        pid, start_ticks = identity or (None, None)
        if identity is not None:
            report = events.sample(now, sockets, decoders, logs, av_queue, display, buffers)
        history.append(dict(boottime=round(now, 3), kodi_pid=pid, process_start_ticks=start_ticks,
                            sockets=sockets, decoders=decoders, display=display, kodi_events=logs,
                            hevc=hevc,
                            receive_buffer=events.buffers if identity is not None else None))
        if report:
            video_events = report.get("kodi_events", {})
            if "decoder_no_progress_seconds" in report or any(
                name in video_events for name in
                ("decoder_frame_timeout", "renderer_config_failed", "player_output_stall")
            ):
                samples = [dict(decoders=row["decoders"], **row["hevc"]) for row in history
                           if row["hevc"] and (row["kodi_pid"], row["process_start_ticks"]) == identity]
                if samples:
                    report["hevc_progress_samples"] = samples
            print("E900 IPTV " + json.dumps(dict(boot=boot, kodi_pid=pid,
                  process_start_ticks=start_ticks, **report)), flush=True)
        if visual_markers:
            marker = visual_markers.popleft()
            print("E900 IPTV " + json.dumps(dict(boot=boot, kodi_pid=pid,
                  process_start_ticks=start_ticks, visual_report_boottime=round(marker, 3),
                  context=list(history))), flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
