#!/usr/bin/env python3
"""Perform exactly one explicitly requested sysfs PM write, without buffering.

TextIOWrapper/BufferedWriter.close can retry a rejected buffered write. For
/sys/power/state that can unintentionally suspend twice after EINVAL. This
helper issues exactly one os.write and never retries an error or short write.
It does not arm diagnostics/timers; the caller must do that before --execute.
"""
import argparse
import os


def request_once(mode, path='/sys/power/state'):
    if mode not in ('mem', 'freeze'):
        raise ValueError('Only mem/freeze are supported')
    payload = mode.encode('ascii')
    fd = os.open(path, os.O_WRONLY | os.O_CLOEXEC)
    try:
        count = os.write(fd, payload)
        if count != len(payload):
            raise OSError('Short PM write; not retried')
    finally:
        os.close(fd)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['mem', 'freeze'])
    parser.add_argument('--execute', action='store_true', required=True)
    args = parser.parse_args()
    request_once(args.mode)
