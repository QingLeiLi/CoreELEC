from argparse import ArgumentParser
from pathlib import Path
import re, subprocess, tempfile
from struct import unpack_from
parser = ArgumentParser(description="Compare packed DI MIF writes with the GXLX2 vendor kernel")
parser.add_argument("kernel", type=Path, help="Fixed and patched CoreELEC Linux tree")
parser.add_argument("vendor_elf", type=Path, help="E900V22E Android 3.14.29 kernel ELF")
args = parser.parse_args()
di = args.kernel / "drivers/amlogic/media/deinterlace"
source=(di/'deinterlace_hw.c').read_text()
regs=(di/'register.h').read_text()
elf = args.vendor_elf.read_bytes()
# The branch at ffffffc00174903c loads the packed-mode repeat table. The
# reference formulas below follow the IF1 and IF2 writes in enable_di_post_2.
phoff=unpack_from('<Q',elf,32)[0]
width,count=unpack_from('<HH',elf,54)
addr=0xffffffc001b15a48
for i in range(count):
    kind,_,offset,virt,_,size,_,_=unpack_from('<IIQQQQQQ',elf,phoff+i*width)
    if kind == 1 and virt <= addr <= virt+size-36:
        patterns=unpack_from('<9I',elf,offset+addr-virt)
        break
else:
    raise RuntimeError('vendor table not mapped')
functions=[]
for n in (1,2):
    for name in (f'set_di_if{n}_fmt_more',f'set_di_if{n}_mif'):
        pattern=r'^static void '+name+r'\([^;]+?\n\{.*?^\}'
        functions.append(re.search(pattern,source,re.M|re.S).group())
table=re.search(r'^static const u32 vpat\[\].*?;',source,re.M).group()
reg_names=sorted(set(re.findall(r'\bDI_IF[12]_[A-Z_0-9]+', '\n'.join(functions))))
defines=[]
for name in reg_names:
    if name.endswith('GEN_REG3'):
        continue
    m=re.search(r'#define '+name+r'(?![A-Z0-9_])\s+\(*\s*(0x[0-9a-fA-F]+)',regs)
    defines.append(f'#define {name} {m.group(1)}')
fields=re.findall(r'\bmif->([a-zA-Z0-9_]+)', '\n'.join(functions))
stub='''#include <assert.h>
#include <stdio.h>
typedef unsigned u32;
static unsigned reg[16], value[16], nr;
static void DI_VSYNC_WR_MPEG_REG(unsigned addr, unsigned data)
{
 assert(nr < 16);
 reg[nr] = addr;
 value[nr++] = data;
}
struct DI_MIF_s {
'''+''.join(f'unsigned {f};\n' for f in sorted(set(fields)))+'};\n'
stub+='static const unsigned vendor_vpat[] = {'+', '.join(map(str,patterns))+'};\n'
main=r'''
int main(void)
{
 unsigned port, start, wide, urgent, hold, skip, i, tests=0;
 const unsigned widths[] = {720, 1280, 1920};
 const unsigned if1[] = {0x17e8,0x17e9,0x17ea,0x17eb,0x17ec,0x17ed,
                         0x17ee,0x17ef,0x17f0,0x17f1,0x17f3,0x17f4};
 const unsigned if2[] = {0x2010,0x2011,0x2012,0x2013,0x2014,0x2015,
                         0x2016,0x2017,0x2018,0x2019,0x201f,0x2020};
 for (port=1;port<=2;port++) for (start=0;start<4;start++)
 for (wide=0;wide<3;wide++) for (urgent=0;urgent<2;urgent++)
 for (hold=0;hold<4;hold++) for (skip=0;skip<9;skip++) {
   const unsigned *expected_reg=port==1 ? if1 : if2;
   unsigned width=widths[wide], end=start+width-1;
   struct DI_MIF_s mif={.luma_x_start0=start,.luma_x_end0=end,
                        .luma_y_end0=539,.canvas0_addr0=0xd2};
   unsigned vendor[]={0x02045701|(hold*4<<19)|(urgent<<28)|(urgent<<27),
                       0xd2,(end<<16)|start,539<<16,0,0,0,
                       vendor_vpat[skip],vendor_vpat[skip],0x00808000,
                       0x00320020,(width<<16)|((end>>1)-(start>>1)+1)};
   nr=0;
   if (port==1) set_di_if1_mif(&mif,urgent,hold*4,skip);
   else set_di_if2_mif(&mif,urgent,hold*4,skip);
   assert(nr==12);
   for (i=0;i<nr;i++) {
     const unsigned diff=i==0 ? 1u<<29 : i==10 && (start&1) ? 1u<<27 : 0;
     assert(reg[i]==expected_reg[i]);
     if ((value[i]^vendor[i])!=diff) { printf("port %u idx %u actual %x vendor %x expected mask %x\n",port,i,value[i],vendor[i],diff); return 2; }
   }
   tests++;
 }
 printf("PASS: %u packed IF1/IF2 setup cases against vendor disassembly formula\n", tests);
 return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'compare.c'
    p.write_text(stub+'\n'.join(defines)+'\n'+table+'\n'+'\n'.join(functions)+main)
    binary=Path(tmp)/'compare'
    subprocess.run(['cc','-std=gnu99','-Wall','-Wextra','-Werror',str(p),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
