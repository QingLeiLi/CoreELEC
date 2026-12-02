#!/usr/bin/env python3
"""Build a LOCAL, NOT-YET-HARDWARE-VALIDATED E900 internal-install AML candidate.

Never reads or writes devices. Needs a new kernel containing 0059; old USB
payloads are deliberately rejected. The output is not a production release.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import uuid
import zlib

PORT = Path(__file__).resolve().parents[1]
BOOT_LABEL, DATA_LABEL = 'CE_E900BOOT', 'CE_E900DATA'
UBOOT_SHA = '70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66'
WOL_PREFIX_SHA = '74e8dc2787922709180aa6867562a382f8379a4efaed4461e7936d1fad70f708'
WOL_COMPONENT_SHA = '4baa3cba636fd7a901132d4f59e565b2a7c4db4742625a6242ab2b35bcef9788'
LEGACY_EXT4 = ('none,has_journal,ext_attr,resize_inode,dir_index,filetype,extent,'
               'flex_bg,sparse_super,large_file,huge_file,uninit_bg,dir_nlink,extra_isize')
CONTRACT = PORT/'firmware/aml/E900V21C-GXLX2.json'


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


inputs = module('aml_inputs', 'aml-inputs.py')
planner = module('emmc_plan', 'plan-emmc-boot.py')
sparse = module('android_sparse', 'android-sparse.py')
dtb = module('emmc_dtb', 'make-emmc-probe-dtb.py')
usb = module('usb_image', 'prepare-usb-image.py')


def defaults(uboot):
    data = sparse.regular(uboot).read_bytes()
    if hashlib.sha256(data).hexdigest() != UBOOT_SHA:
        raise ValueError('Unrecognized BL33 payload; review its environment ABI first')
    anchor = b'bootcmd=run storeboot\0'
    if data.count(anchor) != 1:
        raise ValueError('Ambiguous builtin environment')
    start = data.index(anchor)
    end = data.index(b'\0\0', start)
    result = {}
    for field in data[start:end].split(b'\0'):
        key, value = field.split(b'=', 1)
        key = key.decode('ascii')
        if not re.fullmatch(r'[A-Za-z0-9_.#-]+', key) or key in result:
            raise ValueError('Invalid/duplicate builtin environment key')
        result[key] = value.decode('ascii')
    for key in ('preboot', 'storeargs', 'init_display', 'recovery_from_flash'):
        if key not in result:
            raise ValueError('Missing factory environment contract: '+key)
    return result


def contract_rows(contract):
    if contract.get('schema') != 1 or contract.get('model') != 'E900V21C-GXLX2-P291-1G':
        raise ValueError('Not the consolidated E900 target contract')
    capacity = contract['capacity_bytes']
    rows = {}
    for item in contract['mpt']['partitions']:
        name, offset, size = item['name'], item['offset'], item['size']
        if (not re.fullmatch(r'[A-Za-z0-9_-]{1,15}', name) or name in rows or
                offset < 0 or size <= 0 or (offset | size) % 512 or offset+size > capacity):
            raise ValueError('Invalid consolidated partition: '+name)
        rows[name] = dict(offset=offset, bytes=size, flags=item['flags'])
    ordered = sorted(rows.values(), key=lambda value: value['offset'])
    if any(a['offset']+a['bytes'] > b['offset'] for a,b in zip(ordered,ordered[1:])):
        raise ValueError('Consolidated layout overlaps')
    return rows


def environment(original, layout):
    # Source is the common BL33 default, never a live per-device environment.
    result = dict(original)
    identity = {'ethaddr', 'eth1addr', 'ipaddr', 'serverip', 'gatewayip', 'netmask',
                'serial#', 'serialno', 'usid', 'mac', 'wifiaddr', 'btaddr', 'deviceid'}
    for key in identity:
        result.pop(key, None)
    result.update(bootcmd='run start_autoscript; run storeboot',
                  upgrade_step='2', wipe_data='successful', wipe_cache='successful',
                  start_autoscript='if mmcinfo; then run start_mmc_autoscript; fi; if usb start; then run start_usb_autoscript; fi; run start_emmc_autoscript',
                  start_mmc_autoscript='if fatload mmc 0 1020000 s905_autoscript; then autoscr 1020000; fi;',
                  start_usb_autoscript='for usbdev in 0 1 2 3; do if fatload usb ${usbdev} 1020000 s905_autoscript; then autoscr 1020000; fi; done')
    args = (f'boot=LABEL={BOOT_LABEL} disk=LABEL={DATA_LABEL} '
            'console=ttyS0,115200 console=tty0 no_console_suspend '
            'vout=1080p60hz,en logo=osd0,loaded,0x3dc00000 frac_rate_policy=0 '
            'hdr_policy=1 amvideo.gxlx2_hw_init_wait=0 SYSTEM_IMAGE=SYSTEM '
            # This borrowed BL33 appends systemd.show_status without inserting
            # a separator (observed on the first internal boot). Keep a final
            # space as the already-working USB scripts do.
            'BOOT_IMAGE=e900-Image e900_internal=1 e900_emmc_mpt=rw ssh panic=10 loglevel=7 ')
    commands = ['setenv e900_saved_bootargs "${bootargs}";']
    for entry in layout['entries']:
        commands.append('if store read boot 0x%x 0x%x 0x%x; then' %
                        (entry['load_address'], entry['offset'], entry['read_bytes']))
    commands += ['setenv bootargs "'+args+'";', 'booti 0x11000000 0x15000000 0x18000000;']
    commands += ['fi;' for unused in layout['entries']]
    commands += ['setenv bootargs "${e900_saved_bootargs}";', 'setenv e900_saved_bootargs;']
    result['start_emmc_autoscript'] = ' '.join(commands)
    return result


def pack_env(values, size):
    if not 65536 <= size <= 8*1024*1024:
        raise ValueError('Environment partition too small')
    lines = []
    for key, value in sorted(values.items()):
        # The pinned BL33's irremote_update contains an intentional LF after
        # a semicolon. Environment records are NUL-delimited, not line-based;
        # preserve that shell command exactly instead of flattening it.
        if not re.fullmatch(r'[A-Za-z0-9_.#-]+', key) or any(c in value for c in '\0\r'):
            raise ValueError('Unsafe environment field')
        lines.append((key+'='+value).encode('ascii'))
    body = b'\0'.join(lines)+b'\0\0'
    if len(body) > 65532:
        raise ValueError('Environment record exceeds verified 64KiB ABI')
    body += bytes(65532-len(body))
    return struct.pack('<I', zlib.crc32(body))+body+b'\xff'*(size-65536)


def require_mpt_kernel(path):
    image = sparse.regular(path).read_bytes()
    if image[56:60] != b'ARMd' or b'e900_emmc_mpt=' not in image or b'e900-emmc-mpt: existing MPT' not in image:
        raise ValueError('Matching Image lacks 0059; never combine the MPT DT with build297/old kernel')


def require_update_hook(path):
    data = sparse.regular(path).read_bytes()
    ramdisk = gzip.decompress(data[64:])
    usb.check_initrd(path, ramdisk)
    pos = 0
    while pos+110 <= len(ramdisk):
        if ramdisk[pos:pos+6] != b'070701':
            raise ValueError('Unsupported initramfs format')
        fields = [int(ramdisk[pos+6+i*8:pos+14+i*8], 16) for i in range(13)]
        size, namesize = fields[6], fields[11]
        end = pos+110+namesize
        if not namesize or end > len(ramdisk) or ramdisk[end-1] != 0:
            raise ValueError('Truncated initramfs name')
        name = ramdisk[pos+110:end-1]
        body = (end+3) & ~3
        if body+size > len(ramdisk):
            raise ValueError('Truncated initramfs body')
        if name in (b'init', b'./init'):
            script = ramdisk[body:body+size]
            if (fields[1] & 0o170000) != 0o100000 or not fields[1] & 0o111:
                raise ValueError('Init is not a regular executable script')
            if b'. /flash/post-sysroot.sh' not in script or b'> /sysroot/dev/.update_disabled' not in script:
                raise ValueError('Init lacks the source-level update-disable hook contract')
            return hashlib.sha256(script).hexdigest()
        if name == b'TRAILER!!!':
            break
        pos = (body+size+3) & ~3
    raise ValueError('Init script not found')


def raw_boot(files, layout, target):
    with target.open('xb') as output:
        output.truncate(layout['boot_partition_bytes'])
        for entry in layout['entries']:
            output.seek(entry['offset'])
            with files[entry['role']].open('rb') as source:
                shutil.copyfileobj(source, output)
    with target.open('rb') as stream:
        for entry in layout['entries']:
            stream.seek(entry['offset'])
            data = stream.read(entry['bytes'])
            if hashlib.sha256(data).hexdigest() != inputs.digest(files[entry['role']]):
                raise ValueError('Raw slot readback failed: '+entry['role'])


def filesystem_images(selected, table, components, temp, args, run):
    board = selected['board.dtb']
    fat = temp/'bootfiles.raw'
    with fat.open('xb') as stream:
        stream.truncate(table['bootfiles']['bytes'])
    serial = uuid.uuid4().hex[:8]
    run([args.mformat, '-i', fat, '-F', '-T', table['bootfiles']['bytes']//512,
         '-v', BOOT_LABEL, '-N', '0x'+serial, '::'])
    entries = {'SYSTEM': selected['SYSTEM'], 'e900-Image': selected['Image'],
               'e900-uInitrd': selected['uInitrd'], 'dtb.img': board}
    hook = temp/'post-sysroot.sh'
    hook.write_text('# E900 raw boot slot needs its own coordinated updater.\n'
                    'case " $(cat /proc/cmdline) " in *" e900_internal=1 "*) UPDATE_DISABLED=yes ;; esac\n')
    entries['post-sysroot.sh'] = hook
    for name, path in entries.items():
        run([args.mcopy, '-i', fat, path, '::/'+name])
        readback = temp/(name+'.readback')
        run([args.mcopy, '-i', fat, '::/'+name, readback])
        if inputs.digest(path) != inputs.digest(readback):
            raise ValueError('FAT readback differs: '+name)
    sparse.encode(fat, components/'bootfiles.PARTITION')
    expanded = temp/'bootfiles-check.raw'
    sparse.expand(components/'bootfiles.PARTITION', expanded, table['bootfiles']['bytes'])
    if inputs.digest(expanded) != inputs.digest(fat):
        raise ValueError('FAT sparse roundtrip differs')
    raw_data = temp/'storage.raw'
    with raw_data.open('xb') as stream:
        stream.truncate(table['data']['bytes'])
    run([args.mke2fs, '-q', '-t', 'ext4', '-b', '4096', '-L', DATA_LABEL, '-m', '0',
         '-O', LEGACY_EXT4, '-E', 'lazy_itable_init=0,lazy_journal_init=0,root_owner=0:0',
         '-U', str(uuid.uuid4()), '-F', raw_data, table['data']['bytes']//4096])
    sparse.encode(raw_data, components/'data.PARTITION')
    expanded_data = temp/'storage-check.raw'
    sparse.expand(components/'data.PARTITION', expanded_data, table['data']['bytes'])
    if inputs.digest(expanded_data) != inputs.digest(raw_data):
        raise ValueError('Storage sparse roundtrip differs')
    with expanded_data.open('rb') as stream:
        stream.seek(1024)
        superblock = stream.read(1024)
    if superblock[56:58] != b'\x53\xef' or superblock[120:136].rstrip(b'\0') != DATA_LABEL.encode():
        raise ValueError('Bad storage filesystem signature/label')
    return dict(storage_features=dict(zip(['compat', 'incompat', 'ro_compat'],
                                          struct.unpack_from('<3I', superblock, 92))),
                bootfile_hashes={name: inputs.digest(path) for name, path in entries.items()})


def build(args):
    output = args.output.resolve()
    if output.exists():
        raise ValueError('Use a new output directory')
    source, files = inputs.load(args.inputs)
    require_mpt_kernel(files['Image'])
    init_sha = require_update_hook(files['uInitrd'])
    contract = json.loads(args.layout.read_text())
    table = contract_rows(contract)
    if args.capacity is not None and args.capacity != contract['capacity_bytes']:
        raise ValueError('Capacity differs from this fixed model contract')
    if args.backup and planner.read_table(args.backup, contract['capacity_bytes']) != table:
        raise ValueError('Optional developer backup differs from fixed release layout')
    for name in ('env', 'boot', 'bootfiles', 'data'):
        if name not in table:
            raise ValueError('MPT lacks '+name)
    layout = planner.plan(table, files)
    factory = defaults(args.uboot_payload)
    expected = contract['base_components']
    base_names = ['DDR.USB', 'UBOOT.USB', 'bootloader.PARTITION', 'logo.PARTITION',
                  'recovery.PARTITION', 'meson1.dtb', 'platform.conf']
    for name in base_names:
        path = sparse.regular(args.base_components/name)
        if path.stat().st_size != expected[name]['bytes'] or inputs.digest(path) != expected[name]['sha256']:
            raise ValueError('Changed fixed Android base component: '+name)
    if shutil.disk_usage(output.parent).free < 3*1024**3:
        raise ValueError('Need at least 3GiB local working space')
    output.mkdir()
    (output/'NOT-READY-FOR-FLASH.txt').write_text('Internal boot/Windows import/physical flash/update recovery NOT validated.\n')
    components = output/'components'
    components.mkdir()
    log = output/'tools.log'

    def run(command):
        with log.open('a') as stream:
            subprocess.run(list(map(str, command)), check=True, stdout=stream, stderr=subprocess.STDOUT)

    for name in base_names:
        shutil.copyfile(args.base_components/name, components/name)
    report = dict(schema=1, status='candidate-NOT-HARDWARE-VALIDATED', source=source['source'],
                  hardware_validated=False, device_accessed=False, emmc_written=False,
                  labels=dict(boot=BOOT_LABEL, storage=DATA_LABEL), layout=layout,
                  bootloader_policy='fixed Android base; does NOT include experimental WOL patch',
                  key_policy='no keys.conf, license files, device environment or credentials included',
                  ota_policy='upstream update disabled for raw boot-slot installation', artifacts=[])
    report['init_script_sha256'] = init_sha
    report['layout_contract_sha256'] = inputs.digest(args.layout)
    if args.wol_candidate:
        prefix = sparse.regular(args.wol_candidate).read_bytes()
        if len(prefix) != 733184 or hashlib.sha256(prefix).hexdigest() != WOL_PREFIX_SHA:
            raise ValueError('Not the reviewed v4 WOL candidate')
        original = (components/'bootloader.PARTITION').read_bytes()
        combined = prefix + original[len(prefix):]
        if hashlib.sha256(combined).hexdigest() != WOL_COMPONENT_SHA:
            raise ValueError('WOL component differs from current-device saved readback')
        (components/'bootloader.PARTITION').write_bytes(combined)
        report['bootloader_policy'] = 'v4 WOL prefix + immutable base tail; matches current-device full component; final WOL acceptance pending'
        report['wol_prefix_sha256'] = WOL_PREFIX_SHA
    report['packager_sources'] = {name: inputs.digest(Path(__file__).with_name(name)) for name in
        ['build-aml-image.py', 'android-sparse.py', 'aml-inputs.py', 'plan-emmc-boot.py',
         'make-emmc-probe-dtb.py', 'prepare-usb-image.py', 'validate-board.py']}
    report['tools'] = {name: dict(path=str(getattr(args, name)), sha256=inputs.digest(getattr(args, name)))
                       for name in ['dtc','mformat','mcopy','mke2fs','packer']}
    with tempfile.TemporaryDirectory(prefix='construct-', dir=output) as temporary:
        temp = Path(temporary)
        board = temp/'internal.dtb'
        dtb.prepare(files['board.dtb'], board, args.dtc, mode='mpt-rw')
        selected = dict(files)
        selected['board.dtb'] = board
        layout = planner.plan(table, selected)
        report['layout'] = layout
        report['dtb_derivation'] = json.loads(board.with_suffix('.dtb.json').read_text())
        raw_boot(selected, layout, components/'boot.PARTITION')
        env = environment(factory, layout)
        (components/'env.PARTITION').write_bytes(pack_env(env, table['env']['bytes']))
        (output/'boot-environment-public.json').write_text(json.dumps(env, indent=2)+'\n')
        report.update(filesystem_images(selected, table, components, temp, args, run))
    normal = [('DDR.USB','USB','DDR'), ('UBOOT.USB','USB','UBOOT'),
              ('meson1.dtb','dtb','meson1'), ('platform.conf','conf','platform')]
    verified = ['boot','bootloader','logo','recovery','env','bootfiles','data']
    cfg = '[LIST_NORMAL]\n'+''.join(f'file="{name}" main_type="{main}" sub_type="{sub}" file_type="normal"\n' for name,main,sub in normal)
    cfg += '\n[LIST_VERIFY]\n'+''.join(f'file="{name}.PARTITION" main_type="PARTITION" sub_type="{name}" file_type="{"sparse" if name in ("bootfiles","data") else "normal"}"\n' for name in verified)
    (components/'image.cfg').write_text(cfg)
    image_path = output/'E900V21C-INTERNAL-CANDIDATE-NOT-VERIFIED.img'
    run([args.packer, '-r', components/'image.cfg', components, image_path])
    run([args.packer, '-c', image_path])
    readback = output/'readback'
    readback.mkdir()
    run([args.packer, '-d', image_path, readback])
    if {p.name for p in components.iterdir()} != {p.name for p in readback.iterdir()}:
        raise ValueError('AML roundtrip changed component names')
    for path in components.iterdir():
        if path.name != 'image.cfg' and inputs.digest(path) != inputs.digest(readback/path.name):
            raise ValueError('AML component differs: '+path.name)
        report['artifacts'].append(dict(path=str(path.relative_to(output)), bytes=path.stat().st_size, sha256=inputs.digest(path)))
    report.update(image=image_path.name, image_sha256=inputs.digest(image_path),
                  pending=['Windows keyless import and correct sparse burning',
                           'Normal eMMC partition policy and writable storage',
                           'Long/nonzero-offset U-Boot reads and full internal boot',
                           'SD/USB rescue, updates and physical AML flash acceptance'])
    (output/'manifest.json').write_text(json.dumps(report, indent=2)+'\n')
    print('Prepared candidate container; hardware validation remains mandatory:', image_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inputs', 'base-components', 'uboot-payload', 'dtc', 'mformat', 'mcopy', 'mke2fs', 'packer', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--layout', type=Path, default=CONTRACT,
                        help='Consolidated model results; ordinary builds need no private backup')
    parser.add_argument('--backup', type=Path, help='Optional developer raw backup for extra layout comparison')
    parser.add_argument('--capacity', type=int, help='Optional cross-check of the fixed target capacity')
    parser.add_argument('--wol-candidate', type=Path,
                        help='Optional exact reviewed v4 prefix; no arbitrary bootloader substitution')
    build(parser.parse_args())
