#!/usr/bin/env python3
"""Print a read-only E900 boot, HDMI and Kodi evidence snapshot as JSON."""
import json
from pathlib import Path
import re
import subprocess
import time


BOOT_ID = Path('/proc/sys/kernel/random/boot_id')
HDMI = Path('/sys/class/amhdmitx/amhdmitx0')
KERNEL_EVENTS = {
    'stages': re.compile(r'e900-boot:'),
    'hdmi': re.compile(r'hdmitx|hdmi.*(?:hpd|avmute)', re.IGNORECASE),
    'storage': re.compile(r'JBD2:|EXT4-fs'),
}
KODI_EVENTS = re.compile(
    r'create window surface|Unable to create GUI|EGL_BAD_|'
    r'CApplication::CreateGUI|Stopping the application', re.IGNORECASE)
SERVICE_PROPERTIES = (
    'MainPID', 'InvocationID', 'ActiveState', 'SubState', 'Result',
    'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic',
)
JOURNAL_FIELDS = (
    '_BOOT_ID', '__MONOTONIC_TIMESTAMP', '__REALTIME_TIMESTAMP',
    '_SYSTEMD_UNIT', 'UNIT', '_SYSTEMD_INVOCATION_ID', 'INVOCATION_ID', 'MESSAGE',
)


def read(path):
    try:
        return {'value': Path(path).read_text(errors='replace').strip()}
    except OSError as exc:
        return {'error': str(exc)}


def command(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True,
                                errors='replace', timeout=5)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'error': str(exc)}
    return {'status': result.returncode, 'output': result.stdout.splitlines(),
            'stderr': result.stderr[-1024:]}


def clock_anchor():
    before = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    realtime = time.time_ns()
    monotonic = time.monotonic_ns()
    after = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    return {'realtime_ns': realtime, 'monotonic_ns': monotonic,
            'boottime_before_ns': before, 'boottime_after_ns': after}


def kodi_service():
    result = command('systemctl', 'show', 'kodi.service',
                     *(f'--property={name}' for name in SERVICE_PROPERTIES))
    result['properties'] = dict(line.split('=', 1) for line in result.pop('output', [])
                                if '=' in line)
    return result


def kodi_journal():
    result = command('journalctl', '-b', '--no-pager', '-o', 'json',
                     '-n', '160', '-u', 'kodi.service', '-u', 'kodi-aml-hdmimonitor.service')
    records = []
    unparsed = []
    for line in result.pop('output', []):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            unparsed.append(line)
            continue
        records.append({name: record[name] for name in JOURNAL_FIELDS if name in record})
    return dict(result, records=records, unparsed=unparsed)


def kodi_log(path):
    try:
        with path.open('rb') as stream:
            size = stream.seek(0, 2)
            offset = max(0, size - 128 * 1024)
            stream.seek(offset)
            tail = stream.read(size - offset)
        if offset:
            tail = tail.partition(b'\n')[2]
        lines = tail.decode(errors='replace').splitlines()
        matches = [line for line in lines if KODI_EVENTS.search(line)]
        return {'tail_offset': offset, 'events': matches[-40:], 'event_count': len(matches)}
    except OSError as exc:
        return {'error': str(exc)}


def snapshot():
    boot = read(BOOT_ID)
    start = clock_anchor()
    version = read('/etc/os-release')
    before = kodi_service()
    mounts = read('/proc/self/mounts')
    if 'value' in mounts:
        mounts['value'] = [line for line in mounts['value'].splitlines()
                           if len(line.split()) > 1 and line.split()[1] in ('/flash', '/storage')]
    hdmi = {name: read(HDMI / name) for name in ('hpd_state', 'ready', 'edid_parsing')}
    hdmi['mode'] = read('/sys/class/display/mode')
    kernel = command('dmesg')
    lines = kernel.pop('output', [])
    for name, pattern in KERNEL_EVENTS.items():
        matches = [line for line in lines if pattern.search(line)]
        kernel[name] = {'events': matches[-160:], 'event_count': len(matches)}
    journal = kodi_journal()
    logs = {name: kodi_log(Path('/storage/.kodi/temp') / name)
            for name in ('kodi.log', 'kodi.old.log')}
    after = kodi_service()
    end = clock_anchor()
    end_boot = read(BOOT_ID)
    invocation = before['properties'].get('InvocationID')
    return {'boot_start': boot, 'boot_end': end_boot,
            'same_boot': bool(boot.get('value')) and boot == end_boot,
            'same_kodi_invocation_at_endpoints': bool(invocation)
            and invocation == after['properties'].get('InvocationID'),
            'start': start, 'end': end, 'version': version,
            'mounts': mounts, 'hdmi': hdmi, 'kodi_service_start': before,
            'kodi_service_end': after, 'kernel': kernel, 'journal': journal,
            'kodi_log_wallclock': logs}


if __name__ == '__main__':
    print(json.dumps(snapshot(), indent=2))
