#!/usr/bin/env python3
"""Exercise actual diagnostic callbacks with mock timers; never suspend hardware."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))
NAME = 'drivers/amlogic/pm/gx_pm.c'


def function(text, name):
    match = re.search(r'^static void ' + name + r'\([^;]*?\)\s*\{', text, re.M)
    assert match, name
    start = text.index('{', match.start())
    end, depth = start + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[match.start():end] + '\n'


with tempfile.TemporaryDirectory(prefix='e900-pm-timeout-') as tmp:
    root = Path(tmp)
    row = next(x for x in json.loads((PORT / 'tests/source-fixtures.json').read_text()) if x['path'] == NAME)
    data = (AUDIT / 'sources' / NAME.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    target = root / NAME
    target.parent.mkdir(parents=True)
    target.write_bytes(data)
    for patch in ['0055-gxlx2-suspend-result.patch', '0057-gxlx2-pm-timeout-diagnostics.patch']:
        subprocess.run(['git', 'apply', str(PORT / 'patches/linux' / patch)], cwd=root, check=True)
    text = target.read_text()
    assert 'static unsigned int e900_pm_timeout;' in text
    assert 'module_param(e900_pm_timeout, uint, 0444);' in text
    assert '\te900_pm_diag_event(event);' in text
    assert 'unregister_pm_notifier(&clr_suspend_notifier);' in text
    body = function(text, 'e900_pm_timeout_dump') + function(text, 'e900_pm_diag_event')
    assert not re.search(r'\b(panic|restart|writel|arm_cpuidle_suspend)\s*\(', body)
    program = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdarg.h>
#define PM_SUSPEND_PREPARE 1
#define PM_POST_SUSPEND 2
#define HZ 100
#define DUMP_ALL 1
#define TASK_UNINTERRUPTIBLE 2
static unsigned int e900_pm_timeout;
static unsigned long jiffies=700, expires;
static int e900_pm_timer, gxlx2, mods, cancels, dumps, states;
static int is_meson_gxlx2_cpu(void) { return gxlx2; }
static void mod_timer(int *timer, unsigned long deadline) {
 assert(timer==&e900_pm_timer); mods++; expires=deadline;
}
static void del_timer_sync(int *timer) { assert(timer==&e900_pm_timer); cancels++; }
static void ftrace_dump(int mode) { assert(mode==DUMP_ALL); dumps++; }
static void show_state_filter(int state) { assert(state==TASK_UNINTERRUPTIBLE); states++; }
static void report(const char *format, ...) __attribute__((format(printf,1,2)));
static void report(const char *format, ...) { (void)format; }
#define pr_info(...) report(__VA_ARGS__)
#define pr_warn(...) report(__VA_ARGS__)
#define pr_emerg(...) report(__VA_ARGS__)
''' + body + r'''
int main(void) {
 unsigned int values[]={0,1,9,10,30,120,121,~0U};
 unsigned int i; int family, before, c;
 for(family=0;family<2;family++) for(i=0;i<sizeof(values)/sizeof(values[0]);i++) {
  gxlx2=family;e900_pm_timeout=values[i];before=mods;c=cancels;
  e900_pm_diag_event(99); assert(mods==before && cancels==c);
  e900_pm_diag_event(PM_SUSPEND_PREPARE);
  if(family && values[i]>=10 && values[i]<=120) {
   assert(mods==before+1);assert(expires==jiffies+values[i]*HZ);
  } else assert(mods==before);
  e900_pm_diag_event(PM_POST_SUSPEND);
  assert(cancels==c+family);
 }
 e900_pm_timeout_dump(0);assert(dumps==1 && states==1);
 return 0;
}
'''
    src = root / 'test.c'
    src.write_text(program)
    for standard in ['gnu89', 'gnu99']:
        subprocess.run([shutil.which('clang') or 'cc', '-std='+standard, '-Wall', '-Wextra', '-Werror', str(src), '-o', str(root/'test')], check=True)
        subprocess.run([str(root/'test')], check=True)
    print('PASS: actual PM diagnostic callbacks: default off, family/range guards, deadline, cancellation and dump; GNU89/99')
    print('PENDING: ARM compilation, actual timer execution and netconsole delivery during incomplete resume')
