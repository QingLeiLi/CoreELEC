#!/usr/bin/env python3
"""Negative checks for image bounds, script integrity and stale image exports."""
import gzip
import hashlib
import importlib.util
import json
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import zlib

PORT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("usb_image_test", PORT / "scripts/prepare-usb-image.py")
usb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(usb)


def rejects(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Invalid image/script accepted")


script = PORT / 'boards/e900-usb-image.src'
boot_flow = r'''
command_log=$1
script=$2
scenario=$3
bootargs=original
scanned=no
setenv() {
    if [ "$#" = 1 ]; then unset "$1"; else printf -v "$1" '%s' "$2"; fi
}
usb() {
    if [ "$1" = start ]; then
        echo rescan >> "$command_log"
        scanned=yes
        return 0
    fi
    [ "$scenario" != cold ] || [ "$scanned" = yes ]
}
fatload() {
    echo "$4" >> "$command_log"
    [ "$4" != dtb.img ] || { [ "$scenario" != broken ] &&
        { [ "$scenario" != retry ] || [ "$scanned" = yes ]; }; }
}
booti() {
    test "$*" = '0x11000000 0x15000000 0x18000000' || exit 99
    case " $bootargs " in *' vout=1080p50hz,en '*) ;; *) exit 99 ;; esac
    echo "${bootargs##*e900_usb_scan=}" >> "$command_log"
    return 1
}
source "$script"
test "$bootargs" = original && test -z "${e900_usb_scan-}${e900_usb_pass-}${e900_saved_bootargs-}"
'''

with tempfile.TemporaryDirectory(prefix="e900-usb-check-") as directory:
    root = pathlib.Path(directory)
    ordered_payload = ['e900-Image', 'e900-uInitrd', 'dtb.img']
    for scenario, expected in {
        'warm': ordered_payload + ['reuse '],
        'cold': ['rescan'] + ordered_payload + ['rescan '],
        'retry': ordered_payload + ['rescan'] + ordered_payload + ['rescan '],
        'broken': ordered_payload + ['rescan'] + ordered_payload,
    }.items():
        log = root / scenario
        subprocess.run(['bash', '-c', boot_flow, 'usb-flow', log, script, scenario],
                       check=True, capture_output=True)
        assert log.read_text().splitlines() == expected, scenario
    image = root / "disk.img"
    sector = bytearray(512)
    sector[510:] = b"\x55\xaa"
    sector[450] = 0x0c
    struct.pack_into("<II", sector, 454, 1, 1)
    image.write_bytes(sector + bytes(512))
    assert usb.fat_offset(image) == 512
    assert usb.fat_partition(image) == (512, 512)
    rejects(usb.usb_partition_layout, image)
    struct.pack_into("<I", sector, 458, 2)
    image.write_bytes(sector + bytes(512))
    rejects(usb.fat_offset, image)
    sector[450] = 0x83
    image.write_bytes(sector + bytes(512))
    rejects(usb.fat_offset, image)
    print("PASS: partition bounds reject truncated images and non-FAT boot partitions")

    sector[450] = 0x0c
    sector[466] = 0x83
    start, sectors, storage_sectors = 8192, 2 * 1024**3 // 512, 65536
    struct.pack_into("<II", sector, 454, start, sectors)
    struct.pack_into("<II", sector, 470, start + sectors, storage_sectors)
    with image.open("wb") as stream:
        stream.write(sector)
        stream.truncate((start + sectors + storage_sectors) * 512)
    bpb = bytearray(512)
    struct.pack_into('<H', bpb, 11, 512)
    struct.pack_into('<I', bpb, 32, sectors)
    bpb[510:] = b'\x55\xaa'
    with image.open('r+b') as stream:
        stream.seek(start * 512)
        stream.write(bpb)
    rejects(usb.usb_partition_layout, image)
    superblock = bytearray(1024)
    struct.pack_into('<I', superblock, 4, storage_sectors // 2)
    struct.pack_into('<H', superblock, 56, 0xef53)
    struct.pack_into('<I', superblock, 96, 0x40)
    with image.open('r+b') as stream:
        stream.seek((start + sectors) * 512 + 1024)
        stream.write(superblock)
    assert usb.usb_partition_layout(image) == (
        start * 512, sectors * 512, (start + sectors) * 512, storage_sectors * 512)
    with image.open('r+b') as stream:
        stream.seek(start * 512 + 32)
        stream.write(struct.pack('<I', sectors // 4))
    rejects(usb.usb_partition_layout, image)
    with image.open('r+b') as stream:
        stream.seek(start * 512)
        stream.write(bpb)
        stream.seek((start + sectors) * 512 + 1024 + 4)
        stream.write(struct.pack('<I', storage_sectors))
    rejects(usb.usb_partition_layout, image)
    with image.open('r+b') as stream:
        stream.seek((start + sectors) * 512 + 1024)
        stream.write(superblock)
    with image.open("r+b") as stream:
        stream.seek(470)
        stream.write(struct.pack("<I", start + sectors - 1))
    rejects(usb.usb_partition_layout, image)
    print("PASS: E900 USB requires 2 GiB system and nonoverlapping storage partitions")

    source = b"echo test\n"
    payload = struct.pack(">II", len(source), 0) + source
    header = bytearray(struct.pack(">7I4B32s", 0x27051956, 0, 0, len(payload), 0, 0,
                                   zlib.crc32(payload), 5, 2, 6, 0, b"test"))
    struct.pack_into(">I", header, 4, zlib.crc32(header))
    script = root / "script"
    script.write_bytes(header + payload)
    usb.check_script(script, source)
    rejects(usb.check_script, script, b"different source")
    broken = bytearray(script.read_bytes())
    broken[-1] ^= 1
    script.write_bytes(broken)
    rejects(usb.check_script, script, source)
    broken[0] ^= 1
    script.write_bytes(broken)
    rejects(usb.check_script, script, source)
    print("PASS: U-Boot script validates source content, header CRC and data CRC")

    # Reject corrupt/truncated boot containers before touching FAT output.
    def entry(name,body,mode):
        fields=[1,mode,0,0,1,0,len(body),0,0,0,0,len(name)+1,0]
        result=b"070701"+b"".join(f"{v:08x}".encode() for v in fields)+name.encode()+b"\0"
        result+=bytes(-len(result)%4)
        result+=body
        return result+bytes(-len(result)%4)
    cpio=entry('init',b'#!/bin/sh\n',0o100755)+entry('TRAILER!!!',b'',0)
    container=root/'Image.lzo';raw_image=root/'Image'
    raw=bytearray(4096);struct.pack_into('<2Q',raw,8,0x1080000,4096);raw[56:60]=b'ARMd'
    raw_image.write_bytes(raw)
    android=bytearray(4096+len(cpio));android[:8]=b'ANDROID!'
    struct.pack_into('<8I',android,8,1,0x1080000,len(cpio),0x1000000,0,0xf00000,0x100,2048)
    android[4096:]=cpio;container.write_bytes(android)
    assert usb.boot_payloads(container,raw_image)==cpio
    container.write_bytes(android[:-1]);rejects(usb.boot_payloads,container,raw_image)
    container.write_bytes(android);raw[56:60]=b'BAD!';raw_image.write_bytes(raw)
    rejects(usb.boot_payloads,container,raw_image)
    raw[56:60]=b'ARMd';struct.pack_into('<Q',raw,16,0x4000001);raw_image.write_bytes(raw)
    rejects(usb.boot_payloads,container,raw_image)
    packed=gzip.compress(cpio,mtime=0)
    header=bytearray(struct.pack('>7I4B32s',0x27051956,0,0,len(packed),0,0,zlib.crc32(packed),5,22,3,1,b'initrd'))
    struct.pack_into('>I',header,4,zlib.crc32(header))
    initrd=root/'uInitrd';initrd.write_bytes(header+packed);usb.check_initrd(initrd,cpio)
    rejects(usb.check_initrd,initrd,b'different cpio')
    damaged=bytearray(initrd.read_bytes());damaged[-1]^=1;initrd.write_bytes(damaged)
    rejects(usb.check_initrd,initrd,cpio)
    print('PASS: boot payload checks reject truncated initramfs, wrong ARM64 header, load overlap and changed/invalid initrd')

    repo = root / "repo"
    repo.mkdir()
    state = dict(profile="decoder", board_dtb=usb.board.BOARD)
    (repo / ".e900-profile.json").write_text(json.dumps(state))
    # Even an apparently prepared image from another run must not be exported.
    (repo / ".e900-usb-image.json").write_text(json.dumps(dict(
        image="target/old-E900V21C-USB-TEST.img.gz", run_id="previous-run", run_attempt="1")))
    work = root / "work"
    export = work / "export/decoder"
    stale = export / "target/old-E900V21C-USB-TEST.img.gz"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"stale image")
    (export / "build-metadata.json").write_text(json.dumps(dict(artifacts=[dict(path=str(stale.relative_to(export)))])))
    environment = dict(os.environ, E900_WORK_ROOT=str(work), GITHUB_RUN_ID="new-run", GITHUB_RUN_ATTEMPT="1")
    for action, result in [("image", "0"), ("image", "1"), ("media", "0")]:
        subprocess.run([sys.executable, str(PORT / "scripts/export-artifacts.py"), str(repo),
                        "decoder", action, result], env=environment, check=True)
        metadata = json.loads((export / "build-metadata.json").read_text())
        assert metadata["usb_image_prepared"] is False
        # New diagnostic docs/evidence may be added without making a failed
        # build look flash-ready. Require the core bundle, allow only diagnostic
        # paths, and check every exported file against source + metadata hash.
        required = {"debug-tools/" + name for name in [
            "e900-debug.py", "e900-pixel-probe.py", "e900-transition.py", "BLEND-TRANSITION-RECORDER.md", "INTERMEDIATE-PIXEL-PROBES.md",
            "DEBUG-FOUNDATION.md", "DISPLAY-CHAIN-ANALYSIS.md",
            "LEGACY-LOOPBACK-CALIBRATION-20261124.md", "GEN3-OSD-EXPERIMENT.md",
            "GEN3-RESEARCH-20261124.md", "BUILD287-VALIDATION.md",
            "evidence/loopback285-first.png", "evidence/loopback285-repeat.png",
            "evidence/loopback285-repeat-canvas.png", "evidence/loopback285-metadata.json",
            "e900-calibrate-loopback.py", "e900-start-capture.sh",
            "e900-capture-ready.sh", "inspect-vdin-snapshot.py"]}
        paths = [item["path"] for item in metadata["artifacts"]]
        assert required <= set(paths), required - set(paths)
        assert len(paths) == len(set(paths)), "Duplicate exported artifact"
        for item in metadata["artifacts"]:
            relative = pathlib.PurePosixPath(item["path"])
            assert relative.parts[0] == "debug-tools" and ".." not in relative.parts
            tail = pathlib.Path(*relative.parts[1:])
            if tail.parts[0] == "evidence":
                source = PORT / "boards" / tail
            elif len(tail.parts) == 1 and tail.suffix == ".md":
                source = PORT / "boards" / tail
            else:
                assert len(tail.parts) == 1 and tail.suffix in {".py", ".sh"}
                source = PORT / "scripts" / tail
            content = (export / item["path"]).read_bytes()
            assert content == source.read_bytes(), item["path"]
            assert item["sha256"] == hashlib.sha256(content).hexdigest(), item["path"]
            assert item["size"] == len(content), item["path"]
        assert (export / "debug-tools/e900-debug.py").read_bytes() == (PORT / "scripts/e900-debug.py").read_bytes()
        assert not stale.exists()
    print("PASS: old-run images, failed builds and media-only runs never export a ready USB image")

    kernel = repo / "build.test/build/linux-test"
    release = kernel / "include/config/kernel.release"
    release.parent.mkdir(parents=True)
    release.write_text("4.9.269\n")
    symvers = kernel / "Module.symvers"
    symvers.write_text("0xabcd1234\tmodule_layout\tvmlinux\tEXPORT_SYMBOL\n")
    abi_paths = {path.relative_to(repo).as_posix() for path in (release, symvers)}
    for exit_code in ("0", "1"):
        subprocess.run([sys.executable, str(PORT / "scripts/export-artifacts.py"), str(repo),
                        "decoder", "linux", exit_code], env=environment, check=True)
        metadata = json.loads((export / "build-metadata.json").read_text())
        paths = {item["path"] for item in metadata["artifacts"]}
        assert paths & abi_paths == (abi_paths if exit_code == "0" else set())
        assert all((export / path).exists() == (exit_code == "0") for path in abi_paths)
    print("PASS: successful Linux export includes ABI inputs and failed retry removes them")

print("USB IMAGE GUARDS PASSED. FAT readback runs when preparing the actual image.")
