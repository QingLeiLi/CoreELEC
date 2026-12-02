#!/usr/bin/env python3
"""Validate actual WCN IRQ helper and balanced resume ordering; no hardware claim."""
from pathlib import Path
import tempfile,subprocess,shutil,re,os,hashlib,json
P=Path(__file__).resolve().parents[1]
A=Path(os.environ.get('E900_AUDIT_ROOT',P.parent/'coreelec-audit'))
def function(s,name):
 m=re.search(r'^static int '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;depth=1
 while depth:
  depth+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]
with tempfile.TemporaryDirectory(prefix='e900-wcn-irq-') as tmp:
 root=Path(tmp)
 for name in ['BSP/sleep/slp_mgr.c','BSP/sdio/sdiohal_main.c']:
  data=(A/'sources'/name.replace('/','__')).read_bytes()
  row=next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path']==name)
  assert hashlib.sha256(data).hexdigest()==row['sha256']
  f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
 for name in ['0003-gxlx2-wcn-wake-error-state.patch','0005-gxlx2-wcn-resume-irq-trigger.patch']:
  subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches/wireless'/name)],check=True,stdout=subprocess.PIPE)
 source=(root/'BSP/sdio/sdiohal_main.c').read_text();helper=function(source,'e900_restore_rx_irq_type');resume=function(source,'sdiohal_resume')
 # This exact IRQ enable site was unbalanced by neither the success nor error branch.
 a=resume.index('e900_irq_type_error = e900_restore_rx_irq_type(p_data);')
 b=resume.index('enable_irq(p_data->irq_num);',a)
 c=resume.index('if (e900_irq_type_error < 0)',b)
 d=resume.index('power_notify(chn, true)',c)
 assert a<b<c<d
 assert 'return' not in resume[a:b]
 assert 'return e900_irq_type_error;' in resume[c:d]
 assert resume.count('e900_restore_rx_irq_type(p_data)')==1
 program=r'''
#include <assert.h>
#define SDIOHAL_RX_EXTERNAL_IRQ 0
#define sdiohal_info(...) ((void)0)
struct sdiohal_data_t {int irq_type,irq_num;unsigned irq_trigger_type;};
static int family,calls,fail,seen_irq;static unsigned seen_type;
static int is_meson_gxlx2_cpu(void){return family;}
static int irq_set_irq_type(int irq,unsigned type){calls++;seen_irq=irq;seen_type=type;return fail;}
'''+helper+r'''
int main(void){
 struct sdiohal_data_t p;int f,t,n,e;
 p.irq_trigger_type=4;
 for(f=0;f<2;f++)for(t=0;t<3;t++)for(n=-1;n<=47;n+=24)for(e=-5;e<=0;e+=5){
  int expected=f&&t==0&&n>0;
  family=f;p.irq_type=t;p.irq_num=n;fail=e;calls=0;
  assert(e900_restore_rx_irq_type(&p)==(expected?e:0));
  assert(calls==expected);
  if(expected){assert(seen_irq==n);assert(seen_type==4);}
 }
 return 0;
}
'''
 cfile=root/'test.c';cfile.write_text(program)
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',str(cfile),'-o',str(root/'test')],check=True)
  subprocess.run([str(root/'test')],check=True)
 print('PASS: real IRQ helper applies requested type only on GXLX2/external/valid IRQ; error propagation and unmask ordering checked')
 print('PENDING: ARM build, normal-vs-resumed trigger register comparison and physical ACK recovery')
