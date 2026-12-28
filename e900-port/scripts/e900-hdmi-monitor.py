#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Recreate a headless Kodi window when the Amlogic transmitter reconnects."""
import errno
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import sys
import time

CONNECTOR = Path("/sys/class/amhdmitx/amhdmitx0")
DISPLAY_MODE = Path("/sys/class/display/mode")
USER_MODES = Path("/storage/.kodi/userdata/disp_cap")
KODI_START = Path("/run/e900-hdmi-kodi-start")
RECOVERY_REQUEST = KODI_START.with_suffix(".recovery")
KODI_LOG = Path("/storage/.kodi/temp/kodi.log")
NETLINK_KOBJECT_UEVENT = 15
SETTLE_WINDOW = 30
RECOVERY_LOG_TAIL = 128 * 1024
RECOVERY_STAGE = re.compile(
    rb"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ T:\d+\s+\w+ <general>: "
    rb"(?:Stopping the application\.\.\.|Stopping player|Stopping all|"
    rb"Destroying (?:the application|window system)\.{0,3}|"
    rb"Unloading skin\.{0,3}|Application stopped\.{0,3}|"
    rb"CApplication::CreateGUI - using the aml windowing system|"
    rb"failed to create window surface \(EGL_[A-Z_]+\))$"
)


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def snapshot():
    if read(CONNECTOR / "hpd_state") != "1" or read(CONNECTOR / "ready") != "1":
        return None
    mode = read(DISPLAY_MODE)
    if mode in ("", "null", "invalid", "none", "panel") or mode.startswith("dummy"):
        return None
    for path in (USER_MODES, CONNECTOR / "disp_cap"):
        modes = read(path).replace("*", "")
        if mode not in modes.splitlines():
            continue
        # The independent sysfs reads can straddle another mode or HPD change.
        if (read(DISPLAY_MODE) != mode or read(CONNECTOR / "hpd_state") != "1" or
                read(CONNECTOR / "ready") != "1"):
            return None
        return mode, modes
    return None


def record_start(invocation):
    connector = snapshot()
    state = "ready" if connector else "waiting"
    previous_invocation = read(RECOVERY_REQUEST)
    if previous_invocation and previous_invocation != invocation:
        RECOVERY_REQUEST.unlink(missing_ok=True)
        state = "recovery"
    try:
        log_stat = KODI_LOG.stat()
        previous_log = f"{log_stat.st_dev}:{log_stat.st_ino}"
    except FileNotFoundError:
        previous_log = "absent"
    except OSError:
        previous_log = ""
    temporary = KODI_START.with_suffix(".tmp")
    temporary.write_text(f"{invocation} {state}\n{previous_log}\n")
    temporary.replace(KODI_START)
    if state == "recovery":
        mode = connector[0] if connector else "unavailable"
        print(f"e900 HDMI: replacement-start invocation={invocation} "
              f"previous_invocation={previous_invocation} usable_mode={mode} "
              f"boottime={time.clock_gettime(time.CLOCK_BOOTTIME):.3f}", flush=True)


def record_stop(invocation, result):
    header, _, previous_log = read(KODI_START).partition("\n")
    fields = header.split()
    if len(fields) != 2 or fields[0] != invocation:
        return
    if read(RECOVERY_REQUEST) == invocation:
        phase = "headless-stop"
    elif fields[1] == "recovery" and result != "success":
        phase = "replacement-failure"
    else:
        return

    # ExecStopPost runs before the next Kodi process can rotate this log.
    print(f"e900 HDMI: {phase} invocation={invocation} result={result} "
          f"boottime={time.clock_gettime(time.CLOCK_BOOTTIME):.3f}", flush=True)
    try:
        with KODI_LOG.open("rb") as log:
            stat = os.fstat(log.fileno())
            # Kodi renames the previous log before creating its own sink.
            if previous_log == f"{stat.st_dev}:{stat.st_ino}":
                print("e900 HDMI: recovery Kodi log is the same file as before invocation", flush=True)
                return
            if not previous_log and stat.st_mtime_ns < KODI_START.stat().st_mtime_ns:
                print("e900 HDMI: recovery Kodi log predates invocation", flush=True)
                return
            log.seek(max(0, stat.st_size - RECOVERY_LOG_TAIL))
            tail = log.read(RECOVERY_LOG_TAIL)
    except OSError as error:
        print(f"e900 HDMI: recovery Kodi log unavailable (errno={error.errno})", flush=True)
        return

    stages = [line for line in tail.splitlines() if RECOVERY_STAGE.fullmatch(line)]
    if not stages:
        print("e900 HDMI: no shutdown or EGL milestones in Kodi log tail", flush=True)
    for line in stages[-24:]:
        print("e900 HDMI: " + line.decode("ascii"), flush=True)


def waiting_invocation():
    fields = read(KODI_START).partition("\n")[0].split()
    if len(fields) == 2 and fields[1] == "waiting" and read(RECOVERY_REQUEST) != fields[0]:
        return fields[0]
    return None


def hpd_event(packet, sender):
    """Accept only HPD change notifications emitted by the kernel transmitter."""
    if sender[0] != 0:
        return None
    header, *fields = packet.split(b"\0")
    if (header != b"change@/devices/virtual/amhdmitx/amhdmitx0" or
            b"SUBSYSTEM=amhdmitx" not in fields):
        return None
    for value in (b"0", b"1"):
        if b"hdmitx_hpd=" + value in fields:
            return value == b"1"
    return None


def receive_event(sock, timeout):
    if not select.select([sock], [], [], timeout)[0]:
        return None
    try:
        packet, sender = sock.recvfrom(8192)
    except OSError as error:
        if error.errno != errno.ENOBUFS:
            raise
        # If the queue overflowed, reconcile with the connector's current state.
        print("e900 HDMI: missed uevents, resynchronized HPD", file=sys.stderr)
        return read(CONNECTOR / "hpd_state") == "1"
    event = hpd_event(packet, sender)
    if event is not None:
        print(f"e900 HDMI: HPD={int(event)}", flush=True)
    return event


def request_recovery(invocation):
    status = subprocess.run(["systemctl", "--quiet", "is-active", "kodi.service"])
    if status.returncode or waiting_invocation() != invocation:
        return False
    RECOVERY_REQUEST.write_text(invocation + "\n")
    print(f"e900 HDMI: stable display after headless startup, requesting Kodi recovery "
          f"invocation={invocation} boottime={time.clock_gettime(time.CLOCK_BOOTTIME):.3f}", flush=True)
    status = subprocess.run(["systemctl", "--no-block", "try-restart", "kodi.service"])
    if status.returncode:
        RECOVERY_REQUEST.unlink(missing_ok=True)
        print("e900 HDMI: Kodi recovery request failed", file=sys.stderr)
    return True


def monitor(receive, clock=time.monotonic):
    # The caller subscribes before this read so an insertion between Kodi start
    # and subscription is covered without waiting for a second physical edge.
    event = read(CONNECTOR / "hpd_state") == "1"
    next_check = None
    while True:
        now = clock()
        if event is not None:
            invocation = waiting_invocation() if event else None
            next_check = now + 1 if invocation else None
            deadline = now + SETTLE_WINDOW
            previous = None
            stable = valid_edid = 0

        if next_check is not None and now >= next_check:
            if now >= deadline or waiting_invocation() != invocation:
                next_check = None
            else:
                next_check = now + 1
                current = snapshot()
                if current is None or current != previous:
                    stable = valid_edid = 0
                previous = current
                if current is not None:
                    stable += 1
                    valid_edid = valid_edid + 1 if read(CONNECTOR / "edid_parsing") == "ok" else 0
                    if (valid_edid >= 3 or stable >= 9) and request_recovery(invocation):
                        next_check = None

        timeout = None if next_check is None else max(0, next_check - clock())
        event = receive(timeout)


def main():
    if sys.argv[1:] == ["record-kodi-start"]:
        record_start(os.environ["INVOCATION_ID"])
        return
    if sys.argv[1:] == ["record-kodi-stop"]:
        record_stop(os.environ["INVOCATION_ID"], os.environ.get("SERVICE_RESULT", "unknown"))
        return
    with socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, NETLINK_KOBJECT_UEVENT) as sock:
        sock.bind((0, 1))
        monitor(lambda timeout: receive_event(sock, timeout))


if __name__ == "__main__":
    main()
