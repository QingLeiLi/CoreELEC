#!/usr/bin/env python3
"""E900 phase-one installer. Default: READ-ONLY preflight. Never writes BL/ENV.

--apply requires explicit operator acknowledgement AND an already booted USB
kernel in controlled MPT RW mode. This command never switches kernel mode,
reboots, mounts targets, or edits a persistent boot environment.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import struct
import sys
import time

CAPACITY = 7818182656
TARGETS = {'boot': (1421869056, 33554432),
           'bootfiles': (2621440000, 536870912),
           'data': (3191865344, 4626317312)}
ACK = 'ERASE-ANDROID-BOOT-BOOTFILES-DATA'
BLOCK, STEP = 4096, 1024*1024
RAW, FILL, SKIP = 0xcac1, 0xcac2, 0xcac3


def blkgetsize64_request(pointer_bytes=None):
    # Linux defines BLKGETSIZE64 with sizeof(size_t), although its returned
    # payload is ALWAYS u64. CoreELEC-ng has a 32-bit Python on an ARM64 kernel;
    # its compat ioctl therefore needs 0x80041272, not the host's 0x80081272.
    size = struct.calcsize('P') if pointer_bytes is None else pointer_bytes
    if size not in (4, 8):
        raise ValueError('Unsupported userspace ABI')
    return 0x80001272 | (size << 16)


def digest(stream):
    stream.seek(0)
    result = hashlib.sha256()
    while True:
        data = stream.read(STEP)
        if not data:
            break
        result.update(data)
    stream.seek(0)
    return result.hexdigest()


def sparse_extents(stream, length):
    """Validate every chunk before opening ANY target for write.

    This installer intentionally rejects DONT_CARE: the candidate must define
    all bytes, including initialized inode tables and logically zero free data.
    """
    stream.seek(0, os.SEEK_END)
    file_size = stream.tell()
    stream.seek(0)
    header = stream.read(28)
    if len(header) != 28:
        raise ValueError('Truncated sparse header')
    fields = struct.unpack('<I4H4I', header)
    magic, major, minor, fh, ch, block, blocks, chunks, crc = fields
    if ((magic, major, minor, fh, ch, block, crc) !=
            (0xed26ff3a, 1, 0, 28, 12, BLOCK, 0) or
            blocks*block != length or not chunks or chunks > file_size//12):
        raise ValueError('Unsupported sparse header or output length')
    offset, result = 0, []
    for unused in range(chunks):
        header = stream.read(12)
        if len(header) != 12:
            raise ValueError('Truncated sparse chunk')
        kind, reserved, blocks, size = struct.unpack('<2H2I', header)
        count = blocks*block
        if reserved or not count or offset+count > length:
            raise ValueError('Sparse range exceeds the fixed partition')
        if kind == RAW and size == count+12 and stream.tell()+count <= file_size:
            result.append((offset, count, stream.tell(), None))
            stream.seek(count, os.SEEK_CUR)
        elif kind == FILL and size == 16:
            pattern = stream.read(4)
            if len(pattern) != 4:
                raise ValueError('Truncated sparse FILL')
            result.append((offset, count, None, pattern))
        else:
            raise ValueError('DONT_CARE/checksummed/malformed chunk refused')
        offset += count
    if offset != length or stream.tell() != file_size:
        raise ValueError('Sparse length or trailing bytes mismatch')
    return result


def source_bytes(stream, extent):
    offset, length, position, pattern = extent
    if position is not None:
        stream.seek(position)
    while length:
        count = min(length, STEP)
        data = stream.read(count) if pattern is None else (pattern*(count//4))
        if len(data) != count:
            raise ValueError('Source changed/truncated')
        yield offset, data
        offset += count
        length -= count


def transfer(stream, fd, extents, writing):
    """Bounded short-I/O handling; readback includes FILL zero ranges too."""
    total = 0
    for extent in extents:
        for offset, data in source_bytes(stream, extent):
            if writing:
                done = 0
                while done < len(data):
                    n = os.pwrite(fd, data[done:], offset+done)
                    if n <= 0:
                        raise OSError('Short block write')
                    done += n
            else:
                actual = bytearray()
                while len(actual) < len(data):
                    piece = os.pread(fd, len(data)-len(actual), offset+len(actual))
                    if not piece:
                        raise OSError('Short block readback')
                    actual.extend(piece)
                if actual != data:
                    raise ValueError('Readback mismatch at partition offset '+str(offset))
            total += len(data)
    return total


def regular(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    stream = os.fdopen(fd, 'rb')
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        stream.close()
        raise ValueError('Source must be a regular file')
    return stream


def save_report(path, report):
    if path is None:
        return
    temporary = path.with_name(path.name+'.tmp')
    with temporary.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def inspect_device(contract, apply):
    if sys.platform != 'linux':
        raise ValueError('Live preflight requires Linux on the target box')
    root = Path('/sys/block/mmcblk0')
    cmdline = Path('/proc/cmdline').read_text().split()
    expected = 'rw' if apply else 'ro'
    # Preflight may also be repeated after entering RW, but never on raw mode.
    modes = ['e900_emmc_mpt='+expected] if apply else ['e900_emmc_mpt=ro', 'e900_emmc_mpt=rw']
    if not any(mode in cmdline for mode in modes) or any(arg.startswith('e900_emmc_probe_ro=') for arg in cmdline):
        raise ValueError('Explicit controlled-MPT kernel mode required')
    if Path('/sys/firmware/devicetree/base/amlogic-dt-id').read_bytes() != b'gxlx2_p291_1g\0':
        raise ValueError('Wrong board')
    if int((root/'size').read_text())*512 != CAPACITY:
        raise ValueError('Wrong physical eMMC capacity')
    mode = 'rw' if 'e900_emmc_mpt=rw' in cmdline else 'ro'
    parent_ro = int((root/'ro').read_text())
    if parent_ro != int(mode == 'ro'):
        raise ValueError('Unexpected parent read-only state')
    records, devnums = [], set()
    rows = contract['mpt']['partitions']
    if len(rows) != 17:
        raise ValueError('Wrong model contract')
    for index, row in enumerate(rows, 1):
        p = root/row['name']
        uevent = dict(line.split('=', 1) for line in (p/'uevent').read_text().splitlines() if '=' in line)
        if (int((p/'start').read_text())*512 != row['offset'] or
                int((p/'size').read_text())*512 != row['size'] or
                int((p/'ro').read_text()) != parent_ro or
                uevent.get('PARTN') != str(index) or uevent.get('DEVNAME') != row['name']):
            raise ValueError('Live MPT mismatch: '+row['name'])
        devnum = (p/'dev').read_text().strip()
        devnums.add(devnum)
        records.append(dict(name=row['name'], device='/dev/'+row['name'],
                            offset=row['offset'], bytes=row['size'], devnum=devnum))
    if len([p for p in root.iterdir() if (p/'partition').is_file()]) != 17:
        raise ValueError('Unexpected additional user partitions')
    mounts = [line.split() for line in Path('/proc/self/mountinfo').read_text().splitlines()]
    if any(row[2] in devnums or row[2] == (root/'dev').read_text().strip() for row in mounts):
        raise ValueError('An eMMC user partition is mounted; stop')
    for point in ('/flash', '/storage'):
        found = [row for row in mounts if row[4] == point]
        if len(found) != 1 or '/usb' not in str(Path('/sys/dev/block/'+found[0][2]).resolve()):
            raise ValueError(point+' must remain on the recovery USB')
    for name, geometry in TARGETS.items():
        row = next(row for row in records if row['name'] == name)
        if (row['offset'], row['bytes']) != geometry:
            raise ValueError('Hardcoded write boundary differs from contract')
        node = Path(row['device'])
        actual = node.lstat()
        if not stat.S_ISBLK(actual.st_mode) or '%d:%d' % (os.major(actual.st_rdev), os.minor(actual.st_rdev)) != row['devnum']:
            raise ValueError('Target is not the exact live partition block node')
    wired = None
    if Path('/sys/class/net/eth0/carrier').read_text().strip() == '1':
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                address = fcntl.ioctl(sock.fileno(), 0x8915, struct.pack('256s', b'eth0'))
                wired = socket.inet_ntoa(address[20:24])
            except OSError:
                pass
    if apply and (not wired or wired.startswith(('169.254.', '127.'))):
        raise ValueError('Fresh internal storage needs working wired IPv4 first')
    return dict(boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                mode=mode, parent_ro=parent_ro, partitions=records,
                wired_ipv4=wired, cmdline=' '.join(cmdline),
                user_block_stat=(root/'stat').read_text().split())


def install(args):
    if args.apply and args.ack != ACK:
        raise ValueError('Explicit operator acknowledgement required before write access')
    if args.apply and args.report is None:
        raise ValueError('Apply requires a persistent report on the recovery USB')
    contract = json.loads(args.contract.read_text())
    if contract.get('model') != 'E900V21C-GXLX2-P291-1G' or contract.get('capacity_bytes') != CAPACITY:
        raise ValueError('Wrong fixed model contract')
    manifest = json.loads((args.candidate/'manifest.json').read_text())
    if manifest.get('schema') != 1 or manifest.get('labels') != dict(boot='CE_E900BOOT', storage='CE_E900DATA'):
        raise ValueError('Not a matching internal-install candidate manifest')
    artifacts = {row['path']: row for row in manifest['artifacts']}
    source_files, targets = [], []
    report = dict(start=time.time(), action='apply' if args.apply else 'read-only-preflight',
                  source=manifest['source'], emmc_written=False, success=False, completed=[])
    if args.report:
        # Keep the evidence on the surviving USB, never on an install target.
        if args.report.exists() or not args.report.resolve().is_relative_to(Path('/storage')):
            raise ValueError('Use a new report under the recovery USB /storage')
    try:
        for name in TARGETS:
            filename = 'components/'+name+'.PARTITION'
            row = artifacts[filename]
            stream = regular(args.candidate/filename)
            source_files.append(stream)
            if os.fstat(stream.fileno()).st_size != row['bytes'] or digest(stream) != row['sha256']:
                raise ValueError('Candidate digest differs: '+name)
            length = TARGETS[name][1]
            extents = sparse_extents(stream, length) if name != 'boot' else [(0, length, 0, None)]
            if name == 'boot' and os.fstat(stream.fileno()).st_size != length:
                raise ValueError('Raw boot must cover exactly 32MiB')
            targets.append(dict(name=name, stream=stream, extents=extents, bytes=length,
                                source_stat=os.fstat(stream.fileno())))
        report['device'] = inspect_device(contract, args.apply)
        report['planned_bytes'] = sum(t['bytes'] for t in targets)
        report['scope'] = list(TARGETS)
        if not args.apply:
            report['success'] = True
            return report
        # Validate ALL targets, then acquire ALL exclusive descriptors before
        # the first write. No raw parent, BL, ENV, boot0/1 descriptor is opened.
        fds = []
        try:
            for target in targets:
                fd = os.open('/dev/'+target['name'], os.O_RDWR | os.O_EXCL | os.O_NOFOLLOW)
                fds.append(fd)
                row = next(r for r in report['device']['partitions'] if r['name'] == target['name'])
                st = os.fstat(fd)
                if (not stat.S_ISBLK(st.st_mode) or '%d:%d' % (os.major(st.st_rdev), os.minor(st.st_rdev)) != row['devnum']):
                    raise ValueError('Target replaced during open')
                if struct.unpack('<Q', fcntl.ioctl(fd, blkgetsize64_request(), bytes(8)))[0] != target['bytes']:
                    raise ValueError('Opened target length differs')
            for target, fd in zip(targets, fds):
                current = os.fstat(target['stream'].fileno())
                before = target['source_stat']
                if (current.st_size, current.st_mtime_ns, current.st_ctime_ns) != (before.st_size, before.st_mtime_ns, before.st_ctime_ns):
                    raise ValueError('Source modified since validation')
                report['emmc_written'] = True  # May be partial even on I/O error.
                report['active_partition'] = target['name']
                save_report(args.report, report)  # Durable intent before I/O.
                written = transfer(target['stream'], fd, target['extents'], True)
                os.fsync(fd)
                # Invalidate the kernel's clean block cache so readback is not
                # satisfied solely from pages just written by this process.
                fcntl.ioctl(fd, 0x1261)  # BLKFLSBUF, after fsync, exclusive node.
                readback = transfer(target['stream'], fd, target['extents'], False)
                if written != target['bytes'] or readback != written:
                    raise ValueError('Incomplete partition transfer')
                report['completed'].append(dict(partition=target['name'], bytes=written, readback=True))
                report['active_partition'] = None
                save_report(args.report, report)
            report['success'] = True
        finally:
            for fd in fds:
                os.close(fd)
        return report
    except BaseException as error:
        report['error'] = type(error).__name__+': '+str(error)
        raise
    finally:
        for stream in source_files:
            stream.close()
        report['end'] = time.time()
        save_report(args.report, report)
        print(json.dumps(report), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--contract', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--ack')
    install(parser.parse_args())
