#!/usr/bin/env python3
"""Receive kernel UDP console packets; flush them to a host log immediately."""
import argparse
import datetime
import os
from pathlib import Path
import socket

def rotate(path, backups):
    for index in range(backups, 1, -1):
        previous = path.with_name(f'{path.name}.{index-1}')
        if previous.exists():
            previous.replace(path.with_name(f'{path.name}.{index}'))
    if path.exists():
        path.replace(path.with_name(f'{path.name}.1'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=6666)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--max-mib', type=int, default=0, help='Rotate at this size (0 disables rotation)')
    parser.add_argument('--backups', type=int, default=4)
    parser.add_argument('--quiet', action='store_true', help='Write packets only to the log')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Port must be 1..65535')
    if args.max_mib < 0 or not 1 <= args.backups <= 32:
        parser.error('Invalid log rotation settings')
    limit = args.max_mib * 1024 * 1024
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind((args.bind, args.port))
        log = args.output.open('ab', buffering=0)
        try:
            size = log.tell()
            print(f'Listening on UDP {args.bind}:{args.port}; log: {args.output}', flush=True)
            while True:
                packet, peer = udp.recvfrom(65535)
                stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
                record = f'[{stamp} {peer[0]}:{peer[1]}] '.encode() + packet.rstrip(b'\n') + b'\n'
                if limit and size and size + len(record) > limit:
                    log.close()
                    rotate(args.output, args.backups)
                    log = args.output.open('ab', buffering=0)
                    size = 0
                log.write(record)
                size += len(record)
                os.fsync(log.fileno())
                if not args.quiet:
                    print(record.decode(errors='replace'), end='', flush=True)
        except KeyboardInterrupt:
            pass
        finally:
            log.close()


if __name__ == '__main__':
    main()
