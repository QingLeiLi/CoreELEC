#!/usr/bin/env python3
"""Narrow WCN function/IRQ trace on the existing kernel; never suspends or resets.

Run --check first. --arm owns the global trace only if it is idle; --collect
saves evidence and restores that state. Function entries do NOT prove success
or return values. Use alongside PM completion, IRQ events and command logs.
"""
import argparse
import gzip
import json
from pathlib import Path
import re
import time

TRACE = Path('/sys/kernel/debug/tracing')
FUNCTIONS = [
    'slp_mgr_wakeup', 'sdiohal_tx_list_enq', 'sdiohal_tx_data_list_send',
    'sdiohal_sdio_pt_write', 'sdiohal_sdio_pt_read', 'sdiohal_rx_list_dispatch',
    'sdiohal_enable_rx_irq', 'sprdwl_suspend_resume_handle',
    'sprdwl_cmd_send_recv', 'sprdwl_rx_rsp_process',
    'hci_cmd_send_sync', 'marlin_sdio_write', 'marlin_sdio_rx_cb',
]
EVENTS = ['power/device_pm_callback_start', 'power/device_pm_callback_end',
          'power/suspend_resume', 'irq/irq_handler_entry', 'irq/irq_handler_exit']
CONSOLE_EVENT = 'printk/console'
CONSOLE_TRIGGER = 'traceoff:1 if msg ~ "*quarantined until module reload*"'


def text(path):
    return Path(path).read_text().strip()


def noncomment(value):
    return [line for line in value.splitlines() if line.strip() and not line.startswith('#')]


def preflight():
    boot = text('/proc/sys/kernel/random/boot_id')
    if text('/proc/device-tree/coreelec-dt-id').rstrip('\0') != 'gxlx2_p291_1g_e900v21c':
        raise RuntimeError('Wrong board')
    if text(TRACE/'current_tracer') != 'nop' or text(TRACE/'set_event'):
        raise RuntimeError('Global tracer already in use')
    for name in ['set_ftrace_filter', 'set_ftrace_notrace', 'set_ftrace_pid', 'set_event_pid']:
        value = text(TRACE/name)
        if name.endswith('_pid') and value == 'no pid':
            value = ''  # Linux 4.9's explicit empty PID-filter display.
        if noncomment(value):
            raise RuntimeError('Existing trace selection: '+name)
    available = {line.split()[0] for line in text(TRACE/'available_filter_functions').splitlines() if line.split()}
    missing = set(FUNCTIONS)-available
    if missing:
        raise RuntimeError('Missing functions: '+', '.join(sorted(missing)))
    for name in EVENTS:
        path = TRACE/'events'/name
        if text(path/'enable') != '0' or text(path/'filter') != 'none' or noncomment(text(path/'trigger')):
            raise RuntimeError('Event already configured: '+name)
    irqs = []
    for line in text('/proc/interrupts').splitlines():
        if 'sdiohal_irq' in line or 'meson-aml-mmc' in line:
            match = re.match(r'\s*(\d+):', line)
            if match:
                irqs.append(int(match[1]))
    if not irqs or len(irqs) > 6 or 'sdiohal_irq' not in text('/proc/interrupts'):
        raise RuntimeError('Cannot identify SDIO IRQs')
    clock = text(TRACE/'trace_clock')
    selected = re.search(r'\[(\w+)\]', clock)
    if not selected or 'global' not in clock.replace('[', '').replace(']', '').split():
        raise RuntimeError('Global trace clock unavailable')
    return dict(boot=boot, functions=FUNCTIONS, irqs=sorted(set(irqs)),
                tracing_on=text(TRACE/'tracing_on'), clock=selected[1],
                buffer_kb=int(re.match(r'\d+', text(TRACE/'buffer_size_kb'))[0]))


def restore(state):
    if text('/proc/sys/kernel/random/boot_id') != state['boot']:
        raise RuntimeError('Different boot; do not apply old trace settings')
    if 'freeze_hci_before' in state:
        Path('/sys/module/sprdbt_tty/parameters/e900_hci_freeze_trace_on_fault').write_text(state['freeze_hci_before'])
    (TRACE/'tracing_on').write_text('0')
    if state.get('console_trigger'):
        trigger = TRACE/'events'/CONSOLE_EVENT/'trigger'
        if noncomment(text(trigger)):
            trigger.write_text('!'+CONSOLE_TRIGGER)
        Path('/proc/sys/kernel/printk').write_text(state['printk_before'])
    (TRACE/'current_tracer').write_text('nop')
    for name in EVENTS:
        path = TRACE/'events'/name
        (path/'enable').write_text('0')
        if name.startswith('irq/'):
            (path/'filter').write_text('0')
    (TRACE/'set_ftrace_filter').write_text('')
    (TRACE/'trace_clock').write_text(state['clock'])
    (TRACE/'buffer_size_kb').write_text(str(state['buffer_kb']))
    (TRACE/'tracing_on').write_text(state['tracing_on'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--arm', action='store_true')
    mode.add_argument('--collect', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--freeze-on-hci-fault', action='store_true',
                        help='Requires wireless0004; opt-in freeze before later dump traffic')
    parser.add_argument('--freeze-on-console-fault', action='store_true',
                        help='Existing printk trigger; freezes at BT quarantine log, not fault assignment')
    args = parser.parse_args()
    out = args.output
    if args.collect:
        state = json.loads((out/'settings.json').read_text())
        if (out/'restored.json').exists():
            raise RuntimeError('Already collected/restored')
        if text('/proc/sys/kernel/random/boot_id') != state['boot']:
            raise RuntimeError('Different boot; trace is not from this attempt')
        (TRACE/'tracing_on').write_text('0')
        if state.get('console_trigger'):
            (out/'console-trigger.txt').write_text(text(TRACE/'events'/CONSOLE_EVENT/'trigger')+'\n')
        (out/'after.trace.gz').write_bytes(gzip.compress((TRACE/'trace').read_bytes(), mtime=0))
        stats = {str(p):p.read_text() for p in (TRACE/'per_cpu').glob('cpu*/stats')}
        (out/'stats.json').write_text(json.dumps(stats, indent=2)+'\n')
        restore(state)
        (out/'restored.json').write_text(json.dumps(dict(boot=state['boot'], time=time.time()))+'\n')
        print('Collected and restored; inspect overruns before drawing conclusions.')
        return
    state = preflight()
    if args.freeze_on_console_fault:
        if args.freeze_on_hci_fault:
            raise RuntimeError('Select one first-fault freeze mechanism')
        event = TRACE/'events'/CONSOLE_EVENT
        if text(event/'enable') != '0' or text(event/'filter') != 'none' or noncomment(text(event/'trigger')):
            raise RuntimeError('Console event already configured')
        if 'char[] msg;' not in text(event/'format'):
            raise RuntimeError('Unexpected console event format')
        if text('/sys/module/printk/parameters/console_suspend') != 'N':
            raise RuntimeError('Console suspends: fault delivery could be delayed until after resume')
        state['console_trigger'] = True
        state['printk_before'] = text('/proc/sys/kernel/printk')
    if args.freeze_on_hci_fault:
        parameter = Path('/sys/module/sprdbt_tty/parameters/e900_hci_freeze_trace_on_fault')
        if not parameter.exists():
            raise RuntimeError('Running BT module lacks wireless0004; do not arm an incomplete capture')
        prior = text(parameter)
        if prior not in ('N', '0'):
            raise RuntimeError('Another owner already enabled first-fault capture')
        state['freeze_hci_before'] = prior
    if args.check:
        print(json.dumps(state, indent=2))
        return
    out.mkdir(parents=True, exist_ok=False)
    (out/'settings.json').write_text(json.dumps(state, indent=2)+'\n')
    (out/'before.trace.gz').write_bytes(gzip.compress((TRACE/'trace').read_bytes(), mtime=0))
    try:
        (TRACE/'tracing_on').write_text('0')
        (TRACE/'buffer_size_kb').write_text('512')
        (TRACE/'trace_clock').write_text('global')
        (TRACE/'trace').write_text('')
        (TRACE/'set_ftrace_filter').write_text('\n'.join(FUNCTIONS)+'\n')
        (TRACE/'current_tracer').write_text('function')
        irq_filter = ' || '.join('irq == '+str(n) for n in state['irqs'])
        for name in EVENTS:
            path = TRACE/'events'/name
            if name.startswith('irq/'):
                (path/'filter').write_text(irq_filter)
            (path/'enable').write_text('1')
        if args.freeze_on_hci_fault:
            Path('/sys/module/sprdbt_tty/parameters/e900_hci_freeze_trace_on_fault').write_text('Y')
        if args.freeze_on_console_fault:
            printk = state['printk_before'].split()
            printk[0] = str(max(4, int(printk[0])))  # pr_err must reach call_console_drivers.
            Path('/proc/sys/kernel/printk').write_text(' '.join(printk))
            (TRACE/'events'/CONSOLE_EVENT/'trigger').write_text(CONSOLE_TRIGGER)
        (TRACE/'tracing_on').write_text('1')
        (TRACE/'trace_marker').write_text('E900_WCN_TRACE_READY '+state['boot'])
    except Exception:
        restore(state)
        raise
    print('Armed; no suspend performed. Collect after the single agreed attempt.')


if __name__ == '__main__':
    main()
