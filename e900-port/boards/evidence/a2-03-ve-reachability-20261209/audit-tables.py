#!/usr/bin/env python3
"""Compile actual fixed-source PQ initializers; enumerate, never access hardware.
Usage: python3 audit-tables.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIRECTORY
"""
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

root = pathlib.Path(sys.argv[1]).resolve()
out = pathlib.Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
(out/'tables.json').unlink(missing_ok=True)
vecm = root / 'drivers/amlogic/media/enhancement/amvecm'
files = [vecm / n for n in ['amcm_regmap.h', 'reg_default_setting.h',
                            'pattern_detection_bar_settings.h']]
headers = [root / 'include/linux/amlogic/media/amvecm/cm.h', vecm / 'arch/vpp_regs.h', vecm / 'arch/ve_regs.h', vecm / 'arch/cm_regs.h']
structs = []
meta = []
for p in files:
    text = p.read_text()
    clean = re.sub(r'/\*.*?\*/|//[^\n]*', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)
    pattern = r'(?:static\s+)?struct\s+(am_regs_s|setting_regs_s)\s+(\w+)\s*(\[[^\]]*\])?\s*=\s*\{'
    for m in re.finditer(pattern, clean):
        # Only the VPP table is consumed by am_set_regmap; CVD2 uses another bus.
        if m[1] == 'setting_regs_s' and m[2] != 'colorbar_vpp_settings':
            continue
        start = m.end() - 1
        depth = 1
        end = start + 1
        while depth:
            depth += (clean[end] == '{') - (clean[end] == '}')
            end += 1
        declaration = clean[m.start():end] + ';'
        structs.append(declaration)
        meta.append({'name': m[2], 'array': bool(m[3]), 'path': str(p.relative_to(root)),
                     'line': clean[:m.start()].count('\n') + 1})
head = '\n'.join('#include ' + json.dumps(str(p)) for p in headers)
cpu_header = root / 'include/linux/amlogic/cpu_version.h'
head += '\n#include <stdbool.h>\n#include <stdint.h>\ntypedef uint32_t u32;\n'
head += '\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$', cpu_header.read_text(), re.M))
head += '\nstatic int cpu_after_eq(int id) { return 0x2a >= id; }\n'
for name, ident in [('tm2','TM2'),('g12a','G12A'),('g12b','G12B'),('sm1','SM1')]:
    head += 'static int is_meson_'+name+'_cpu(void) { return 0x2a == MESON_CPU_MAJOR_ID_'+ident+'; }\n'
head += 'static int is_meson_rev_a(void) { return 0; }\n'
helper = vecm / 'reg_helper.h'
helper_text = helper.read_text()
head += helper_text[helper_text.index('static inline bool cpu_after_eq_tm2b'):helper_text.index('static inline void WRITE_VPP_REG')]
# This pattern table uses the same am_reg_s entries with a shorter capacity.
pattern_header = (vecm / 'pattern_detection.h').read_text()
m = re.search(r'struct setting_regs_s\s*\{.*?\};', pattern_header, re.S)
assert m
head += '\n' + m[0]
# Resolve any named capacity using the real pattern header definition.
for line in pattern_header.splitlines():
    if line.startswith('#define '):
        head = line + '\n' + head
body = ['int main(void) { unsigned int i,j;']
for t in meta:
    n = t['name']
    body += ['for (j=0;j<' + ('sizeof('+n+')/sizeof('+n+'[0])' if t['array'] else '1') + ';j++) {',
             'struct ' + ('setting_regs_s' if n == 'colorbar_vpp_settings' else 'am_regs_s') + ' *p=&' + n + ('[j]' if t['array'] else '') + ';',
             'printf("T %s %u %u\\n", "'+n+'",j,p->length);',
             'if(p->length>sizeof(p->am_reg)/sizeof(p->am_reg[0])) return 2;',
             'for(i=0;i<p->length;i++) printf("R %s %u %u %u %u %u %u %u\\n", "'+n+'",j,i,p->am_reg[i].type,p->am_reg[i].addr,p->am_reg[i].mask,p->am_reg[i].val,offset_addr(p->am_reg[i].addr));', '}']
body += ['return 0; }']
source = '#include <stdio.h>\n' + head + '\n' + '\n'.join(structs + body)
(out/'actual-tables.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-pq-tables-') as d:
    exe = pathlib.Path(d)/'tables'
    subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-tables.c'),'-o',str(exe)],check=True)
    result = subprocess.check_output([str(exe)],text=True)
rows = []
tables = []
for line in result.splitlines():
    p = line.split()
    if p[0] == 'T': tables.append({'name':p[1],'index':int(p[2]),'length':int(p[3])})
    else: rows.append(dict(zip(['name','table_index','entry','type','addr','mask','value','offset_addr_gxlx2'],[p[1]]+list(map(int,p[2:])))))
# Direct VCBUS bus 10; bus 11 is mapped by the real helper for raw GXLX2.
report = {'files':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files+headers+[vecm/'pattern_detection.h', cpu_header, helper]},
          'declarations':meta,'tables':tables,'entries':rows,
          'direct_ve_matches':[r for r in rows if r['type']==10 and r['addr']==0x1da1],
          'offset_entries':[r for r in rows if r['type']==11],
          'offset_ve_matches':[r for r in rows if r['type']==11 and r['offset_addr_gxlx2']==0x1da1]}
(out/'tables.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: compiled actual tables:',len(tables),'instances,',len(rows),'entries;',len(report['direct_ve_matches']),'direct VE matches;',len(report['offset_ve_matches']),'VE matches after actual GXLX2 offset_addr')
