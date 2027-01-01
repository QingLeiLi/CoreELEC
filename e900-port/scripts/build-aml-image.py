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
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import uuid
import sys
import datetime
import zlib

PORT = Path(__file__).resolve().parents[1]
LOCAL = PORT/'local'
AML_WORK = PORT/'aml-burn-work'
BOOT_LABEL, DATA_LABEL = 'CE_E900BOOT', 'CE_E900DATA'
UBOOT_SHA = '70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66'
WOL_PREFIX_SHA = '74e8dc2787922709180aa6867562a382f8379a4efaed4461e7936d1fad70f708'
WOL_COMPONENT_SHA = '4baa3cba636fd7a901132d4f59e565b2a7c4db4742625a6242ab2b35bcef9788'
POWEROFF_WOL_PREFIX_SHA = '5bca19b9bba2301b089b45d74fb0545d4f30ca78b36c74cc3b4e0df349fe7121'
POWEROFF_WOL_COMPONENT_SHA = '8534dbebc2f40bd6c71a74fddbced2d5b1688145ddfff13cb245ee1773e3b688'
LEGACY_EXT4 = ('none,has_journal,ext_attr,resize_inode,dir_index,filetype,extent,'
               'flex_bg,sparse_super,large_file,huge_file,uninit_bg,dir_nlink,extra_isize')
CONTRACT = PORT/'firmware/aml/E900V21C-GXLX2.json'
PRIVATE_EXTENSIONS = PORT/'private-extensions'
BOOT_VIDEO_MODE = '1080p50hz'
BOOT_SPLASH = PORT.parent/'distributions/CoreELEC/splash/Amlogic-ng/boot-logo-1080.bmp.gz'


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


def select_private_radio(explicit=None, directory=PRIVATE_EXTENSIONS):
    path = explicit if explicit is not None else directory/'radio-preset.tar.gz'
    if explicit is None and not path.exists() and not path.is_symlink():
        return None
    if not path.is_file() or path.is_symlink():
        raise ValueError('Private radio preset must be a regular file')
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
        if event.get('repository', {}).get('private') is not True:
            raise ValueError('Private AML packaging requires a private repository')
    return path.resolve()


def local_debugfs(explicit, private_radio):
    if explicit is not None or private_radio is None:
        return explicit
    native = LOCAL/'tools/aml-native/debugfs'
    return native if native.is_file() else None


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
    result.pop('e900_boot_once', None)
    result.update(bootcmd='run e900_boot_dispatch; run storeboot',
                  hdmimode=BOOT_VIDEO_MODE, outputmode=BOOT_VIDEO_MODE,
                  upgrade_step='2', wipe_data='successful', wipe_cache='successful',
                  start_autoscript='if mmcinfo; then run start_mmc_autoscript; fi; if usb start; then run start_usb_autoscript; fi; run start_emmc_autoscript',
                  start_mmc_autoscript='if fatload mmc 0 1020000 s905_autoscript; then autoscr 1020000; fi;',
                  start_usb_autoscript='for usbdev in 0 1 2 3; do if fatload usb ${usbdev} 1020000 s905_autoscript; then autoscr 1020000; fi; done')
    result.update(
        e900_consume_boot_once='setenv e900_boot_once && saveenv',
        e900_boot_sd='if mmcinfo; then run start_mmc_autoscript; fi',
        e900_boot_usb='if usb start; then run start_usb_autoscript; fi',
        e900_boot_dispatch=(
            'if test "${e900_boot_once}" = "emmc"; then '
            'if run e900_consume_boot_once; then '
            'run start_emmc_autoscript; run e900_boot_sd; run e900_boot_usb; '
            'else run start_autoscript; fi; '
            'elif test "${e900_boot_once}" = "usb"; then '
            'if run e900_consume_boot_once; then '
            'run e900_boot_usb; run e900_boot_sd; run start_emmc_autoscript; '
            'else run start_autoscript; fi; '
            'else if test "${e900_boot_once}" = "sd"; then '
            'run e900_consume_boot_once; fi; run start_autoscript; fi'
        ),
    )
    args = (f'boot=LABEL={BOOT_LABEL} disk=LABEL={DATA_LABEL} '
            'console=ttyS0,115200 console=tty0 no_console_suspend '
            f'vout={BOOT_VIDEO_MODE},en logo=osd0,loaded,0x3dc00000 frac_rate_policy=0 '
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


def verify_poweroff_prefix(base, candidate):
    """gxlimg uses fresh AES keys/IVs: pin code, not ciphertext randomness."""
    tool = LOCAL/'tools/aml-native/gxlimg'
    if not tool.is_file():
        tool = LOCAL/'tools/gxlimg/gxlimg'
    if not tool.is_file():
        raise ValueError('Need local gxlimg to verify freshly encrypted BL')
    with tempfile.TemporaryDirectory(prefix='e900-check-poweroff-bl-') as directory:
        root = Path(directory)
        for name, image in [('base', base), ('candidate', candidate)]:
            target = root/name
            target.mkdir()
            try:
                subprocess.run([str(tool), '--extract', str(image), str(target)], check=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            except subprocess.CalledProcessError as error:
                raise ValueError('Invalid BL container') from error
        if {p.name for p in (root/'base').iterdir()} != {p.name for p in (root/'candidate').iterdir()}:
            raise ValueError('BL stage set changed')
        for name in ['bl2.sign', 'bl31.enc', 'bl33.enc']:
            if (root/'base'/name).read_bytes() != (root/'candidate'/name).read_bytes():
                raise ValueError('Unmodified BL stage changed: '+name)
        for name, digest in [('bl30','0cefd411f09661e102b33710805021497f2f33b232de1df2ff8b29492fb3323a'),
                             ('bl301','d7b6342fccce452a1a57214f05dfb0ef0e56db2eb25b941544086c34dddeb995')]:
            plain = root/(name+'.plain')
            try:
                subprocess.run([str(tool), '-t', 'bl3x', '-d', str(root/'candidate'/(name+'.enc')), str(plain)],
                               check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            except subprocess.CalledProcessError as error:
                raise ValueError('Invalid encrypted BL stage') from error
            if inputs.digest(plain) != digest:
                raise ValueError('Not the reviewed poweroff code: '+name)


def wol_component(base, candidate):
    """Accept only reviewed FIP bytes and immutable original component tail."""
    original = sparse.regular(base).read_bytes()
    contract = json.loads(CONTRACT.read_text())['base_components']['bootloader.PARTITION']
    if len(original) != contract['bytes'] or hashlib.sha256(original).hexdigest() != contract['sha256']:
        raise ValueError('Not the immutable bootloader base')
    prefix = sparse.regular(candidate).read_bytes()
    prefix_sha = hashlib.sha256(prefix).hexdigest()
    poweroff = prefix_sha != WOL_PREFIX_SHA
    expected_prefix = POWEROFF_WOL_PREFIX_SHA if poweroff else WOL_PREFIX_SHA
    expected_component = POWEROFF_WOL_COMPONENT_SHA if poweroff else WOL_COMPONENT_SHA
    if len(prefix) != 733184 or prefix[:49152] != original[:49152]:
        raise ValueError('Not the reviewed '+('poweroff' if poweroff else 'v4')+' WOL candidate')
    if poweroff and prefix_sha != POWEROFF_WOL_PREFIX_SHA:
        verify_poweroff_prefix(base, candidate)
    combined = prefix + original[len(prefix):]
    if prefix_sha == expected_prefix and hashlib.sha256(combined).hexdigest() != expected_component:
        raise ValueError('WOL component differs from reviewed composite')
    return combined, prefix_sha, poweroff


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
    radio_files = 0
    if getattr(args, 'private_radio', None):
        radio = module('radio_preset', 'radio-preset.py')
        radio_files = radio.provision_ext4(raw_data, args.private_radio, local_debugfs(getattr(args, 'debugfs', None), args.private_radio))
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
                bootfile_hashes={name: inputs.digest(path) for name, path in entries.items()},
                private_radio_files=radio_files)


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
    private_radio = getattr(args, 'private_radio', None)
    output.mkdir(mode=0o700 if private_radio else 0o755)
    (output/'NOT-READY-FOR-FLASH.txt').write_text('Internal boot/Windows import/physical flash/update recovery NOT validated.\n')
    components = output/'components'
    components.mkdir()
    log = output/'tools.log'

    def run(command):
        with log.open('a') as stream:
            subprocess.run(list(map(str, command)), check=True, stdout=stream, stderr=subprocess.STDOUT)

    for name in base_names:
        shutil.copyfile(args.base_components/name, components/name)
    logo = module('aml_boot_logo', 'aml-boot-logo.py')
    logo_path = components/'logo.PARTITION'
    logo_path.write_bytes(logo.replace_boot_pictures(
        logo_path.read_bytes(), gzip.decompress(BOOT_SPLASH.read_bytes())))
    report = dict(schema=1, status='candidate-NOT-HARDWARE-VALIDATED', source=source['source'],
                  hardware_validated=False, device_accessed=False, emmc_written=False,
                  labels=dict(boot=BOOT_LABEL, storage=DATA_LABEL), layout=layout,
                  bootloader_policy='fixed Android base; does NOT include experimental WOL patch',
                  key_policy='no keys.conf, license files, device environment or credentials included',
                  ota_policy='upstream update disabled for raw boot-slot installation', artifacts=[])
    report['boot_display'] = dict(mode=BOOT_VIDEO_MODE, logo_source_sha256=inputs.digest(BOOT_SPLASH))
    if private_radio:
        report['key_policy'] = 'private Wi-Fi and Bluetooth settings in data; do not distribute'
    burner = module('aml_burner', 'prepare-aml-burner.py')
    gxlimg = LOCAL/'tools/aml-native/gxlimg'
    if not gxlimg.is_file():
        gxlimg = LOCAL/'tools/gxlimg/gxlimg'
    report['usb_loader_derivation'] = burner.prepare(components, gxlimg, args.dtc)
    report['init_script_sha256'] = init_sha
    report['layout_contract_sha256'] = inputs.digest(args.layout)
    if args.wol_candidate:
        combined, prefix_sha, poweroff = wol_component(components/'bootloader.PARTITION', args.wol_candidate)
        (components/'bootloader.PARTITION').write_bytes(combined)
        report['bootloader_policy'] = ('experimental poweroff WOL prefix + immutable base tail; physical poweroff/wake NOT validated; kernel opt-in remains off'
                                      if poweroff else
                                      'v4 WOL prefix + immutable base tail; matches current-device full component; final WOL acceptance pending')
        report['wol_prefix_sha256'] = prefix_sha
        report['poweroff_wol_experimental'] = poweroff
        report['poweroff_wol_hardware_validated'] = False
    report['packager_sources'] = {name: inputs.digest(Path(__file__).with_name(name)) for name in
        ['build-aml-image.py', 'android-sparse.py', 'aml-inputs.py', 'plan-emmc-boot.py',
         'make-emmc-probe-dtb.py', 'prepare-usb-image.py', 'validate-board.py', 'prepare-aml-burner.py',
         'aml-boot-logo.py']}
    if private_radio:
        report['packager_sources']['radio-preset.py'] = inputs.digest(Path(__file__).with_name('radio-preset.py'))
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
    if private_radio:
        image_path.chmod(0o600)
        (components/'data.PARTITION').chmod(0o600)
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


def require_source_commit(repo, commit):
    if not isinstance(commit, str) or not re.fullmatch('[0-9a-f]{40}', commit):
        raise ValueError('Missing full AML build source commit')
    result = subprocess.run(['git', '-C', str(repo), 'rev-parse', '--verify', commit + '^{commit}'],
                            text=True, capture_output=True)
    if result.returncode or result.stdout.strip() != commit:
        raise ValueError('AML build source commit unavailable in this checkout: ' + commit)
    return commit


def archive_source(repo, output, commit):
    archive = output / ('CoreELEC-source-' + commit[:12] + '.tar.gz')
    subprocess.run(['git', '-C', str(repo), 'archive', '--format=tar.gz',
                    '--output=' + str(archive), commit], check=True)


def integrate_latest(private_radio=None, debugfs=None):
    """No-option local entry: reuse the existing extractor, BL and AML builders.

    Input is the newest complete downloaded Actions artifact, never a device.
    Fixed native tools/base stay under the existing project workspace.
    """
    private_radio = select_private_radio(private_radio)
    project = PORT.parent.parent
    python = LOCAL/'tools/aml-python/bin/python'
    if importlib.util.find_spec('keystone') is None:
        if not python.is_file():
            old = Path('/tmp/e900-factory-bl-venv')
            if not (old/'bin/python').is_file():
                raise ValueError('Missing local AML Python environment (keystone/capstone); see firmware/aml/README.md')
            shutil.copytree(old, python.parent.parent, symlinks=True)
        # Re-exec with the same arguments in the local AML environment.
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
    candidates = []
    for path in (LOCAL/'cloud-artifacts').glob('*/unpacked/export/decoder/build-metadata.json'):
        state = json.loads(path.read_text())
        meta = state.get('usb_image', {})
        if (state.get('last_action') != 'image' or state.get('last_action_exit_code') != 0 or
                state.get('usb_image_prepared') is not True):
            continue
        run_id = str(meta.get('run_id', ''))
        if not run_id.isdigit() or path.parents[3].name != run_id:
            raise ValueError('Build run provenance mismatch: '+str(path))
        image_relative = Path(meta.get('image', ''))
        if image_relative.is_absolute() or '..' in image_relative.parts:
            raise ValueError('Unsafe artifact image path')
        image = path.parent/image_relative
        if image.is_file():
            candidates.append((int(run_id), path, meta, image))
    if not candidates:
        raise ValueError('No complete local decoder/image artifact in e900-port/local/cloud-artifacts/<run>/unpacked')
    run_id, metadata_path, meta, image = max(candidates, key=lambda row: row[0])
    source_commit = require_source_commit(PORT.parent, meta.get('port_source_commit'))
    packager_commit = subprocess.check_output(['git', '-C', str(PORT.parent), 'rev-parse', 'HEAD'],
                                              text=True).strip()
    print('Integrating downloaded Actions run', run_id, source_commit, flush=True)
    native = LOCAL/'tools/aml-native'
    native.mkdir(parents=True, exist_ok=True)
    archived = LOCAL/'E900V21C-交付归档/20261202-c8586ba37d/04-已用工具和底包'
    origins = dict(dtc=Path('/private/tmp/e900-managed-dtc/dtc'),
                   mformat=AML_WORK/'tools/mtools-source/src/mformat',
                   mcopy=AML_WORK/'tools/mtools-source/src/mcopy',
                   mke2fs=archived/'Mac-platform-tools-37.0.2/mke2fs',
                   packer=AML_WORK/'tools/aml_image_v2_packer',
                   gxlimg=LOCAL/'tools/gxlimg/gxlimg')
    tools = {}
    for name, origin in origins.items():
        dest = native/name
        if not dest.exists():
            if not origin.is_file():
                raise ValueError('Missing native tool: '+str(origin))
            shutil.copyfile(origin, dest)
            dest.chmod(0o755)
        tools[name] = dest
    config = native/'mke2fs.conf'
    if not config.exists():
        shutil.copyfile(archived/'Mac-platform-tools-37.0.2/mke2fs.conf', config)
    os.environ['MKE2FS_CONFIG'] = str(config)
    work_root = AML_WORK
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    work = work_root/('integration-'+str(run_id)+'-'+stamp)
    work.mkdir(mode=0o700 if private_radio else 0o755)
    base = work_root/'android-base'
    input_dir = work_root/('inputs-'+str(run_id))
    if input_dir.exists():
        inputs.validate_cached(input_dir/'inputs.json', image, meta)
    else:
        metadata = work/'usb-metadata.json'
        metadata.write_text(json.dumps(meta, indent=2)+'\n')
        extractor = module('aml_extract', 'extract-aml-inputs.py')
        extractor.extract(image, metadata, tools['mcopy'], input_dir)
    original = work/'original-bl'
    original.mkdir()
    subprocess.run([str(tools['gxlimg']), '--extract', str(base/'bootloader.PARTITION'), str(original)], check=True)
    plain = work/'plain-bl'
    plain.mkdir()
    for name in ['bl30', 'bl301']:
        subprocess.run([str(tools['gxlimg']), '-t', 'bl3x', '-d', str(original/(name+'.enc')), str(plain/(name+'.bin'))], check=True)
    firmware = module('wol_fixed', 'prepare-wol-firmware.py')
    firmware.prepare(plain, work/'poweroff-wol', poweroff_wol=True)
    pack = module('wol_pack_fixed', 'pack-wol-offline.py')
    pack.pack(base/'bootloader.PARTITION', work/'poweroff-wol', tools['gxlimg'], work/'poweroff-wol-packed')
    prefix = work/'poweroff-wol-packed/bootloader.research-not-for-flash.bin'
    wol_component(base/'bootloader.PARTITION', prefix)
    # Extract generic BL33 from the fixed base; no live device environment.
    boot = module('aml_bl33_fixed', 'extract-aml-uboot.py')
    boot.extract(base/'bootloader.PARTITION', tools['gxlimg'], work/'bl33.bin')
    args = argparse.Namespace(inputs=input_dir/'inputs.json', base_components=base,
                              uboot_payload=work/'bl33.bin', layout=CONTRACT,
                              capacity=None, backup=None, wol_candidate=prefix,
                              private_radio=private_radio, debugfs=debugfs,
                              output=work/'aml', **{n:tools[n] for n in ['dtc','mformat','mcopy','mke2fs','packer']})
    print('Building AML container with matching poweroff BL; no device writes', flush=True)
    build(args)
    built = json.loads((args.output/'manifest.json').read_text())
    destination = project.parents[1]
    if private_radio:
        PRIVATE_EXTENSIONS.mkdir(mode=0o700, exist_ok=True)
        destination = PRIVATE_EXTENSIONS/'aml-output'
        destination.mkdir(mode=0o700, exist_ok=True)
    label = 'E900V21C-CoreELEC-AML-'+str(run_id)+'-'+stamp
    output = destination / (label+'-PRIVATE' if private_radio else label)
    output.mkdir(mode=0o700 if private_radio else 0o755)
    suffix = '-POWEROFF-WOL-ENVFIX-LZ4-PRIVATE-TEST.img' if private_radio else '-POWEROFF-WOL-ENVFIX-LZ4-TEST.img'
    filename = 'CoreELEC-E900V21C-'+source_commit[:8]+suffix
    shutil.copyfile(args.output/built['image'], output/filename)
    if private_radio:
        (output/filename).chmod(0o600)
    shutil.copyfile(args.output/'manifest.json', output/'build-manifest.json')
    shutil.copyfile(archived/'USB_Burning_Tool_v2.1.2.zip', output/'USB_Burning_Tool_v2.1.2.zip')
    (output/'恢复用').mkdir()
    shutil.copyfile(archived/'android_tv_e900v22e_e900v22d_s905l3b.tar.xz', output/'恢复用/已用安卓恢复底包.tar.xz')
    readme = (PORT/'firmware/aml/线刷测试说明.md').read_text().replace('@IMAGE@', filename).replace('@RUN@', str(run_id)).replace('@COMMIT@', source_commit)
    (output/'先读说明.md').write_text(readme)
    archive_source(PORT.parent, output, source_commit)
    inventory = []
    for path in sorted(output.rglob('*')):
        if path.is_file():
            inventory.append(dict(path=str(path.relative_to(output)), bytes=path.stat().st_size, sha256=inputs.digest(path)))
    report = dict(schema=1, source=source['source'], packager_commit=packager_commit,
                  packager_sha256=inputs.digest(Path(__file__)), work=str(work), image=filename,
                  hardware_flash_validated=False, poweroff_wol_validated=False,
                  kernel_poweroff_wol_default=False, experimental_bl_included=True,
                  files=inventory)
    (output/'delivery-manifest.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    (output/'SHA256SUMS').write_text(''.join(row['sha256']+'  '+row['path']+'\n' for row in inventory))
    (work/'delivery.json').write_text(json.dumps(dict(output=str(output)), indent=2)+'\n')
    print('READY FOR MANUAL EXPERIMENT; NOT HARDWARE VALIDATED:', output, flush=True)


if __name__ == '__main__':
    private_options = argparse.ArgumentParser(add_help=False)
    private_options.add_argument('--private-radio', type=Path)
    private_options.add_argument('--debugfs', type=Path)
    options, remaining = private_options.parse_known_args()
    if not remaining:
        integrate_latest(options.private_radio, options.debugfs)
        sys.exit(0)
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog='The latest-artifact mode automatically reads e900-port/private-extensions/radio-preset.tar.gz when present.',
    )
    for name in ('inputs', 'base-components', 'uboot-payload', 'dtc', 'mformat', 'mcopy', 'mke2fs', 'packer', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--layout', type=Path, default=CONTRACT,
                        help='Consolidated model results; ordinary builds need no private backup')
    parser.add_argument('--backup', type=Path, help='Optional developer raw backup for extra layout comparison')
    parser.add_argument('--capacity', type=int, help='Optional cross-check of the fixed target capacity')
    parser.add_argument('--wol-candidate', type=Path,
                        help='Optional exact reviewed v4 prefix; no arbitrary bootloader substitution')
    parser.add_argument('--private-radio', type=Path,
                        help='Local E900 Wi-Fi and Bluetooth backup for this particular device')
    parser.add_argument('--debugfs', type=Path, help='Optional e2fsprogs debugfs path for --private-radio')
    args = parser.parse_args()
    args.private_radio = select_private_radio(args.private_radio)
    build(args)
