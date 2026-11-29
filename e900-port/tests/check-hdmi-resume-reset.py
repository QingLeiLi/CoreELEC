#!/usr/bin/env python3
"""Execute the patched final-reset wrapper, not firmware or live registers."""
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
NAME = 'drivers/amlogic/media/vout/hdmitx/hdmi_tx_20/hw/hdmi_tx_hw.c'


def function(text, name):
    m = re.search(r'^static (?:void|int) ' + name + r'\([^;]*?\)\s*\{', text, re.M)
    assert m, name
    start = text.index('{', m.start())
    end, depth = start + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[m.start():end] + '\n'


with tempfile.TemporaryDirectory(prefix='e900-hdmi-resume-') as tmp:
    root = Path(tmp)
    row = next(x for x in json.loads((PORT / 'tests/source-fixtures.json').read_text())
               if x['path'] == NAME)
    data = (AUDIT / 'sources' / NAME.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    target = root / NAME
    target.parent.mkdir(parents=True)
    target.write_bytes(data)
    old = target.read_text()
    subprocess.run(['git', 'apply', str(PORT / 'patches/linux/0056-gxlx2-hdmi-resume-reset-isolation.patch')],
                   cwd=root, check=True)
    new = target.read_text()
    # CoreELEC uses patch(1), whose context matching differs from git apply.
    # Require both engines to produce exactly the same source without fuzz.
    patch_root = root / 'patch-engine'
    patch_target = patch_root / NAME
    patch_target.parent.mkdir(parents=True)
    patch_target.write_bytes(data)
    with (PORT / 'patches/linux/0056-gxlx2-hdmi-resume-reset-isolation.patch').open() as patch_input:
        subprocess.run(['patch', '--batch', '--fuzz=0', '-d', str(patch_root), '-p1'],
                       stdin=patch_input, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert patch_target.read_text() == new
    # Compile the real CPU header in the source's actual initial include order.
    # The callback-only harness below supplies stdbool itself and cannot catch
    # a vendor header included before linux/types.h.
    header_name = 'include/linux/amlogic/cpu_version.h'
    header_row = next(x for x in json.loads((PORT / 'tests/source-fixtures.json').read_text())
                      if x['path'] == header_name)
    header_data = (AUDIT / 'sources' / header_name.replace('/', '__')).read_bytes()
    assert hashlib.sha256(header_data).hexdigest() == header_row['sha256']
    inc = root / 'header-probe'
    cpu_header = inc / 'linux/amlogic/cpu_version.h'
    cpu_header.parent.mkdir(parents=True)
    cpu_header.write_bytes(header_data)
    for name in ['module.h', 'version.h']:
        (inc / 'linux' / name).write_text('/* no implicit type definitions */\n')
    (inc / 'linux/types.h').write_text('#include <stdbool.h>\ntypedef unsigned int u32;\n')
    prefix = new[new.index('#include <linux/version.h>'):new.index('#include <linux/kernel.h>')]
    assert prefix.index('#include <linux/types.h>') < prefix.index('#include <linux/amlogic/cpu_version.h>')
    probe = root / 'header-probe.c'
    probe.write_text('#define CONFIG_AMLOGIC_CPU_VERSION 1\n' + prefix + '\nint main(void) { return 0; }\n')
    # Existing vendor int/unsigned comparisons are outside this include-order
    # check; retain type errors and all other warnings as errors.
    probe_cmd = [shutil.which('clang') or 'cc', '-std=gnu89', '-Wall', '-Wextra',
                 '-Werror', '-Wno-sign-compare', '-I', str(inc), '-fsyntax-only', str(probe)]
    subprocess.run(probe_cmd, check=True)
    bad_prefix = prefix.replace('#include <linux/amlogic/cpu_version.h>\n', '')
    probe.write_text('#define CONFIG_AMLOGIC_CPU_VERSION 1\n#include <linux/amlogic/cpu_version.h>\n'
                     + bad_prefix + '\nint main(void) { return 0; }\n')
    rejected = subprocess.run(probe_cmd, capture_output=True, text=True)
    assert rejected.returncode and 'unknown type name' in rejected.stderr, rejected.stderr
    # The actual reset sequence and every other control branch stay identical.
    assert function(old, 'hw_reset_dbg') == function(new, 'hw_reset_dbg')
    replacement = function(new, 'hdmitx_cntl').replace(
        'e900_hdmi_resume_reset(hdev);', 'hw_reset_dbg();\n\t\t\tpr_info(HW "swrstzreq\\n");')
    assert replacement == function(old, 'hdmitx_cntl')
    assert 'static bool gxlx2_resume_skip_reset;' in new  # defaults false
    program = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdarg.h>
#define MESON_CPU_ID_GXL 3
#define HW ""
#define READ_ONCE(x) (x)
struct hdmitx_dev { bool gxlx2_direct_hdmi; int chip_type; };
static bool soc, gxlx2_resume_skip_reset;
static int calls;
static bool is_meson_gxlx2_cpu(void) { return soc; }
static void hw_reset_dbg(void) { calls++; }
static void report(const char *fmt, ...) __attribute__((format(printf,1,2)));
static void report(const char *fmt, ...) { (void)fmt; }
#define pr_info(...) report(__VA_ARGS__)
''' + function(new, 'e900_hdmi_resume_reset') + r'''
int main(void) {
 struct hdmitx_dev dev;
 int cpu, direct, chip, skip, before;
 /* Default first, then all guard/knob combinations and an on->off toggle. */
 soc=true; dev.gxlx2_direct_hdmi=true; dev.chip_type=3;
 assert(!gxlx2_resume_skip_reset);
 e900_hdmi_resume_reset(&dev); assert(calls==1);
 for(cpu=0;cpu<2;cpu++) for(direct=0;direct<2;direct++)
 for(chip=0;chip<32;chip++) for(skip=0;skip<2;skip++) {
  soc=cpu;dev.gxlx2_direct_hdmi=direct;dev.chip_type=chip;
  gxlx2_resume_skip_reset=skip;before=calls;
  e900_hdmi_resume_reset(&dev);
  assert(calls-before == !(cpu && direct && chip==3 && skip));
 }
 soc=true;dev.gxlx2_direct_hdmi=true;dev.chip_type=3;
 gxlx2_resume_skip_reset=true;before=calls;e900_hdmi_resume_reset(&dev);
 assert(calls==before);
 gxlx2_resume_skip_reset=false;e900_hdmi_resume_reset(&dev);
 assert(calls==before+1);
 return 0;
}
'''
    c = root / 'test.c'
    c.write_text(program)
    for standard in ['gnu89', 'gnu99']:
        subprocess.run([shutil.which('clang') or 'cc', '-std=' + standard,
                        '-Wall', '-Wextra', '-Werror', str(c), '-o', str(root / 'test')], check=True)
        subprocess.run([str(root / 'test')], check=True)
    print('PASS: final reset isolation defaults off; 256 guard combinations, knob toggle, unchanged reset and all other control branches')
    print('PENDING: full ARM build and paired physical resume test; no black-screen fix claimed')
