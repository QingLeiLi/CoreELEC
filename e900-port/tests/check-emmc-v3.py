#!/usr/bin/env python3
"""Execute pinned V3 initialization/timing with the actual patched P291 descriptor.
Host MMIO model only: this does not validate electrical timing or ARM execution.
"""
from pathlib import Path
import hashlib, json, os, re, shutil, subprocess, tempfile
P = Path(__file__).resolve().parents[1]
A = Path(os.environ.get('E900_AUDIT_ROOT', P.parent/'coreelec-audit'))

def block(text, pattern):
    match = re.search(pattern, text, re.M)
    assert match, pattern
    start = text.index('{', match.start())
    end, depth = start+1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[match.start():end]

with tempfile.TemporaryDirectory(prefix='e900-v3-') as tmp:
    root = Path(tmp)
    def pinned(name):
        row = next(r for r in json.loads((P/'tests/source-fixtures.json').read_text()) if r['path'] == name)
        data = (A/'sources'/name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        file = root/name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return file
    old = pinned('drivers/amlogic/mmc/aml_sd_emmc.c')
    v3 = pinned('drivers/amlogic/mmc/aml_sd_emmc_v3.c')
    pinned('drivers/mmc/core/mmc.c')
    header = pinned('include/linux/amlogic/sd.h').read_text()
    for patch in ['0060-gxlx2-emmc-resume-result.patch', '0063-gxlx2-emmc-v3-contract.patch']:
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-d', str(root), '-i', str(P/'patches/linux'/patch)],
                       check=True, stdout=subprocess.PIPE)
    old, source = old.read_text(), v3.read_text()
    data = block(old, r'^static struct meson_mmc_data mmc_data_gxlx2 =')+';\n'
    # Same parameters as the established old-address V3 family, distinct identity.
    reference = block(old, r'^static struct meson_mmc_data mmc_data_gxlx =')
    assert data.rstrip(';\n') == reference.replace('mmc_data_gxlx =', 'mmc_data_gxlx2 =').replace('MMC_CHIP_GXLX,', 'MMC_CHIP_GXLX2,')
    assert re.search(r'compatible = "amlogic, meson-mmc-gxlx2",\s*\.data = &mmc_data_gxlx2', old)
    assert re.search(r'if \(host->data->chip_type >= MMC_CHIP_TXLX\)\s*host->ctrl_ver = 3;', old)
    assert 'meson_mmc_set_ios_v3' in old and 'meson_mmc_clk_init_v3(host)' in old
    error = source.index('e900-emmc: first-error layout=3')
    assert source.rfind('!host->error_flag && !host->is_tunning', 0, error) > 0
    assert error < source.index('delay2 = readl(host->base + SD_EMMC_DELAY2_V3);', error)
    types = '\n'.join(block(header, r'^'+kind+' '+name+r'\s*\{')+';' for kind,name in [
        ('enum','mmc_chip_e'), ('struct','mmc_phase'), ('struct','para_e'), ('struct','meson_mmc_data'),
        ('struct','sd_emmc_clock_v3'), ('struct','sd_emmc_adjust_v3'), ('struct','sd_emmc_config')])
    defines = '\n'.join(re.findall(r'^#define SD_EMMC_(?:CLOCK_V3|DELAY1_V3|DELAY2_V3|ADJUST_V3|CFG|STATUS|IRQ_EN|IRQ_ALL)\s+[^\n]+', header, re.M))
    program = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t u32;
typedef uint8_t u8;
''' + types+'\n'+defines+'\n'+data+r'''
struct mmc_host {int unused;};
struct amlsd_host {unsigned char *base;struct meson_mmc_data *data;struct mmc_host *mmc;};
struct amlsd_platform {struct amlsd_host *host;u32 co_phase,calc_f,clk_lay,adj,tx_delay,clkc;const char *pinname;};
static int tree_error;
static int aml_emmc_clktree_init(struct amlsd_host *h){(void)h;return tree_error;}
static u32 readl(void *p){return *(u32 *)p;}
static void writel(u32 v,void *p){*(u32 *)p=v;}
static int aml_card_type_mmc(struct amlsd_platform *p){(void)p;return 1;}
static int aml_card_type_non_sdio(struct amlsd_platform *p){(void)p;return 0;}
static int aml_fixdiv_calc(unsigned *v,void *layout){(void)layout;*v=0;return 0;}
#define pr_info(...) ((void)0)
#define pr_debug(...) ((void)0)
#define MMC_TIMING_LEGACY 0
#define MMC_TIMING_MMC_HS 1
#define MMC_TIMING_SD_HS 2
#define MMC_TIMING_UHS_SDR104 6
#define MMC_TIMING_UHS_DDR50 7
#define MMC_TIMING_MMC_DDR52 8
#define MMC_TIMING_MMC_HS200 9
#define MMC_TIMING_MMC_HS400 10
''' + block(source, r'^int meson_mmc_clk_init_v3\(')+'\n'+block(source, r'^static void aml_sd_emmc_set_timing_v3\(')+r'''
int main(void) {
 u32 regs[64];struct mmc_host mmc={0};
 struct amlsd_host host={(unsigned char *)regs,&mmc_data_gxlx2,&mmc};
 struct amlsd_platform p={0};struct sd_emmc_config *cfg;
 p.host=&host;
 assert(mmc_data_gxlx2.chip_type==0x2a && mmc_data_gxlx2.chip_type>=MMC_CHIP_TXLX);
 assert(mmc_data_gxlx2.port_c_base==0xd0074000 && mmc_data_gxlx2.clksrc_base==0xc883c25c);
 memset(regs,0xff,sizeof(regs));assert(meson_mmc_clk_init_v3(&host)==0);
 assert(regs[SD_EMMC_CLOCK_V3/4]==0x1000033c); /* Factory disassembly value. */
 assert(regs[SD_EMMC_DELAY1_V3/4]==0 && regs[SD_EMMC_DELAY2_V3/4]==0 && regs[SD_EMMC_ADJUST_V3/4]==0);
 cfg=(struct sd_emmc_config *)&regs[SD_EMMC_CFG/4];
 assert(!cfg->ddr && cfg->bus_width==0);
 /* Exercise real DDR branch, including divider and V3 always-on retention. */
 aml_sd_emmc_set_timing_v3(&p,MMC_TIMING_MMC_DDR52);
 assert(cfg->ddr && (regs[0]&0x10000000) && (regs[0]&0x3f)==30);
 assert(((regs[0]>>8)&3)==2);
 /* Production set_ios resets the divider before each timing change. */
 assert(meson_mmc_clk_init_v3(&host)==0);
 aml_sd_emmc_set_timing_v3(&p,MMC_TIMING_MMC_HS);
 assert(!cfg->ddr && ((regs[0]>>8)&3)==3);
 assert(meson_mmc_clk_init_v3(&host)==0);
 aml_sd_emmc_set_timing_v3(&p,MMC_TIMING_LEGACY);
 assert(!cfg->ddr && regs[0]==0x1000033c);
 tree_error=-5;assert(meson_mmc_clk_init_v3(&host)==-5);
 return 0;
}
'''
    c = root/'test.c'
    c.write_text(program)
    for standard in ['gnu89','gnu99']:
        subprocess.run([shutil.which('clang') or 'cc', '-std='+standard, '-Wall', '-Wextra', '-Werror',
                        str(c), '-o', str(root/'test')], check=True)
        subprocess.run([str(root/'test')], check=True)
print('PASS: pinned V3 init matches factory CLOCK 0x1000033c; real DDR/HS/legacy timing, error return, descriptor and pre-retune snapshot')
print('PENDING: ARM build and physical 50MHz eight-bit DDR cold boot/read/write/resume')
