#!/usr/bin/env python3
"""Screen retained CoreELEC 4.9 ARM64 SYSTEM modules against a new kernel."""
import argparse
from collections import defaultdict
import gzip
import json
import lzma
from pathlib import Path
import struct


def module_data(path):
    decompress = {'.gz': gzip.decompress, '.xz': lzma.decompress}
    data = path.read_bytes()
    if path.suffix in decompress:
        data = decompress[path.suffix](data)
    if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', data, 18)[0] != 183:
        raise ValueError(f'{path}: expected little-endian ELF64 ARM64')
    shoff = struct.unpack_from('<Q', data, 40)[0]
    entry, count, names_idx = struct.unpack_from('<HHH', data, 58)
    if entry != 64 or not 0 < names_idx < count:
        raise ValueError(f'{path}: invalid ELF section table')
    headers = [struct.unpack_from('<IIQQQQIIQQ', data, shoff+i*entry) for i in range(count)]

    def payload(idx):
        header = headers[idx]
        return data[header[4]:header[4]+header[5]]

    def asc(blob, offset=0):
        return blob[offset:blob.index(b'\0', offset)].decode('ascii')

    names = payload(names_idx)
    sections = {asc(names, row[0]): i for i, row in enumerate(headers)}
    versions = payload(sections['__versions'])
    if not versions or len(versions) % 64:
        raise ValueError(f'{path}: invalid CoreELEC 4.9 modversion records')
    imports = {asc(versions, i+8): struct.unpack_from('<Q', versions, i)[0]
               for i in range(0, len(versions), 64)}
    if 'module_layout' not in imports:
        raise ValueError(f'{path}: no module_layout CRC')
    modinfo = payload(sections['.modinfo'])
    magic = next((s[9:].decode('ascii') for s in modinfo.split(b'\0') if s.startswith(b'vermagic=')), '')
    symtab = sections['.symtab']
    symbols = payload(symtab)
    strings = payload(headers[symtab][6])
    # In this kernel the exported CRC is an absolute ELF symbol.
    exported, crc_symbols = set(), {}
    for name_off, _, _, section, value, _ in struct.iter_unpack('<IBBHQQ', symbols):
        name = asc(strings, name_off)
        if name.startswith('__ksymtab_') and section:
            exported.add(name[10:])
        if name.startswith('__crc_') and section == 0xfff1:
            crc_symbols[name[6:]] = value & 0xffffffff
    return magic, imports, {name: crc_symbols[name] for name in exported & crc_symbols.keys()}


def verify(modules_root, config_path, release_path, symvers_path):
    config = set(config_path.read_text().splitlines())
    if not {'CONFIG_ARM64=y', 'CONFIG_MODULES=y', 'CONFIG_MODVERSIONS=y'} <= config:
        raise ValueError('Expected an ARM64 kernel with module version checks')
    if 'CONFIG_MODULE_SIG_FORCE=y' in config:
        raise ValueError('Signature enforcement needs a separate module-key check')
    release = release_path.read_text().strip()
    suffix = [flag for option, flag in [('CONFIG_SMP=y', 'SMP'),
                                       ('CONFIG_PREEMPT=y', 'preempt'),
                                       ('CONFIG_MODULE_UNLOAD=y', 'mod_unload')]
              if option in config]
    expected_magic = ' '.join([release, *suffix, 'modversions', 'aarch64'])
    builtins = {}
    for row in symvers_path.read_text().splitlines():
        if not row.strip():
            continue
        version, name, owner, *_ = row.split()
        if owner == 'vmlinux':
            builtins[name] = int(version, 16)
    if 'module_layout' not in builtins:
        raise ValueError('Module.symvers lacks the linked kernel module_layout CRC')

    supported = ('.ko', '.ko.gz', '.ko.xz')
    modules = sorted(path for path in modules_root.rglob('*')
                     if path.is_file() and (path.name.endswith(supported) or path.name.endswith('.ko.zst')))
    if not modules:
        raise ValueError('No modules found in retained SYSTEM')
    providers = defaultdict(set)
    requirements = []
    errors = []
    for path in modules:
        if path.name.endswith('.ko.zst'):
            raise ValueError(f'{path}: unsupported retained module compression')
        magic, imports, exports = module_data(path)
        if magic.strip() != expected_magic:
            errors.append(f'{path.name}: vermagic {magic!r}, expected {expected_magic!r}')
        for name, crc in exports.items():
            providers[name].add((str(path.relative_to(modules_root)), crc))
        requirements.append((path, imports))

    used_builtin, used_retained = set(), set()
    for path, imports in requirements:
        for name, crc in imports.items():
            if name in builtins:
                used_builtin.add(name)
                if builtins[name] != crc:
                    errors.append(f'{path.name}: {name} CRC {crc:#010x} != kernel {builtins[name]:#010x}')
                if name in providers:
                    errors.append(f'{path.name}: {name} exported by kernel and retained module')
            else:
                used_retained.add(name)
                choices = providers[name]
                if len(choices) != 1 or next(iter(choices))[1] != crc:
                    errors.append(f'{path.name}: {name} CRC {crc:#010x} has no unique matching provider')
    return dict(release=release, modules=len(modules), kernel_imports=len(used_builtin),
                retained_imports=len(used_retained), errors=len(errors), first_errors=errors[:20],
                passed=not errors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modules_root', type=Path, help='Extracted retained SYSTEM tree')
    parser.add_argument('kernel_build', type=Path, help='Directory containing the exported .config and Module.symvers')
    args = parser.parse_args()
    try:
        result = verify(args.modules_root, args.kernel_build/'.config',
                        args.kernel_build/'include/config/kernel.release', args.kernel_build/'Module.symvers')
    except (OSError, ValueError, KeyError, struct.error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
