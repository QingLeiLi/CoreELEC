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
overlay = installer.image_overlay_files("decoder")
assert b"ExecStart=/bin/sh /usr/lib/e900-boot/e900-hdmi-monitor.sh" in overlay[unit]
assert not {script, unit} & installer.image_overlay_files("hdmi").keys()

EMPTY = ("0", "0", "null", "", "ng")
HPD_ONLY = ("1", "0", "1080p50hz", "", "ng")
NO_CAP = ("1", "1", "1080p50hz", "null edid", "ng")
VALID = ("1", "1", "1080p50hz", "1080p60hz\n1080p50hz*", "ok")
OTHER = ("1", "1", "1080p60hz", VALID[3], "ok")
FALLBACK = ("1", "1", "1080p50hz", VALID[3], "ng")


def run(root, initial, states, user_modes=""):
    connector = root / "connector"
    connector.mkdir()
    calls = root / "calls"
    counter = root / "counter"
    targets = [connector / name for name in ("hpd_state", "ready")]
    targets += [root / "mode", connector / "disp_cap", connector / "edid_parsing"]

    def commands(state):
        return "\n".join("printf '%s\\n' " + shlex.quote(value) + " > " + shlex.quote(str(path))
                         for value, path in zip(state, targets))

    for value, path in zip(initial, targets):
        path.write_text(value + "\n")
    (root / "user").write_text(user_modes)
    counter.write_text("0")
    mock = root / "mock"
    mock.mkdir()
    sleep = mock / "sleep"
    cases = "\n".join(f"{index})\n{commands(state)}\n;;"
                      for index, state in enumerate(states, 1))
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
echo "$(cat '{counter}') $*" >> '{calls}'
""")
    sleep.chmod(0o755)
    systemctl.chmod(0o755)
    text = overlay[script].decode()
    text = text.replace("/sys/class/amhdmitx/amhdmitx0", str(connector))
    text = text.replace("/sys/class/display/mode", str(root / "mode"))
    text = text.replace("/storage/.kodi/userdata/disp_cap", str(root / "user"))
    subprocess.run(["sh"], input=f"PATH='{mock}':$PATH\n" + text,
                   text=True, capture_output=True, timeout=10, check=True)
    return calls.read_text().splitlines() if calls.exists() else []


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
        expected = [] if restart_at is None else [f"{restart_at} --no-block restart kodi.service"]
        assert run(case, first, samples, user) == expected, index

print("PASS: HDMI monitor waits for stable, matching modes and queues at most one late-attach restart")
