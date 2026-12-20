#!/usr/bin/env python3
"""Reproduce delayed EDID, unplug and fallback for the staged HDMI service."""
import importlib.util
from pathlib import Path
import shlex
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("installer", PORT / "scripts/install-patches.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
prefix = "projects/Amlogic-ce/devices/Amlogic-ng/filesystem/"
script = prefix + "usr/lib/e900-boot/e900-hdmi-monitor.sh"
unit = prefix + "usr/lib/systemd/system/kodi-aml-hdmimonitor.service.d/20-e900-hdmi-monitor.conf"
kodi_unit = prefix + "usr/lib/systemd/system/kodi.service.d/46-e900-hdmi-monitor.conf"
overlay = installer.image_overlay_files("decoder")
assert b"ExecStart=/bin/sh /usr/lib/e900-boot/e900-hdmi-monitor.sh" in overlay[unit]
assert b"PartOf=kodi.service" in overlay[unit]
assert b"Wants=kodi-aml-hdmimonitor.service" in overlay[kodi_unit]
assert b"e900-hdmi-monitor.sh record-kodi-start" in overlay[kodi_unit]
assert not {script, unit, kodi_unit} & installer.image_overlay_files("hdmi").keys()

EMPTY = ("0", "0", "null", "", "ng")
HPD_ONLY = ("1", "0", "1080p50hz", "", "ng")
NO_CAP = ("1", "1", "1080p50hz", "null edid", "ng")
VALID = ("1", "1", "1080p50hz", "1080p60hz\n1080p50hz*", "ok")
OTHER = ("1", "1", "1080p60hz", VALID[3], "ok")
FALLBACK = ("1", "1", "1080p50hz", VALID[3], "ng")


def run(root, initial, states, user_modes="", new_runs=None, active_after=0):
    connector = root / "connector"
    connector.mkdir()
    calls = root / "calls"
    counter = root / "counter"
    start_record = root / "start"
    monitor = root / "monitor"
    targets = [connector / name for name in ("hpd_state", "ready")]
    targets += [root / "mode", connector / "disp_cap", connector / "edid_parsing"]

    def commands(state):
        return "\n".join("printf '%s\\n' " + shlex.quote(value) + " > " + shlex.quote(str(path))
                         for value, path in zip(state, targets))

    def step(tick, state):
        result = commands(state)
        if new_runs and tick in new_runs:
            record = new_runs[tick]
            if record == "record recovery start":
                result += f"\nINVOCATION_ID=recovery sh {shlex.quote(str(monitor))} record-kodi-start"
            else:
                result += f"\nprintf '%s\\n' {shlex.quote(record)} > {shlex.quote(str(start_record))}"
        return f"{tick})\n{result}\n;;"

    for value, path in zip(initial, targets):
        path.write_text(value + "\n")
    (root / "user").write_text(user_modes)
    counter.write_text("0")
    mock = root / "mock"
    mock.mkdir()
    sleep = mock / "sleep"
    cases = "\n".join(step(index, state) for index, state in enumerate(states, 1))
    sleep.write_text(f"""#!/bin/sh
n=$(cat '{counter}')
n=$((n + 1))
printf '%s' "$n" > '{counter}'
case "$n" in
{cases}
*) exit 1 ;;
esac
""")
    systemctl = mock / "systemctl"
    systemctl.write_text(f"""#!/bin/sh
if [ "$1" = --quiet ]; then
    [ "$(cat '{counter}')" -ge {active_after} ]
    exit $?
fi
echo "$(cat '{counter}') $*" >> '{calls}'
""")
    sleep.chmod(0o755)
    systemctl.chmod(0o755)
    text = overlay[script].decode()
    text = text.replace("/sys/class/amhdmitx/amhdmitx0", str(connector))
    text = text.replace("/sys/class/display/mode", str(root / "mode"))
    text = text.replace("/storage/.kodi/userdata/disp_cap", str(root / "user"))
    text = text.replace("/run/e900-hdmi-kodi-start", str(start_record))
    monitor.write_text(f"PATH='{mock}':$PATH\nINVOCATION_ID=${{INVOCATION_ID:-first}}\n" + text)
    subprocess.run(["sh", str(monitor), "record-kodi-start"],
                   text=True, capture_output=True, timeout=10, check=True)
    initial_record = start_record.read_text().strip()
    result = subprocess.run(["sh", str(monitor)],
                   text=True, capture_output=True, timeout=10, check=True)
    return initial_record, calls.read_text().splitlines() if calls.exists() else [], result.stdout


with tempfile.TemporaryDirectory(prefix="e900-hdmi-monitor-") as temporary:
    root = Path(temporary)
    inputs = [
        (VALID, [EMPTY, VALID], "", None),
        (EMPTY, [HPD_ONLY, NO_CAP, VALID, VALID, VALID, VALID], "", 5),
        (HPD_ONLY, [VALID, VALID, EMPTY, VALID, VALID, VALID], "", 6),
        (EMPTY, [VALID, VALID, OTHER, OTHER, OTHER], "", 5),
        (EMPTY, [FALLBACK] * 12, "", 9),
        (EMPTY, [NO_CAP] * 12, "", None),
        (EMPTY, [NO_CAP] * 12, "1080p50hz\n", 9),
    ]
    for index, (first, samples, user, restart_at) in enumerate(inputs):
        case = root / str(index)
        case.mkdir()
        expected = [] if restart_at is None else [f"{restart_at} --no-block try-restart kodi.service"]
        initial_record, calls, output = run(case, first, samples, user)
        assert initial_record == ("first ready" if index == 0 else "first waiting"), index
        assert calls == expected, (index, calls)
        if index == 0:
            assert "display connected" in output

    case = root / "rearm"
    case.mkdir()
    initial_record, calls, output = run(
        case, VALID, [VALID, EMPTY, EMPTY, VALID, VALID, VALID, VALID, EMPTY, VALID, VALID, VALID],
        new_runs={3: "second waiting", 7: "third ready"})
    assert initial_record == "first ready"
    assert calls == ["6 --no-block try-restart kodi.service"], calls
    assert "display disconnected" in output

    case = root / "inactive"
    case.mkdir()
    _, calls, _ = run(case, EMPTY, [VALID] * 7, active_after=5)
    assert calls == ["5 --no-block try-restart kodi.service"], calls

    case = root / "recovery-reconnect"
    case.mkdir()
    _, calls, _ = run(case, EMPTY, [VALID] * 3 + [EMPTY] + [VALID] * 10,
                      new_runs={4: "record recovery start"})
    assert calls == ["3 --no-block try-restart kodi.service"], calls
    assert (case / "start").read_text().strip() == "recovery recovery"
    assert not (case / "start.recovery").exists()

print("PASS: HDMI monitor re-arms for later headless Kodi runs and leaves connected-start hotplug alone")
