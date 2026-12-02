#!/usr/bin/env python3
"""Exercise the real phase-one writer only against local temporary files.

No devices, mounts, reboots or kernel-mode changes are used in this test.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import struct
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

PORT = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

writer = load('writer', PORT/'scripts/install-internal-emmc.py')
sparse = load('sparse', PORT/'scripts/android-sparse.py')

def run(args):
    with contextlib.redirect_stdout(io.StringIO()):
        return writer.install(args)


def rejected(call):
    try:
        call()
    except (ValueError, OSError):
        return
    raise AssertionError('Unsafe input accepted')

assert writer.blkgetsize64_request(4)==0x80041272
assert writer.blkgetsize64_request(8)==0x80081272
rejected(lambda:writer.blkgetsize64_request(16))

with tempfile.TemporaryDirectory(prefix='e900-internal-installer-') as directory:
    root = Path(directory)
    candidate = root/'candidate';(candidate/'components').mkdir(parents=True)
    images, original_targets, records = {}, writer.TARGETS, []
    writer.TARGETS = {'boot': (0, 8192), 'bootfiles': (8192, 12288), 'data': (20480, 16384)}
    actual_open, actual_fstat, actual_pwrite, actual_pread = os.open, os.fstat, os.pwrite, os.pread
    for index, (name, (offset, length)) in enumerate(writer.TARGETS.items(), 1):
        data = bytes(4096)+bytes(range(256))*((length-4096)//256)
        path = candidate/'components'/(name+'.PARTITION')
        if name == 'boot':
            path.write_bytes(data)
        else:
            raw = root/(name+'.raw');raw.write_bytes(data);sparse.encode(raw, path)
        images[name] = data
        records.append(dict(path='components/'+name+'.PARTITION', bytes=path.stat().st_size,
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    (candidate/'manifest.json').write_text(json.dumps(dict(schema=1, labels=dict(boot='CE_E900BOOT', storage='CE_E900DATA'),
        source=dict(commit='a'*40,run='local'), artifacts=records)))
    contract = root/'contract.json'
    contract.write_text(json.dumps(dict(model='E900V21C-GXLX2-P291-1G',capacity_bytes=writer.CAPACITY)))
    args = argparse.Namespace(candidate=candidate,contract=contract,report=None,apply=False,ack=None)
    events, fds = [], {}
    device = dict(partitions=[dict(name=name,devnum='179:'+str(i)) for i,name in enumerate(writer.TARGETS,1)])
    def opened(path, flags, *rest, **kwargs):
        path = str(path)
        if path.startswith('/dev/'):
            name = Path(path).name
            assert name in writer.TARGETS and flags & os.O_EXCL and flags & os.O_RDWR
            events.append(('open-target',name))
            fd = actual_open(root/('target-'+name),os.O_RDWR)
            fds[fd] = name
            return fd
        assert not flags & (os.O_RDWR | os.O_WRONLY), 'source opened for writing'
        return actual_open(path, flags, *rest, **kwargs)
    def info(fd):
        if fd in fds:
            index=list(writer.TARGETS).index(fds[fd])+1
            return SimpleNamespace(st_mode=stat.S_IFBLK,st_rdev=os.makedev(179,index))
        return actual_fstat(fd)
    def ioctl(fd, command, arg=None):
        assert fd in fds
        if command == writer.blkgetsize64_request():
            return struct.pack('<Q',len(images[fds[fd]]))
        assert command == 0x1261
        events.append(('flush',fds[fd]))
    def written(fd, data, offset):
        events.append(('write',fds[fd]))
        return actual_pwrite(fd,data,offset)
    def reset():
        events.clear();fds.clear()
        for name,data in images.items():
            (root/('target-'+name)).write_bytes(b'\xa5'*len(data))
    # A default call hashes/parses inputs but never opens a target for write.
    reset()
    with patch.object(writer,'inspect_device',return_value=device) as inspect, patch.object(os,'open',side_effect=opened):
        result=run(args)
        assert result['success'] and not result['emmc_written'] and not events
        assert inspect.call_args.args[1] is False
    # Explicit apply without the exact acknowledgement stops before inspection.
    args.apply=True
    with patch.object(writer,'inspect_device') as inspect:
        rejected(lambda:run(args));inspect.assert_not_called()
    args.ack=writer.ACK
    rejected(lambda:run(args))  # No persistent report, still no write access.
    args.report=Path("/storage/e900-synthetic-unit-report.json")
    report_mock=patch.object(writer,"save_report").start()
    # Real transfer functions, fake exclusive block descriptors backed by files.
    reset()
    with patch.object(writer,'inspect_device',return_value=device), patch.object(os,'open',side_effect=opened), \
         patch.object(os,'fstat',side_effect=info),patch.object(writer.fcntl,'ioctl',side_effect=ioctl), \
         patch.object(os,'pwrite',side_effect=written):
        result=run(args)
    assert result['success'] and len(result['completed'])==3
    assert events[:3]==[('open-target',n) for n in writer.TARGETS]
    for name,data in images.items():assert (root/('target-'+name)).read_bytes()==data
    # A readback mismatch must prevent the next partition from being written.
    reset()
    def corrupt(fd, length, offset):
        return bytes(length) if fd in fds else actual_pread(fd,length,offset)
    with patch.object(writer,'inspect_device',return_value=device), patch.object(os,'open',side_effect=opened), \
         patch.object(os,'fstat',side_effect=info),patch.object(writer.fcntl,'ioctl',side_effect=ioctl), \
         patch.object(os,'pwrite',side_effect=written),patch.object(os,'pread',side_effect=corrupt):
        rejected(lambda:run(args))
    assert {e[1] for e in events if e[0]=='write'}=={'boot'}
    for name in ('bootfiles','data'):
        assert (root/('target-'+name)).read_bytes()==b'\xa5'*len(images[name])
    # If even one exclusive target open fails, none may have been written.
    reset()
    def second_open_fails(path, flags, *rest, **kwargs):
        if str(path)=='/dev/bootfiles':
            raise OSError('simulated busy target')
        return opened(path,flags,*rest,**kwargs)
    with patch.object(writer,'inspect_device',return_value=device), patch.object(os,'open',side_effect=second_open_fails), \
         patch.object(os,'fstat',side_effect=info),patch.object(writer.fcntl,'ioctl',side_effect=ioctl):
        rejected(lambda:run(args))
    assert not any(event[0]=='write' for event in events)
    for name,data in images.items():
        assert (root/('target-'+name)).read_bytes()==b'\xa5'*len(data)
    # RW-mode refusal and digest changes both happen before target opens.
    reset()
    with patch.object(writer,'inspect_device',side_effect=ValueError('mode ro')), patch.object(os,'open',side_effect=opened):
        rejected(lambda:run(args))
    assert not events
    changed=candidate/'components/boot.PARTITION'
    original=changed.read_bytes();changed.write_bytes(original[:-1]+b'X')
    with patch.object(writer,'inspect_device') as inspect, patch.object(os,'open',side_effect=opened):
        rejected(lambda:run(args));inspect.assert_not_called()
    changed.write_bytes(original)
    assert not events
    # Reject undefined sparse regions, bad lengths, trailing data and truncation.
    def header(chunks=1):return struct.pack('<I4H4I',0xed26ff3a,1,0,28,12,4096,1,chunks,0)
    zero=header()+struct.pack('<2H2I',writer.FILL,0,1,16)+bytes(4)
    assert writer.sparse_extents(io.BytesIO(zero),4096)==[(0,4096,None,bytes(4))]
    for bad in [zero[:-1],zero+b'x',header()+struct.pack('<2H2I',writer.SKIP,0,1,12),
                header()+struct.pack('<2H2I',writer.RAW,0,1,4108)+bytes(10),
                header()+struct.pack('<2H2I',writer.FILL,0,2,16)+bytes(4)]:
        rejected(lambda bad=bad:writer.sparse_extents(io.BytesIO(bad),4096))
    # Short syscall handling and mid-read truncation use real temporary files.
    raw=root/'short-source';raw.write_bytes(bytes(range(256))*32)
    target=root/'short-target';target.write_bytes(b'\xa5'*8192)
    fd=actual_open(target,os.O_RDWR)
    try:
        with raw.open('rb') as source,patch.object(os,'pwrite',side_effect=lambda f,d,o:actual_pwrite(f,d[:97],o)):
            assert writer.transfer(source,fd,[(0,8192,0,None)],True)==8192
        with raw.open('rb') as source,patch.object(os,'pread',side_effect=lambda f,n,o:actual_pread(f,min(n,83),o)):
            assert writer.transfer(source,fd,[(0,8192,0,None)],False)==8192
        with raw.open('rb') as source,patch.object(os,'pwrite',return_value=0):
            rejected(lambda:writer.transfer(source,fd,[(0,8192,0,None)],True))
    finally:os.close(fd)
    writer.TARGETS=original_targets
    patch.stopall()
    # Real report replacement is durable and never leaves a stale temp file.
    report_path=root/"report.json"
    writer.save_report(report_path,dict(active_partition="boot",success=False))
    writer.save_report(report_path,dict(active_partition=None,success=True))
    assert json.loads(report_path.read_text())["success"]
    assert not report_path.with_name(report_path.name+".tmp").exists()
print('PASS: default read-only/ack gate; all targets acquired before write; exact zero-fill/readback; stop on mismatch; malformed sparse and short I/O')
print('PENDING: real RW guard/device ioctl, eMMC writes, internal boot and physical AML flash')
