#!/usr/bin/env python3
"""Check exactly-one write even on EINVAL, short I/O, and close paths."""
import errno
import importlib.util
from pathlib import Path
from unittest.mock import patch

path=Path(__file__).resolve().parents[1]/'scripts/pm-state-once.py'
spec=importlib.util.spec_from_file_location('pm_once',path);pm=importlib.util.module_from_spec(spec);spec.loader.exec_module(pm)
for mode in ('mem','freeze'):
    for result in ('ok','EINVAL','short'):
        with patch.object(pm.os,'open',return_value=70) as opened, \
             patch.object(pm.os,'write') as written,patch.object(pm.os,'close') as closed:
            if result=='EINVAL':written.side_effect=OSError(errno.EINVAL,'synthetic rejection')
            else:written.return_value=len(mode) if result=='ok' else 1
            failed=False
            try:pm.request_once(mode)
            except OSError:failed=True
            assert failed==(result!='ok')
            opened.assert_called_once();written.assert_called_once_with(70,mode.encode());closed.assert_called_once_with(70)
with patch.object(pm.os,'open') as opened:
    try:pm.request_once('disk')
    except ValueError:pass
    else:raise AssertionError('Unexpected power mode accepted')
    opened.assert_not_called()
print('PASS: exactly one unbuffered PM syscall, including error/short-write paths; no real suspend')
