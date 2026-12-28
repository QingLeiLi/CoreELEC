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
                    ethaddr='DO-NOT-COPY', usid='DO-NOT-COPY', serverip='DO-NOT-COPY')
    env = builder.environment(original, layout)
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
print('PASS: build-source archive, sparse roundtrip, raw slot readback, environment and loader fallback')
print('PENDING: actual ARM boot, Windows keyless import and physical flashing')
