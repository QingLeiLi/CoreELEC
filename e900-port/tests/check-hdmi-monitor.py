#!/usr/bin/env python3
"""Exercise the installed HDMI monitor with kernel events and a virtual clock."""
import importlib.util
from pathlib import Path
import os
import subprocess
import tempfile
from unittest.mock import patch

PORT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


installer = load("installer", PORT / "scripts/install-patches.py")
prefix = "projects/Amlogic-ce/devices/Amlogic-ng/filesystem/"
script = prefix + "usr/lib/e900-boot/e900-hdmi-monitor.py"
unit = prefix + "usr/lib/systemd/system/kodi-aml-hdmimonitor.service.d/20-e900-hdmi-monitor.conf"
kodi_unit = prefix + "usr/lib/systemd/system/kodi.service.d/46-e900-hdmi-monitor.conf"
overlay = installer.image_overlay_files("decoder")
assert b"ExecStart=/usr/bin/python3 /usr/lib/e900-boot/e900-hdmi-monitor.py" in overlay[unit]
assert b"PartOf=kodi.service" in overlay[unit]
assert b"Wants=kodi-aml-hdmimonitor.service" in overlay[kodi_unit]
assert b"e900-hdmi-monitor.py record-kodi-start" in overlay[kodi_unit]
assert b"e900-hdmi-monitor.py record-kodi-stop" in overlay[kodi_unit]
assert not {script, unit, kodi_unit} & installer.image_overlay_files("hdmi").keys()

EMPTY = ("0", "0", "null", "", "ng")
HPD_ONLY = ("1", "0", "1080p50hz", "", "ng")
NO_CAP = ("1", "1", "1080p50hz", "null edid", "ng")
VALID = ("1", "1", "1080p50hz", "1080p60hz\n1080p50hz*", "ok")
OTHER = ("1", "1", "1080p60hz", VALID[3], "ok")
FALLBACK = ("1", "1", "1080p50hz", VALID[3], "ng")
PACKET = (b"change@/devices/virtual/amhdmitx/amhdmitx0\0ACTION=change\0"
          b"SUBSYSTEM=amhdmitx\0")


def simulate(monitor, initial, transitions, events, user_modes="", blocked_until=0):
    root = monitor.KODI_START.parent
    clock = 0
    calls = []
    timeouts = []
    paths = (
        monitor.CONNECTOR / "hpd_state", monitor.CONNECTOR / "ready",
        monitor.DISPLAY_MODE, monitor.CONNECTOR / "disp_cap",
        monitor.CONNECTOR / "edid_parsing",
    )
    monitor.USER_MODES.write_text(user_modes)

    def update(state):
        for path, value in zip(paths, state):
            path.write_text(value + "\r\n")

    update(initial)
    monitor.record_start("first")
    initial_state = monitor.KODI_START.read_text().splitlines()[0]
    events = iter(events)
    pending = next(events, None)
    transitions = iter(transitions)
    change = next(transitions, None)

    def receive(timeout):
        nonlocal clock, pending, change
        timeouts.append(timeout)
        deadline = clock + timeout if timeout is not None else float("inf")
        if pending is not None and pending[0] <= deadline:
            clock, event = pending
            pending = next(events, None)
        elif timeout is not None:
            clock, event = deadline, None
        else:
            raise StopIteration
        while change is not None and change[0] <= clock:
            update(change[1])
            if len(change) == 3:
                monitor.record_start(change[2])
            change = next(transitions, None)
        return event

    def systemctl(args):
        if args[1] == "--quiet":
            return subprocess.CompletedProcess(args, int(clock < blocked_until))
        calls.append((clock, args[1:]))
        return subprocess.CompletedProcess(args, 0)

    with (patch.object(monitor.subprocess, "run", systemctl),
          patch.object(monitor.time, "CLOCK_BOOTTIME", 7, create=True),
          patch.object(monitor.time, "clock_gettime", side_effect=lambda _: clock),
          patch("builtins.print") as output):
        try:
            monitor.monitor(receive, lambda: clock)
        except StopIteration:
            pass
    assert all(args == ["--no-block", "try-restart", "kodi.service"] for _, args in calls)
    if calls:
        request, = [call.args[0] for call in output.call_args_list if "requesting Kodi recovery" in call.args[0]]
        assert f"invocation={'second' if initial == VALID else 'first'}" in request
        assert f"boottime={calls[0][0]:.3f}" in request
    if monitor.KODI_START.read_text().splitlines()[0] == "recovery recovery":
        replacement, = [call.args[0] for call in output.call_args_list if "replacement-start" in call.args[0]]
        assert "invocation=recovery previous_invocation=first usable_mode=unavailable boottime=5.000" in replacement
    return initial_state, [t for t, _ in calls], timeouts


with tempfile.TemporaryDirectory(prefix="e900-hdmi-monitor-") as temp:
    root = Path(temp)
    staged = root / "monitor.py"
    staged.write_bytes(overlay[script])
    monitor = load("monitor", staged)
    assert monitor.hpd_event(PACKET + b"hdmitx_hpd=1\0", (0, 1)) is True
    assert monitor.hpd_event(PACKET + b"hdmitx_hpd=0\0", (0, 1)) is False
    assert monitor.hpd_event(PACKET + b"hdmitx_audio=1\0", (0, 1)) is None
    assert monitor.hpd_event(PACKET + b"hdmitx_hpd=1\0", (42, 1)) is None
    assert monitor.hpd_event(PACKET.replace(b"amhdmitx0", b"amhdmitx1") +
                             b"hdmitx_hpd=1\0", (0, 1)) is None

    cases = [
        ("idle", EMPTY, [], [], "", 0, []),
        ("normal replug", VALID, [(1, EMPTY), (2, VALID)], [(1, False), (2, True)], "", 0, []),
        ("delayed ready", EMPTY, [(1, HPD_ONLY), (2, NO_CAP), (4, VALID)], [(1, True)], "", 0, [6]),
        ("bouncing", EMPTY, [(1, VALID), (3, EMPTY), (5, VALID)], [(1, True), (3, False), (5, True)],
         "", 0, [8]),
        ("mode change", EMPTY, [(1, VALID), (3, OTHER)], [(1, True)], "", 0, [5]),
        ("fallback", EMPTY, [(1, FALLBACK)], [(1, True)], "", 0, [10]),
        ("invalid EDID", EMPTY, [(1, NO_CAP)], [(1, True)], "", 0, []),
        ("user override", EMPTY, [(1, NO_CAP)], [(1, True)], "1080p50hz\n", 0, [10]),
        ("connected before subscription", HPD_ONLY, [(1, VALID)], [], "", 0, [3]),
        ("new headless invocation", VALID,
         [(1, EMPTY, "second"), (3, VALID)], [(1, False), (3, True)], "", 0, [6]),
        ("wait for Kodi", EMPTY, [(1, VALID)], [(1, True)], "", 6, [6]),
        ("recovery renegotiation", EMPTY,
         [(1, VALID), (5, EMPTY, "recovery"), (6, VALID)],
         [(1, True), (5, False), (6, True)], "", 0, [4]),
    ]
    for index, (label, initial, transitions, events, user_modes, blocked, expected) in enumerate(cases):
        case = root / str(index)
        monitor.CONNECTOR = case / "connector"
        monitor.CONNECTOR.mkdir(parents=True)
        monitor.DISPLAY_MODE = case / "mode"
        monitor.USER_MODES = case / "user"
        monitor.KODI_START = case / "start"
        monitor.RECOVERY_REQUEST = case / "start.recovery"
        initial_state, calls, timeouts = simulate(
            monitor, initial, transitions, events, user_modes, blocked)
        assert calls == expected, (label, calls)
        assert initial_state == ("first ready" if initial == VALID else "first waiting"), label
        if label in ("idle", "normal replug"):
            assert set(timeouts) == {None}, (label, timeouts)
        if label == "invalid EDID":
            assert timeouts[-1] is None, timeouts
        if label == "recovery renegotiation":
            assert monitor.KODI_START.read_text().splitlines()[0] == "recovery recovery"
            assert not monitor.RECOVERY_REQUEST.exists()

    monitor.KODI_LOG = root / "kodi.log"
    old_stage = "2026-12-27 22:29:12.888 T:4504     info <general>: Stopping player"
    surface_error = ("2026-12-27 22:29:12.888 T:4504    error <general>: "
                     "failed to create window surface (EGL_BAD_ALLOC)")
    with (patch.object(monitor.time, "CLOCK_BOOTTIME", 7, create=True),
          patch.object(monitor.time, "clock_gettime", return_value=432.1),
          patch("builtins.print") as output):
        monitor.record_start("old")
        monitor.KODI_LOG.write_text(old_stage + "\nprivate playback URL\n")
        monitor.record_stop("old", "success")
        output.assert_not_called()

        monitor.RECOVERY_REQUEST.write_text("old\n")
        monitor.record_stop("unrelated", "exit-code")
        output.assert_not_called()
        monitor.record_stop("old", "success")
        assert output.call_count == 2
        assert "headless-stop invocation=old result=success boottime=432.100" in output.call_args_list[0].args[0]
        assert output.call_args_list[1].args[0] == "e900 HDMI: " + old_stage

        # A ready connector at first replacement start still permits failure evidence.
        (monitor.CONNECTOR / "hpd_state").write_text("1")
        monitor.record_start("replacement")
        assert output.call_args.args[0] == ("e900 HDMI: replacement-start invocation=replacement "
                                             "previous_invocation=old usable_mode=1080p50hz "
                                             "boottime=432.100")
        assert monitor.KODI_START.read_text().splitlines()[0] == "replacement recovery"
        assert not monitor.RECOVERY_REQUEST.exists()
        output.reset_mock()
        # No rotation: this belongs to the old invocation even if its mtime advances.
        monitor.KODI_LOG.write_text(surface_error + "\n")
        monitor.record_stop("replacement", "exit-code")
        assert "same file as before invocation" in output.call_args.args[0]
        output.reset_mock()
        monitor.KODI_LOG.rename(monitor.KODI_LOG.with_name("kodi.old.log"))
        monitor.KODI_LOG.write_text("x" * monitor.RECOVERY_LOG_TAIL + "\n" + surface_error + "\n")
        os.utime(monitor.KODI_LOG, (1, 1))  # Simulate the wall clock stepping backwards.
        monitor.record_stop("replacement", "success")
        output.assert_not_called()
        monitor.record_stop("replacement", "exit-code")
        assert output.call_count == 2
        assert "replacement-failure" in output.call_args_list[0].args[0]
        assert output.call_args_list[1].args[0] == "e900 HDMI: " + surface_error

print("PASS: kernel HPD event filtering, idle blocking, bounded EDID recovery and Kodi lifecycle")
