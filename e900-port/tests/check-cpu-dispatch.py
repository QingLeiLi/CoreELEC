#!/usr/bin/env python3
"""Reject new unreviewed CPU dispatch in E900 patches before ARM compilation.

The initial baseline is a debt inventory, NOT a proof that old selectors are safe.
New/changed selectors require explicit review; duplicate additions are counted.
"""
from pathlib import Path
from collections import Counter
import importlib.util,json,re,sys
P=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('cpu_audit',P/'scripts/audit-cpu-dispatch.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
BASE=P/'config/cpu-dispatch-review.json'
def added_dispatch(patch,text):
 file=None;rows=[];added=[]
 for line in text.splitlines():
  if line.startswith('+++ b/'):
   file=line[6:];continue
  if not file or not file.endswith(('.c','.h')):continue
  if line.startswith('+') and not line.startswith('+++'):
   code=line[1:].strip()
   if code.startswith(('/*','*','//')):continue
   if m.TOKEN.search(code):rows.append((patch,file,re.sub(r'\s+','',code)))
 return rows
def current():
 out=[]
 for pkg in ['linux','media']:
  for p in sorted((P/'patches'/pkg).glob('*.patch')):out+=added_dispatch(pkg+'/'+p.name,p.read_text())
 return out
def unreviewed(actual,reviewed):return Counter(actual)-Counter(reviewed)
rows=current()
if '--record-initial-baseline' in sys.argv:
 assert not BASE.exists(),'Never overwrite the review ledger automatically; review new selectors explicitly.'
 BASE.write_text(json.dumps(dict(schema=1,meaning='Existing selector debt baseline plus centralized DI/VPP change. Presence is not hardware validation. New or changed CPU dispatch requires review; see CPU-DISPATCH-AUDIT-20261205.md.',entries=[dict(patch=a,path=b,code=c,count=n) for (a,b,c),n in sorted(Counter(rows).items())]),indent=2)+'\n')
reviewed=[]
for r in json.loads(BASE.read_text())['entries']:reviewed.extend([(r['patch'],r['path'],r['code'])]*r['count'])
delta=unreviewed(rows,reviewed)
assert not delta,'Unreviewed CPU dispatch; inspect domain and extend review ledger deliberately:\n'+'\n'.join(map(str,delta))
# Real scanner regression: changed threshold, another path, another patch or duplicate cannot hide.
base=added_dispatch('linux/test.patch','+++ b/drivers/test.c\n+if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {}')
assert len(base)==1
for changed in [added_dispatch('linux/test.patch','+++ b/drivers/test.c\n+if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12B)) {}'),added_dispatch('linux/new.patch','+++ b/drivers/test.c\n+if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {}'),added_dispatch('linux/test.patch','+++ b/drivers/other.c\n+if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {}'),base+base]:assert unreviewed(changed,base)
assert not added_dispatch('linux/test.patch','+++ b/drivers/test.c\n+/* cpu_after_eq(MESON_CPU_MAJOR_ID_G12A) */\n+int x=1;')
assert added_dispatch('linux/test.patch','+++ b/drivers/test.c\n+if (d->cpu_id >= __MESON_CPU_MAJOR_ID_G12A) {}')
assert added_dispatch('media/test.patch','+++ b/drivers/test.c\n+if (get_cpu_major_id() >= AM_MESON_CPU_MAJOR_ID_G12A) {}')
print(f'PASS: {len(rows)} existing CPU-related added lines accounted for; new dispatch/path/threshold/duplicate rejected')
print('Baseline includes pending historical debt; this is a regression guard, not a complete semantic or hardware proof.')
