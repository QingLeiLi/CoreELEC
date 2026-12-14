#!/usr/bin/env python3
"""Seed a local ext4 image with a single E900's private network preset."""
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile

BOARD = 'gxlx2_p291_1g_e900v21c'
MAC = r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}'


def read_preset(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 128 * 1024:
        raise ValueError('Expected a regular private radio preset archive')
    with tarfile.open(path, 'r:gz') as archive:
        members = archive.getmembers()
        if len(members) > 9 or not all(0 < m.size <= 64 * 1024 and m.isfile() for m in members):
            raise ValueError('Unexpected radio preset archive entries')
        names = {member.name for member in members}
        if len(names) != len(members) or 'manifest.json' not in names:
            raise ValueError('Missing manifest or duplicate archive entries')
        manifest = json.load(archive.extractfile('manifest.json'))
        if manifest['board'] != BOARD or set(manifest['files']) != names - {'manifest.json'}:
            raise ValueError('Radio preset does not match the E900 export contract')
        wifi = [n for n in manifest['files']
                if re.fullmatch(r'storage/\.cache/connman/wifi_[0-9a-fA-F]{12}_[A-Za-z0-9_]+/settings', n)]
        bonds = [n for n in manifest['files']
                 if re.fullmatch(fr'storage/\.cache/bluetooth/{MAC}/{MAC}/info', n)]
        if len(wifi) != 1 or len(bonds) != 1:
            raise ValueError('Expected one Wi-Fi profile and one Bluetooth bond')
        remote = PurePosixPath(bonds[0]).parent
        allowed = {*wifi, *bonds, str(remote/'attributes'), str(remote/'ccc'),
                   str(remote.parent/'identity'), str(remote.parent/'cache'/remote.name)}
        if not set(manifest['files']).issubset(allowed):
            raise ValueError('Radio preset contains paths outside the selected profiles')
        result = {}
        for name, expected in manifest['files'].items():
            content = archive.extractfile(name).read()
            if len(content) != expected['bytes'] or sha256(content).hexdigest() != expected['sha256']:
                raise ValueError('Private preset failed its checksum')
            result[PurePosixPath('/').joinpath(*PurePosixPath(name).parts[1:])] = content
    return result


def find_debugfs(explicit=None):
    executable = explicit or shutil.which('debugfs')
    if not executable:
        executable = next((p for p in (
            Path('/usr/local/opt/e2fsprogs/sbin/debugfs'),
            Path('/opt/homebrew/opt/e2fsprogs/sbin/debugfs'),
        ) if p.is_file()), None)
    if not executable:
        raise FileNotFoundError('debugfs from e2fsprogs is required')
    return executable


def provision_ext4(image, preset, debugfs=None):
    files = read_preset(preset)
    # A fresh ConnMan installation must have its Wi-Fi technology enabled.
    files[PurePosixPath('/.cache/connman/settings')] = b'[global]\nOfflineMode=false\n\n[WiFi]\nEnable=true\n'
    tool = str(Path(find_debugfs(debugfs)).resolve())
    if not image.is_file() or image.is_symlink():
        raise ValueError('Expected a local regular ext4 image')
    image = image.resolve()
    with tempfile.TemporaryDirectory(prefix='e900-private-radio-', dir=image.parent) as temp:
        root = Path(temp)

        def inspect(command):
            return subprocess.run([tool, '-R', command, str(image)], cwd=root,
                                  capture_output=True, check=True).stdout

        for path in files:
            if inspect(f'stat {path}').startswith(b'Inode:'):
                raise ValueError('An existing radio configuration would be overwritten')
        directories = {parent for path in files for parent in path.parents if parent != PurePosixPath('/')}
        commands = [f'mkdir {p}' for p in sorted(directories, key=lambda p: (len(p.parts), str(p)))
                    if not inspect(f'stat {p}').startswith(b'Inode:')]
        for index, (path, content) in enumerate(files.items()):
            source = root/f'file-{index}'
            source.write_bytes(content)
            source.chmod(0o600)
            commands.extend((f'write {source.name} {path}',
                             f'set_inode_field {path} uid 0',
                             f'set_inode_field {path} gid 0',
                             f'set_inode_field {path} mode 0100600'))
        script = root/'commands'
        script.write_text('\n'.join(commands)+'\n')
        subprocess.run([tool, '-w', '-f', script.name, str(image)],
                       cwd=root, capture_output=True, check=True)
        for path, content in files.items():
            result = inspect(f'stat {path}')
            if (not re.search(rb'Mode:\s+0600\b', result)
                    or not re.search(rb'User:\s+0\s+Group:\s+0\b', result)
                    or inspect(f'cat {path}') != content):
                raise ValueError('Private configuration readback failed')
    return len(files)
