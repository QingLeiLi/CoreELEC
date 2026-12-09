#!/usr/bin/env python3
"""Run actual PQ initializer and SR-close block with mocked calls/MMIO, no device.
Usage: audit-lifecycle.py EFFECTIVE_KERNEL_ROOT OUTPUT_DIR
"""
import gzip,hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
(out/'trace.txt.gz').unlink(missing_ok=True)
vecm=root/'drivers/amlogic/media/enhancement/amvecm'
pq=(vecm/'amvecm.c').read_text();hw=(root/'drivers/amlogic/media/video_sink/video_hw.c').read_text()
def function(text,name):
    start=text.index('void '+name+'(');opening=text.index('{',start);depth=1;end=opening+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]
f=function(pq,'init_pq_setting')
a=hw.index('/*auto disable sr when video off*/');b=hw.index('\n\tif (layer->dispbuf',a);close=hw[a:b]
cpu=root/'include/linux/amlogic/cpu_version.h'
head='#include <stdio.h>\n#include <stdbool.h>\n#include <stdint.h>\n'
head+='\n'.join(re.findall(r'^#define MESON_CPU_MAJOR_ID_\w+\s+0x[0-9a-fA-F]+.*$',cpu.read_text(),re.M))+'\n'
for p in [vecm/'arch/vpp_regs.h',vecm/'arch/ve_regs.h',vecm/'arch/cm_regs.h']:
    head+='#include '+json.dumps(str(p))+'\n'
head+='int cpu_id,lcd,pq_cfg;\n#define PQ_TV 1\n#define PQ_BOX 0\n'
head+='int cpu_after_eq(int id){return cpu_id>=id;}\nint vinfo_lcd_support(void){return lcd;}\n'
for n,ident in [('gxtvbb','GXTVBB'),('txl','TXL'),('txlx','TXLX'),('txhd','TXHD'),('tl1','TL1'),('tm2','TM2'),('g12a','G12A'),('g12b','G12B'),('sm1','SM1'),('gxlx','GXLX')]:
    head+='int is_meson_'+n+'_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_'+ident+';}\n'
head+='int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}\n'
for n in ['ai_detect_scene_init','adaptive_param_init','sr_init_config','dnlp_init_config','def_hdr_sdr_mode','hdr_hist_config_int','amve_sharpness_init','dnlp_alg_param_init']:
    head+='void '+n+'(void){puts("call '+n+'");}\n'
for n in ['init_pq_control','cm_init_config','lc_init','vpp_pq_ctrl_config']:
    head+='void '+n+'(int v){printf("call '+n+' %d\\n",v);}\n'
head+='void write_reg(unsigned r,unsigned v){printf("write %x %x\\n",r,v);}\n'
head+='void write_bits(unsigned r,unsigned v,int s,int w){printf("bits %x %x %d %d\\n",r,v,s,w);}\n'
head+='#define WRITE_VPP_REG(r,v) write_reg(r,v)\n#define VSYNC_WRITE_VPP_REG(r,v) write_reg(r,v)\n#define VSYNC_WR_MPEG_REG(r,v) write_reg(r,v)\n#define WRITE_VPP_REG_BITS(r,v,s,w) write_bits(r,v,s,w)\n'
source=head+f+'\nvoid close_sr(void){'+close+'}\nint main(void){for(cpu_id=0;cpu_id<128;cpu_id++)for(lcd=0;lcd<2;lcd++){printf("case %x %d init\\n",cpu_id,lcd);init_pq_setting();printf("case %x %d close\\n",cpu_id,lcd);close_sr();}return 0;}\n'
(out/'actual-lifecycle.c').write_text(source)
with tempfile.TemporaryDirectory(prefix='e900-sr-lifecycle-') as d:
    exe=pathlib.Path(d)/'test'
    subprocess.run([shutil.which('clang') or 'cc','-std=c99','-Wall','-Werror',str(out/'actual-lifecycle.c'),'-o',str(exe)],check=True)
    trace=subprocess.check_output([str(exe)],text=True)
cases={};key=None
for line in trace.splitlines():
    if line.startswith('case '):key=line;cases[key]=[]
    else:cases[key].append(line)
for lcd in [0,1]:
    init=cases[f'case 2a {lcd} init'];assert init==[f'call init_pq_control {lcd}','call ai_detect_scene_init','call adaptive_param_init'],init
    assert cases[f'case 2a {lcd} close']==['write 1d91 0','write 1d92 0']
    assert cases[f'case 21 {lcd} init']==init
for c in ['23','24']:
    assert cases[f'case {c} 0 close']==[]
(out/'trace.txt.gz').write_bytes(gzip.compress(trace.encode(), mtime=0))
files=[vecm/'amvecm.c',root/'drivers/amlogic/media/video_sink/video_hw.c',cpu,vecm/'arch/vpp_regs.h',vecm/'arch/ve_regs.h',vecm/'arch/cm_regs.h']
(out/'model.json').write_text(json.dumps(dict(files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},cases=len(cases),gxlx2_init=cases['case 2a 0 init'],gxlx2_close=cases['case 2a 0 close'],boundary='Direct function/block effects only; child calls and MMIO mocked. No actual RDMA, physical capability or safe-access proof.'),indent=2)+'\n')
print('PASS: actual PQ function and SR-close block,',len(cases),'cases; GXLX2 skips SR initialization and closes only VPP controls')
