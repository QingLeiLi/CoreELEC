from pathlib import Path
import importlib.util,json,struct,subprocess,tempfile
root=Path('e900-port');sp=importlib.util.spec_from_file_location('board',root/'scripts/validate-board.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
a=Path('../coreelec-audit/aml-env-burn-20261204/drivers__mmc__aml_emmc_partition.c').read_text();b=Path('../coreelec-audit/aml-env-burn-20261204/drivers__usb__gadget__v2_burning__v2_common__optimus_download.c').read_text()
def function(s,name):
 start=s.index(('static int '+name+'(') if name=='_assert_logic_partition_cap' else name+'(');start=s.rfind('\n',0,start)+1;opening=s.index('{',start);i=opening+1;depth=1
 while depth:depth+=(s[i]=='{')-(s[i]=='}');i+=1
 return s[start:i]
def rows(path):
 nodes=m.read_fdt(path.read_bytes());p=nodes['/partitions'];by={v['phandle']:v for v in nodes.values() if 'phandle' in v};out=[]
 for i in range(struct.unpack('>I',p['parts'])[0]):
  v=by[p['part-'+str(i)]];out.append((v['pname'].rstrip(b'\0').decode(),struct.unpack('>Q',v['size'])[0],struct.unpack('>I',v['mask'])[0]))
 return out
old=rows(Path('../aml-burn-work/base-dtbs/gxlx2_p291_1g.dtb'));new=rows(Path('../aml-burn-work/burner-fix-20261204/meson1.dtb'))
contract=json.loads((root/'firmware/aml/E900V21C-GXLX2.json').read_text());inh=[(x['name'],x['size'],x['flags']) for x in contract['mpt']['partitions'][:4]]
def array(name,items):return 'struct partitions '+name+'[32]={'+','.join('{"'+n+'",'+str(sz)+'ULL,0,'+str(f)+'}' for n,sz,f in items)+'};\n'
s='''#include <stdint.h>
#include <string.h>
#include <assert.h>
#define MAX_PART_COUNT 32
#define NAND_PART_SIZE_FULL UINT64_MAX
#define apt_info(...) ((void)0)
#define DWN_DBG(...) ((void)0)
#define DWN_ERR(...) ((void)0)
struct partitions {char name[16];uint64_t size,offset;unsigned mask_flags;};
struct _iptbl {struct partitions *partitions;unsigned count;};
struct partitions *part_table;
'''+function(a,'is_prio_partition')+'\n'+function(a,'compose_ept')+'\n'+function(b,'_assert_logic_partition_cap')+'\n'
s+=array('old',old)+array('new',new)+array('inh',inh)
s+='''int main(void){struct partitions a[32]={0},b[32]={0};struct _iptbl x={old,14},y={new,15},z={inh,4},first={a,0},second={b,0};compose_ept(&x,&z,&first);compose_ept(&y,&z,&second);assert(first.count==17&&second.count==17);assert(!memcmp(a,b,sizeof(a)));part_table=old;assert(_assert_logic_partition_cap("env",8388608)!=0);part_table=new;assert(_assert_logic_partition_cap("env",8388608)==0);assert(_assert_logic_partition_cap("env",4194304)!=0);return 0;}'''
with tempfile.TemporaryDirectory() as t:
 p=Path(t)/'test.c';p.write_text(s);subprocess.run(['clang','-std=gnu99','-Wall','-Werror',str(p),'-o',str(Path(t)/'test')],check=True);subprocess.run([str(Path(t)/'test')],check=True)
print('PASS: actual vendor logical guard fails old env/passes new; real compose_ept yields identical 17-entry geometry input')
