#!/usr/bin/env python3
"""Check W1C-safe one-shot policy and real trial orchestration, not hardware."""
import importlib.util
from pathlib import Path
import tempfile
from unittest import mock

PORT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('di_irq_trial', PORT/'scripts/di-irq-onepulse.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

for upper in (0, 0x012c0000, 0x41fe0000, 0x812c0000, 0xffff0000):
    for status in range(65536):
        value = upper | status
        for enabled in (False, True):
            word = m.write_word(value, enabled)
            assert word & 0xffff == 0
            assert word & 0x7fff0000 == value & 0x7fff0000
            assert bool(word & m.BIT31) == enabled
assert m.write_word(0x012c0003, True) == 0x812c0000
assert m.write_word(0x812c0003, False) == 0x012c0000
access = mock.Mock()
access.read_text.return_value = '[0xd0105cc0] = 0x012C0003\n'
with mock.patch.object(m, 'ACCESS', access), mock.patch.object(m, 'state_read', return_value={'init_flag':1}):
    assert m.reg_read() == 0x012c0003
    access.write_text.assert_called_once_with('d0105cc0\n')
    access.reset_mock()
    m.reg_write(0x812c0000)
    access.write_text.assert_called_once_with('d0105cc0 812c0000\n')
    access.reset_mock()
    try:
        m.reg_write(0x812c0003)
    except AssertionError:
        pass
    else:
        raise AssertionError('Accepted W1C flags in actual writer')
    access.write_text.assert_not_called()
    access.read_text.return_value = '[0xd0105cc4] = 0x012C0003\n'
    try:
        m.reg_read()
    except AssertionError:
        pass
    else:
        raise AssertionError('Accepted mismatched physical read address')
with mock.patch.object(m, 'ACCESS', access), mock.patch.object(m, 'state_read', return_value={'init_flag':0}):
    access.reset_mock()
    for operation in (m.reg_read, lambda:m.reg_write(0x812c0000)):
        try:
            operation()
        except AssertionError:
            pass
        else:
            raise AssertionError('Accessed powered-down/uninitialized DI')
    access.write_text.assert_not_called()
state = dict(init_flag=1, in_seq=1, pre_ready_seq=0, pre_de_busy=1, pre_de_process_done=0)
assert m.eligible(0x012c0003, state)
for value in (0x012c0000, 0x012c0001, 0x012d0003, 0x012e0003, 0x412c0003, 0x812c0003):
    assert not m.eligible(value, state)
for key, value in [('init_flag', 0), ('in_seq', 2), ('pre_ready_seq', 1), ('pre_de_busy', 0), ('pre_de_process_done', 1)]:
    assert not m.eligible(0x012c0003, dict(state, **{key:value}))

# Real readiness loop must wait on software state BEFORE touching MMIO.
states = iter([dict(state, init_flag=0, in_seq=0), state])
with mock.patch.object(m, 'state_read', side_effect=lambda:next(states)), \
        mock.patch.object(m, 'snapshot', return_value={'register':0x012c0003, 'state':state}) as sampler, \
        mock.patch.object(m.time, 'sleep') as sleeper:
    assert m.wait_stall()['register'] == 0x012c0003
    sampler.assert_called_once()
    sleeper.assert_called_once_with(.1)
with mock.patch.object(m, 'state_read', return_value=dict(state, init_flag=0)), \
        mock.patch.object(m, 'snapshot') as sampler, \
        mock.patch.object(m.time, 'monotonic', side_effect=[0,0,9]), \
        mock.patch.object(m.time, 'sleep'):
    try:
        m.wait_stall()
    except TimeoutError:
        pass
    else:
        raise AssertionError('Missing DI readiness did not time out')
    sampler.assert_not_called()

for qualifies in (True, False):
    with tempfile.TemporaryDirectory(prefix='e900-di-irq-onepulse-') as tmp:
        root = Path(tmp)
        def mapped(path):
            return root / str(path).lstrip('/')
        fixtures = {
            '/proc/sys/kernel/random/boot_id': m.BOOT,
            '/proc/device-tree/amlogic-dt-id': 'gxlx2_p291_1g\0',
            '/sys/module/di/parameters/bypass_all': '1',
            '/sys/module/di/parameters/e900_di_legacy': 'Y',
            '/sys/module/di/parameters/e900_di_trace': 'N',
        }
        for name, text in fixtures.items():
            path = mapped(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        active = [True]
        calls, writes = [], []
        register = [0x012c0003]
        def rpc(method, params=None):
            calls.append((method, params))
            if method == 'Player.GetItem':
                return {'item': {'type':'channel', 'id':44, 'label':'CCTV-1高清'}}
            if method == 'Player.GetActivePlayers':
                return [{'playerid':1}] if active[0] else []
            if method == 'Player.Stop':
                active[0] = False
            elif method == 'Player.Open':
                active[0] = True
            else:
                raise AssertionError(method)
            return 'OK'
        def write(value):
            writes.append(value)
            register[0] = value | (register[0] & 0xffff)  # no W1C bit written.
        def snapshot():
            return {'register':register[0], 'state':state if qualifies else dict(state, in_seq=2)}
        with mock.patch.object(m, 'Path', mapped), mock.patch.object(m, 'rpc', rpc), \
                mock.patch.object(m.time, 'sleep'), mock.patch.object(m, 'snapshot', snapshot), \
                mock.patch.object(m, 'state_read', lambda: state), \
                mock.patch.object(m, 'reg_read', lambda:register[0]), \
                mock.patch.object(m, 'reg_write', write), \
                mock.patch.object(m.subprocess, 'check_output', return_value=b'fixture log'), \
                mock.patch('builtins.print'):
            try:
                m.run('/out')
            except AssertionError as error:
                assert not qualifies and str(error) == 'Expected stall not reproduced'
            else:
                assert qualifies
        assert mapped('/sys/module/di/parameters/bypass_all').read_text() == '1'
        assert mapped('/sys/module/di/parameters/e900_di_trace').read_text() == '0'
        assert active[0] and calls[-1] == ('Player.Open', {'item':{'channelid':44}})
        assert writes == ([0x812c0000, 0x012c0000] if qualifies else [])
        assert mapped('/out/result.json').is_file()
print('PASS: low16 W1C never acknowledged; other controls/bit30 preserved; strict stall guards; single experimental write and owned-bit cleanup; real orchestration restores bypass/CCTV1')
print('PENDING: GXLX2 hardware meaning, actual IRQ pulse and DI playback; no hardware writes performed by this host test')
