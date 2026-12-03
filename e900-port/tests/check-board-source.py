#!/usr/bin/env python3
"""A board-only edit must reach installed patch and cache despite a stale mirror."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile

PORT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


with tempfile.TemporaryDirectory(prefix='e900-board-source-') as tmp:
    root = Path(tmp)
    port = root / 'port'
    for name in ['scripts', 'patches', 'boards', 'config', 'vendor']:
        shutil.copytree(PORT / name, port / name, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy2(PORT / 'pins.json', port / 'pins.json')
    installer = load('single_board_installer', port / 'scripts/install-patches.py')
    cache = load('single_board_cache', port / 'scripts/build-cache.py')
    key = 'linux/0003-e900v21c-usb-board.patch'
    before = installer.patch_content(key)
    first = cache.identities(port, 'decoder', root / 'work', {'host': 'test'})
    # Exactly the previous failure: the generated mirror is deliberately stale.
    mirror = port / 'patches' / key
    mirror.write_bytes(mirror.read_bytes().replace(b'psci-suspend-param = <0x10000>',
                                                  b'psci-suspend-param = <0x20000>'))
    assert installer.patch_content(key) == before
    assert cache.identities(port, 'decoder', root / 'work', {'host': 'test'})['state'] == first['state']
    # A single maintained DTS edit changes both actual installation input and key.
    board = port / 'boards/gxlx2_p291_1g_e900v21c.dts'
    board.write_bytes(board.read_bytes().replace(b'psci-suspend-param = <0x10000>',
                                                b'psci-suspend-param = <0x30000>'))
    changed = installer.patch_content(key)
    assert b'psci-suspend-param = <0x30000>' in changed and changed != before
    second = cache.identities(port, 'decoder', root / 'work', {'host': 'test'})
    assert first['compat'] == second['compat'] and first['compiler'] == second['compiler']
    assert first['state'] != second['state']
    state = lambda data: dict(pins=installer.PINS, profile='decoder', patches=[
        dict(source=key, sha256=hashlib.sha256(data).hexdigest())])
    assert installer.invalidated_packages(state(before), state(changed)) == ['linux', 'media_modules-aml']
print('PASS: sole board DTS controls actual patch/cache; stale generated mirror cannot revert PSCI; compiler preserved')
