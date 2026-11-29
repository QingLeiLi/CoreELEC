#!/usr/bin/env python3
"""Execute the real PM wrappers; no firmware calls or hardware sleep."""
import hashlib,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
PORT=Path(__file__).resolve().parents[1]
AUDIT=Path(os.environ.get('E900_AUDIT_ROOT',PORT.parent/'coreelec-audit'))
NAME='drivers/amlogic/pm/gx_pm.c'
def function(s,n):
 m=re.search(r'^static int '+n+r'\([^;]*?\)\s*\{',s,re.M);assert m
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]+'\n'
with tempfile.TemporaryDirectory(prefix='e900-pm-result-') as tmp:
 root=Path(tmp);row=next(x for x in json.loads((PORT/'tests/source-fixtures.json').read_text()) if x['path']==NAME)
 data=(AUDIT/'sources'/NAME.replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
 p=root/NAME;p.parent.mkdir(parents=True);p.write_bytes(data)
 subprocess.run(['git','apply',str(PORT/'patches/linux/0055-gxlx2-suspend-result.patch')],cwd=root,check=True)
 s=p.read_text();program=r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdarg.h>
typedef int suspend_state_t;
#define PM_SUSPEND_STANDBY 1
#define PM_SUSPEND_MEM 3
static int max_idle_lvl=1, result, calls, gxlx2;
static int is_meson_gxlx2_cpu(void){return gxlx2;}
static int arm_cpuidle_suspend(int level){assert(level==max_idle_lvl);calls++;return result;}
static void report(const char *fmt,...) __attribute__((format(printf,1,2)));
static void report(const char *fmt,...){(void)fmt;}
#define pr_info(...) report(__VA_ARGS__)
'''+function(s,'meson_gx_suspend')+function(s,'meson_gx_enter')+r'''
int main(void){
 int families, i, j, before;int errors[]={0,-EINVAL,-EOPNOTSUPP,-EIO};int states[]={PM_SUSPEND_MEM,PM_SUSPEND_STANDBY};
 for(families=0;families<2;families++)for(i=0;i<4;i++)for(j=0;j<2;j++){
  gxlx2=families;result=errors[i];before=calls;
  assert(meson_gx_enter(states[j])==(gxlx2?result:0));assert(calls==before+1);
 }
 before=calls;assert(meson_gx_enter(99)==-EINVAL);assert(calls==before);
 return 0;
}
'''
 c=root/'test.c';c.write_text(program)
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',str(c),'-o',str(root/'test')],check=True)
  subprocess.run([str(root/'test')],check=True)
 print('PASS: real GX suspend wrappers propagate GXLX2 firmware-entry errors; other CPUs and invalid-state behavior preserved')
 print('PENDING: ARM build and actual PSCI return/wakeup/display-resume diagnosis')
