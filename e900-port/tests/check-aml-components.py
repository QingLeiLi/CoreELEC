#!/usr/bin/env python3
"""Test candidate components/loader fallback without ARM execution or devices."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tarfile
import tempfile
import zlib

PORT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


builder = load('builder', PORT/'scripts/build-aml-image.py')
sparse = builder.sparse


def rejected(call):
    try:
        call()
    except (ValueError, FileExistsError):
        return
    raise AssertionError('Unsafe input accepted')


with tempfile.TemporaryDirectory(prefix='e900-aml-components-') as directory:
    root = Path(directory)
    repo = root/'source-repo'
    repo.mkdir()
    git = ['git', '-C', str(repo), '-c', 'user.name=E900 Test', '-c', 'user.email=test@example.invalid']
    subprocess.run(git + ['init', '-q'], check=True)
    payload = repo/'system-source.txt'
    payload.write_text('build source\n')
    subprocess.run(git + ['add', payload.name], check=True)
    subprocess.run(git + ['commit', '-qm', 'system build'], check=True)
    system_commit = subprocess.check_output(git + ['rev-parse', 'HEAD'], text=True).strip()
    payload.write_text('later packager checkout\n')
    subprocess.run(git + ['commit', '-qam', 'later packager'], check=True)
    assert builder.require_source_commit(repo, system_commit) == system_commit
    rejected(lambda: builder.require_source_commit(repo, '0' * 40))
    rejected(lambda: builder.require_source_commit(repo, 'HEAD'))
    builder.archive_source(repo, root, system_commit)
    with tarfile.open(root / ('CoreELEC-source-' + system_commit[:12] + '.tar.gz')) as archive:
        assert archive.extractfile(payload.name).read() == b'build source\n'

    raw = root/'raw'
    data = bytes(1024*1024)+bytes(range(256))*4096+bytes(8192)
    raw.write_bytes(data)
    encoded, expanded = root/'sparse', root/'expanded'
    sparse.encode(raw, encoded)
    assert struct.unpack_from('<H', encoded.read_bytes(), 28)[0] == sparse.FILL
    sparse.expand(encoded, expanded, len(data))
    assert expanded.read_bytes() == data
    assert encoded.stat().st_size < raw.stat().st_size
    rejected(lambda: sparse.expand(encoded, expanded, len(data)))
    assert expanded.read_bytes() == data
    bad = root/'bad'
    bad.write_bytes(encoded.read_bytes()[:-1])
    rejected(lambda: sparse.expand(bad, root/'truncated', len(data)))
    assert not (root/'truncated').exists()
    rejected(lambda: sparse.expand(encoded, root/'overflow', len(data)-4096))
    assert not (root/'overflow').exists()
    fill = root/'fill'
    fill.write_bytes(struct.pack('<I4H4I', sparse.MAGIC, 1, 0, 28, 12, 4096, 2, 1, 0)
                    +struct.pack('<2H2I', sparse.FILL, 0, 2, 16)+b'ABCD')
    sparse.expand(fill, root/'filled', 8192)
    assert (root/'filled').read_bytes() == b'ABCD'*2048
    crc = bytearray(fill.read_bytes());struct.pack_into('<I', crc, 24, 123)
    bad.write_bytes(crc)
    rejected(lambda: sparse.expand(bad, root/'unchecked-crc', 8192))

    # Small artificial payloads exercise byte offsets/padding, not a bootable OS.
    files = {}
    for name, size in [('Image', 9000), ('uInitrd', 1100), ('board.dtb', 81), ('SYSTEM', 4096)]:
        path = root/name
        path.write_bytes((name.encode()*size)[:size])
        files[name] = path
    rows = dict(boot=dict(bytes=65536), bootfiles=dict(bytes=64*1024*1024), data=dict(bytes=128*1024*1024))
    layout = builder.planner.plan(rows, files)
    target = root/'boot.PARTITION'
    builder.raw_boot(files, layout, target)
    assert target.stat().st_size == 65536
    for entry in layout['entries']:
        assert target.read_bytes()[entry['offset']:entry['offset']+entry['bytes']] == files[entry['role']].read_bytes()
    rejected(lambda: builder.raw_boot(files, layout, target))

    original = dict(preboot='run init_display', bootcmd='run storeboot',
                    e900_boot_once='usb',
                    ethaddr='DO-NOT-COPY', usid='DO-NOT-COPY', serverip='DO-NOT-COPY')
    env = builder.environment(original, layout)
    assert 'e900_boot_once' not in env
    assert 'loglevel=7 ";' in env['start_emmc_autoscript']
    assert env['hdmimode'] == env['outputmode'] == '1080p50hz'
    assert 'vout=1080p50hz,en ' in env['start_emmc_autoscript']
    assert env['preboot'] == original['preboot']
    record = builder.pack_env(env, 65536)
    assert len(record) == 65536 and b'DO-NOT-COPY' not in record
    assert struct.unpack_from('<I', record)[0] == zlib.crc32(record[4:])
    (root/'env').write_bytes(record)
    assert builder.planner.read_environment(root/'env')['bootcmd'] == env['bootcmd']
    multiline = builder.pack_env(dict(bootcmd='true;\nfalse;'), 65536)
    (root/'multiline-env').write_bytes(multiline)
    assert builder.planner.read_environment(root/'multiline-env')['bootcmd'] == 'true;\nfalse;'
    rejected(lambda: builder.pack_env(dict(bad='line\0line'), 65536))
    rejected(lambda: builder.pack_env(dict(bad='line\rline'), 65536))
    rejected(lambda: builder.pack_env(dict(large='x'*65536), 65536))
    rejected(lambda: builder.pack_env(env, 4096))
    rejected(lambda: builder.defaults(raw))
    rejected(lambda: builder.require_mpt_kernel(raw))
    marker_kernel = root/'marker-kernel'
    stub = bytearray(256)
    stub[56:60] = b'ARMd'
    stub += b'e900_emmc_mpt=\0e900-emmc-mpt: existing MPT\0'
    marker_kernel.write_bytes(stub)
    builder.require_mpt_kernel(marker_kernel)
    # Execute the generated Hush-compatible control flow using Bash mocks.
    # A returning booti represents failure; original Android args MUST return.
    harness = r'''
bootargs=ORIGINAL_ANDROID_ARGUMENTS
count=0
setenv() {
 name=$1; shift
 if [ "$#" -gt 0 ]; then printf -v "$name" '%s' "$*"; else unset "$name"; fi
}
store() {
 count=$((count+1))
 [ "$1" = read ] && [ "$2" = boot ] || exit 30
 [ "$count" -ne "$E900_FAIL_AT" ]
}
booti() {
 printf '%s\n' "$bootargs" > "$E900_TEST_DIR/seen"
 return 1
}
'''
    for fail in [0, 1, 2, 3]:
        seen = root/'seen'
        seen.unlink(missing_ok=True)
        script = harness+env['start_emmc_autoscript']+r'''
[ "$bootargs" = ORIGINAL_ANDROID_ARGUMENTS ] || exit 31
[ -z "${e900_saved_bootargs+x}" ] || exit 32
printf '%s\n' "$count"
'''
        result = subprocess.run([shutil.which('bash'), '-c', script],
            env=dict(os.environ, E900_FAIL_AT=str(fail), E900_TEST_DIR=str(root)),
            check=True, text=True, stdout=subprocess.PIPE)
        assert int(result.stdout) == (fail or 3)
        assert seen.exists() == (fail == 0)
        if seen.exists():
            assert 'e900_emmc_mpt=rw' in seen.read_text()
            assert 'boot=LABEL=CE_E900BOOT' in seen.read_text()
    dispatch = r'''
setenv() { unset "$1"; }
run() { eval "${!1}"; }
saveenv() {
    printf 'consume\n'
    [ -z "${e900_boot_once+x}" ] || exit 33
    if [ "$save_result" -eq 0 ]; then persisted=; fi
    return "$save_result"
}
mmcinfo() { return 0; }
usb() { [ "$1" = start ]; }
start_mmc_autoscript='printf "sd\n"'
start_usb_autoscript='printf "usb\n"'
start_emmc_autoscript='printf "emmc\n"'
record_storeboot() { printf 'storeboot\n'; }
storeboot=record_storeboot
e900_boot_once=$persisted
eval "$bootcmd"
printf '%s\n' restart
e900_boot_once=$persisted
save_result=0
eval "$bootcmd"
'''
    default_order = ['sd', 'usb', 'emmc', 'storeboot']
    for target, save_result, first, repeats in (
        ('', 0, default_order, False),
        ('unsupported', 0, default_order, False),
        ('sd', 0, ['consume', *default_order], False),
        ('usb', 0, ['consume', 'usb', 'sd', 'emmc', 'storeboot'], False),
        ('emmc', 0, ['consume', 'emmc', 'sd', 'usb', 'storeboot'], False),
        ('emmc', 1, ['consume', *default_order], True),
    ):
        result = subprocess.run([shutil.which('bash'), '-c', dispatch],
            env=dict(os.environ, **env, persisted=target, save_result=str(save_result)),
            check=True, text=True, stdout=subprocess.PIPE)
        second = ['consume', 'emmc', 'sd', 'usb', 'storeboot'] if repeats else default_order
        assert result.stdout.splitlines() == [*first, 'restart', *second], (target, save_result, result.stdout)

    # Use a regular fixture and model the established fw_env command interface.
    compatible = root/'compatible'
    compatible.write_bytes(b'skyworth,e900v21c\0amlogic,gxlx2\0')
    config_script = (Path(__file__).resolve().parents[1]/'scripts/e900-boot-next.sh').read_text()
    config_script = config_script.replace('/proc/device-tree/compatible', str(compatible))
    config_script = config_script.replace('! -b /dev/env', f'! -f "{root / "env"}"')
    config_script = config_script.replace('/run/e900-boot-next.XXXXXX', str(root/'fw-config.XXXXXX'))
    setter = root/'e900-boot-next.sh'
    setter.write_text(config_script)
    tool = r"""#!/bin/sh
set -eu
test "$1" = -c
test "$(cat "$2")" = '/dev/env 0x0000 0x10000'
shift 2
case "${0##*/}" in
    fw_printenv)
        test "$1" = -n
        case "$2" in
            bootcmd) printf '%s\n' "$E900_TEST_BOOTCMD" ;;
            e900_boot_once) cat "$E900_TEST_SETTING" ;;
            *) exit 1 ;;
        esac
        ;;
    fw_setenv)
        test "$1" = e900_boot_once
        printf '%s\n' "${2-}" >"$E900_TEST_SETTING"
        printf 'write\n' >>"$E900_TEST_WRITES"
        ;;
esac
"""
    for name in ('fw_printenv', 'fw_setenv'):
        command = root/name
        command.write_text(tool)
        command.chmod(0o755)
    setting = root/'setting'
    writes = root/'writes'
    runtime = dict(os.environ, PATH=f'{root}:{os.environ["PATH"]}',
                   E900_TEST_BOOTCMD=env['bootcmd'], E900_TEST_SETTING=str(setting),
                   E900_TEST_WRITES=str(writes))
    def set_next(target, settings=runtime):
        return subprocess.run(['sh', str(setter), target], env=settings, capture_output=True, text=True)
    assert set_next('emmc', dict(runtime, E900_TEST_BOOTCMD='run storeboot')).returncode == 1
    assert set_next('invalid').returncode == 2 and not writes.exists()
    assert set_next('emmc').returncode == 0 and setting.read_text().strip() == 'emmc'
    assert set_next('emmc').returncode == 0 and writes.read_text().count('write') == 1
    assert set_next('default').returncode == 0 and not setting.read_text().strip()
    assert writes.read_text().count('write') == 2
print('PASS: one-shot boot selection clears before override, defaults safely and does not repeat after save')
print('PASS: build-source archive, sparse roundtrip, raw slot readback, environment and loader fallback')
print('PENDING: actual ARM boot, Windows keyless import and physical flashing')
