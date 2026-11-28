#!/usr/bin/env python3
"""Prepare a standalone rescue image on the running box; never writes a card.

Uses the active, tested build295 payloads, not an unverified build artifact.
Requires root and loop/mkfs tools. The output is intentionally not an installer.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import uuid
import xml.etree.ElementTree as ET
import zlib

ROOT = Path('/storage/e900-sd-rescue-20261129')
MIB = 1024 * 1024


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def uimage(script):
    body = struct.pack('>II', len(script), 0) + script
    header = struct.pack('>7I4B32s', 0x27051956, 0, 0, len(body), 0, 0,
                         zlib.crc32(body), 5, 2, 6, 0, b'E900 SD rescue')
    return header[:4] + struct.pack('>I', zlib.crc32(header)) + header[8:] + body


def main():
    if os.geteuid() != 0 or not Path('/flash/SYSTEM295').is_file():
        raise SystemExit('Run on the active build295 box as root')
    if ROOT.exists():
        raise SystemExit('Output already exists; inspect it before retrying')
    if shutil.disk_usage('/storage').free < 3 * 1024**3:
        raise SystemExit('Need 3 GiB free on USB storage')
    ROOT.mkdir(mode=0o700)
    image = ROOT / 'e900-sd-rescue-build295.img'
    with image.open('xb') as f:
        f.truncate(1536 * MIB)
    # A normal DOS partition table: FAT at 1MiB, ext4 at 257MiB.
    run('parted', '-s', str(image), 'mklabel', 'msdos', 'mkpart', 'primary',
        'fat32', '1MiB', '257MiB', 'mkpart', 'primary', 'ext4',
        '257MiB', '100%')
    fatid = uuid.uuid4().hex[:8].upper()
    boot_uuid = fatid[:4] + '-' + fatid[4:]
    storage_uuid = str(uuid.uuid4())
    script = f'''echo "E900 independent SD rescue build295"
setenv e900_sd_saved_bootargs "${{bootargs}}"
if mmcinfo; then
  if fatload mmc 0:1 0x11000000 e900-rescue-Image; then
    if fatload mmc 0:1 0x15000000 e900-rescue-uInitrd; then
      if fatload mmc 0:1 0x18000000 dtb.img; then
        setenv bootargs "boot=UUID={boot_uuid} disk=UUID={storage_uuid} console=ttyS0,115200 console=tty0 no_console_suspend vout=1080p60hz,en logo=osd0,loaded,0x3dc00000 frac_rate_policy=0 hdr_policy=1 amvideo.gxlx2_hw_init_wait=0 SYSTEM_IMAGE=SYSTEM BOOT_IMAGE=e900-rescue-Image e900_rescue=sd295 ssh panic=10 loglevel=4"
        booti 0x11000000 0x15000000 0x18000000
      fi
    fi
  fi
fi
setenv bootargs "${{e900_sd_saved_bootargs}}"
echo "SD rescue unavailable; return to existing bootloader fallback"
'''.encode()
    (ROOT / 'sd-boot.cmd').write_bytes(script)
    loops, mounted = [], []
    metadata = {'source': 'active build295 /flash', 'boot_uuid': boot_uuid,
                'storage_uuid': storage_uuid, 'payloads': {},
                'status': 'prepared only; SD boot and priority NOT verified',
                'emmc': 'disabled in unchanged active DTB; repair access pending',
                'network': 'wired DHCP; Wi-Fi credentials not copied'}
    try:
        for offset, size in [(MIB, 256*MIB), (257*MIB, 1279*MIB)]:
            loop = run('losetup', '--find', '--show', '--offset', str(offset),
                       '--sizelimit', str(size), str(image))
            loops.append(loop)
            backing = Path('/sys/block', Path(loop).name, 'loop/backing_file')
            if Path(backing.read_text().strip()).resolve() != image.resolve():
                raise RuntimeError('Loop backing file mismatch')
        run('mkfs.vfat', '-F', '32', '-i', fatid, '-n', 'E900_RESCUE', loops[0])
        run('mkfs.ext4', '-F', '-O', '^64bit,^metadata_csum,^orphan_file',
            '-E', 'lazy_itable_init=0,lazy_journal_init=0', '-m', '0',
            '-U', storage_uuid, '-L', 'E900_RESCUE_RW', loops[1])
        for name, loop in zip(['flash', 'storage'], loops):
            mount = ROOT / name
            mount.mkdir()
            run('mount', loop, str(mount))
            mounted.append(mount)
        flash, storage = mounted
        for src, dst in [('SYSTEM295', 'SYSTEM'), ('e900-Image295', 'e900-rescue-Image'),
                         ('e900-uInitrd295', 'e900-rescue-uInitrd'),
                         ('e900-dtb295', 'dtb.img')]:
            shutil.copyfile(Path('/flash')/src, flash/dst)
            metadata['payloads'][dst] = hashlib.sha256((flash/dst).read_bytes()).hexdigest()
        for name in ['s905_autoscript', 'aml_autoscript', 'cfgload']:
            (flash/name).write_bytes(uimage(script))
        (flash/'RESCUE.txt').write_text('E900 build295 SD rescue. Independent UUIDs. eMMC access disabled pending validation.\n')
        # Only GUI/IR preferences; no live database, credentials or SSH keys.
        for relative in ['.kodi/userdata/Lircmap.xml',
                         '.kodi/userdata/keymaps', '.config/remote.conf',
                         '.config/rc_maps.cfg', '.config/rc_keymaps',
                         '.config/system.d/kodi.service.d',
                         '.config/system.d/kodi-waitonnetwork.service.d']:
            src, dst = Path('/storage')/relative, storage/relative
            if not src.exists():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
        settings = ET.parse('/storage/.kodi/userdata/guisettings.xml').getroot()
        for child in list(settings):
            if child.tag != 'setting' or not child.get('id', '').startswith(
                    ('videoscreen.', 'lookandfeel.', 'screensaver.', 'audiooutput.')):
                settings.remove(child)
        target = storage/'.kodi/userdata/guisettings.xml'
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(settings).write(str(target), encoding='utf-8', xml_declaration=True)
        (storage/'E900-SD-RESCUE.json').write_text(json.dumps(metadata, indent=2)+'\n')
        run('sync')
    finally:
        for mount in reversed(mounted):
            # A failed unmount must stop cleanup before detaching its loop.
            run('umount', str(mount))
        for loop in reversed(loops):
            run('losetup', '-d', loop)
    (ROOT/'manifest.json').write_text(json.dumps(metadata, indent=2)+'\n')
    (ROOT/'READY').write_text('Image prepared; no SD/eMMC writes performed.\n')
    print(json.dumps({'image': str(image), 'bytes': image.stat().st_size,
                      'status': metadata['status']}))


if __name__ == '__main__':
    main()
