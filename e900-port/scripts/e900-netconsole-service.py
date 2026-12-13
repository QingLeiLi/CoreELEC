#!/usr/bin/env python3
"""Maintain local kernel log forwarding across changes in network state."""
from dataclasses import dataclass
import errno
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
from threading import Event
from typing import Optional
import time

CONFIG = Path('/storage/.config/e900-netconsole.json')
NET = Path('/sys/class/net')
MODULE = Path('/sys/module/netconsole')
PRINTK = Path('/proc/sys/kernel/printk')
BOOT = Path('/proc/sys/kernel/random/boot_id')
KMSG = Path('/dev/kmsg')


@dataclass(frozen=True)
class Receiver:
    address: IPv4Address
    mac: Optional[str]
    port: int


def read_receiver(path):
    data = json.loads(path.read_text())
    address = IPv4Address(str(data['receiver_ip']))
    mac = data.get('receiver_mac')
    port = data.get('port', 6666)
    if address.is_unspecified or address.is_multicast or address.is_loopback or int(address) == 0xffffffff:
        raise ValueError('Expected a unicast LAN IPv4 address')
    if mac is not None:
        if not isinstance(mac, str) or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}', mac):
            raise ValueError('Expected the receiver hardware address')
        if int(mac[:2], 16) & 1 or mac == '00:00:00:00:00:00':
            raise ValueError('Expected a unicast receiver hardware address')
        mac = mac.lower()
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Expected UDP port 1..65535')
    return Receiver(address, mac, port)


def receiver_route(receiver, direct_device=None):
    args = ['ip', '-4', 'route', 'get', str(receiver.address)]
    if direct_device:
        args.extend(['oif', direct_device])
    route = subprocess.run(args, capture_output=True, text=True, timeout=4)
    if route.returncode:
        return None
    words = route.stdout.splitlines()[0].split() if route.stdout.strip() else []
    if 'local' in words or 'dev' not in words or 'src' not in words:
        return None
    device = words[words.index('dev')+1:words.index('dev')+2]
    if not device or device[0] not in ('eth0', 'wlan0'):
        return None
    device = device[0]
    if direct_device and ('via' in words or direct_device != device):
        return None
    iface = NET/device
    try:
        if (iface/'carrier').read_text().strip() != '1':
            return None
        index = int((iface/'ifindex').read_text())
    except OSError:
        return None
    source = words[words.index('src')+1:words.index('src')+2]
    if not source:
        return None
    local = IPv4Address(source[0])
    if local == receiver.address:
        return None
    return device, index, str(local)


def wired_target(receiver):
    route = receiver_route(receiver, 'eth0') if receiver.mac else None
    if route:
        _, index, source = route
        return index, f'6665@{source}/eth0,{receiver.port}@{receiver.address}/{receiver.mac}'
    return None


class KmsgRelay:
    def __init__(self):
        self.target = None
        self.socket = None
        self.fd = None

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.socket is not None:
            self.socket.close()
            self.socket = None
        self.target = None

    def update(self, target):
        if target == self.target:
            return
        self.close()
        if target is None:
            return
        device, _, source, receiver = target
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setblocking(False)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, device.encode()+b'\0')
            self.socket.bind((source, 0))
            self.socket.connect((str(receiver.address), receiver.port))
            self.fd = os.open(KMSG, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError:
            self.close()
            raise
        self.target = target
        self.send(b'E900_NETCONSOLE_READY mode=relay iface='+device.encode()+b' boot='+BOOT.read_bytes().strip())

    def send(self, line):
        if len(line) > 1150:
            line = line[:1150] + b' [truncated]'
        try:
            self.socket.send(line)
        except OSError:
            # Kmsg remains readable when the receiver is temporarily absent.
            pass

    def pump(self, timeout):
        if not select.select([self.fd], [], [], timeout)[0]:
            return
        for _ in range(64):
            try:
                packet = os.read(self.fd, 65536)
            except BlockingIOError:
                return
            except OSError as error:
                if error.errno != errno.EPIPE:
                    raise
                self.send(b'E900_NETCONSOLE_GAP kmsg ring overwritten')
                return
            if not packet:
                return
            self.send(packet)


class Netconsole:
    def __init__(self):
        self.target = None
        self.levels = None

    def raise_level(self):
        levels = PRINTK.read_text().split()
        if int(levels[0]) < 7:
            raised = ['7', *levels[1:]]
            PRINTK.write_text(' '.join(raised)+'\n')
            self.levels = levels, raised

    def restore_level(self):
        if self.levels:
            original, raised = self.levels
            if PRINTK.read_text().split() == raised:
                PRINTK.write_text(' '.join(original)+'\n')
            self.levels = None

    def unbind(self):
        if self.target is not None and MODULE.exists():
            subprocess.run(['modprobe', '-r', 'netconsole'], check=True, timeout=15)
        self.target = None
        self.restore_level()

    def update(self, desired):
        if self.target is not None and not MODULE.exists():
            self.unbind()
        if desired and desired == self.target:
            return 'active'
        if self.target is not None:
            self.unbind()
        if not desired:
            return 'waiting for an on-link receiver route'
        if MODULE.exists():
            return 'another netconsole target is loaded'
        try:
            self.raise_level()
            subprocess.run(['modprobe', '--first-time', 'netconsole', 'netconsole='+desired[1]],
                           check=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            self.restore_level()
            raise
        self.target = desired
        with KMSG.open('w') as log:
            log.write('<6>E900_NETCONSOLE_READY mode=always boot='+BOOT.read_text().strip()+'\n')
        return 'active'


def main():
    board = Path('/proc/device-tree/coreelec-dt-id')
    if not board.is_file() or board.read_bytes().rstrip(b'\0') != b'gxlx2_p291_1g_e900v21c':
        return
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    worker, forwarder = Netconsole(), KmsgRelay()
    previous = None
    try:
        while not stop.is_set():
            target = relay = None
            try:
                receiver = read_receiver(CONFIG)
                target = wired_target(receiver)
                if target is None:
                    route = receiver_route(receiver)
                    if route:
                        relay = (*route, receiver)
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                config_error = type(error).__name__
            else:
                config_error = ''
            try:
                # Close the old transport before changing to the new one.
                if not relay:
                    forwarder.close()
                state = worker.update(target)
                forwarder.update(relay)
                if forwarder.target:
                    state = f'active (kernel log relay via {forwarder.target[0]})'
                elif worker.target is not None:
                    state = 'active (wired kernel netconsole)'
            except (OSError, subprocess.SubprocessError) as error:
                state = f'netconsole operation failed ({type(error).__name__})'
            if config_error:
                state += f'; configuration or route unavailable ({config_error})'
            current = state, worker.target, forwarder.target
            if current != previous:
                print(f'Netconsole: {state}', flush=True)
                previous = current
            deadline = time.monotonic() + 5
            while not stop.is_set() and (remaining := deadline - time.monotonic()) > 0:
                if forwarder.fd is None:
                    stop.wait(remaining)
                else:
                    try:
                        forwarder.pump(min(remaining, .25))
                    except OSError:
                        forwarder.close()
                        break
    finally:
        forwarder.close()
        worker.unbind()


if __name__ == '__main__':
    main()
