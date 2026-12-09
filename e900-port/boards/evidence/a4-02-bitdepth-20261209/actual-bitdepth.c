#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
#define MESON_CPU_MAJOR_ID_M8B		0x1B
#define MESON_CPU_MAJOR_ID_GXBB		0x1F
#define MESON_CPU_MAJOR_ID_GXTVBB	0x20
#define MESON_CPU_MAJOR_ID_GXL		0x21
#define MESON_CPU_MAJOR_ID_GXM		0x22
#define MESON_CPU_MAJOR_ID_TXL		0x23
#define MESON_CPU_MAJOR_ID_TXLX		0x24
#define MESON_CPU_MAJOR_ID_AXG		0x25
#define MESON_CPU_MAJOR_ID_GXLX		0x26
#define MESON_CPU_MAJOR_ID_TXHD		0x27
#define MESON_CPU_MAJOR_ID_G12A		0x28
#define MESON_CPU_MAJOR_ID_G12B		0x29
#define MESON_CPU_MAJOR_ID_GXLX2		0x2A
#define MESON_CPU_MAJOR_ID_SM1		0x2B
#define MESON_CPU_MAJOR_ID_TL1		0x2E
#define MESON_CPU_MAJOR_ID_TM2		0x2F
#define MESON_CPU_MAJOR_ID_SC2		0x32
#define MESON_CPU_MAJOR_ID_T5		0x34
#define MESON_CPU_MAJOR_ID_T5D		0x35
#define MESON_CPU_MAJOR_ID_T7		0x36
#define MESON_CPU_MAJOR_ID_S4		0x37
#include "/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/cpu-followup-20261209/kernel/drivers/amlogic/media/enhancement/amvecm/arch/vpp_regs.h"
#include "/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/cpu-followup-20261209/kernel/drivers/amlogic/media/enhancement/amvecm/arch/vpp_dolbyvision_regs.h"
#include "/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/cpu-followup-20261209/kernel/drivers/amlogic/media/enhancement/amvecm/bitdepth.h"

u32 regs[65536];int cpu_id,profile,writes;u32 last_addr;
int cpu_after_eq(int id){return cpu_id>=id;}
int is_meson_gxm_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXM;}
int is_meson_txlx_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXLX;}
int is_meson_txhd_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXHD;}
int is_meson_g12a_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_G12A;}
int is_meson_g12b_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_G12B;}

void wr(u32 r,u32 x){regs[r]=x;last_addr=r;writes++;}
void rmw(u32 r,u32 x,unsigned s,unsigned w){u32 m=(u32)(((1ULL<<w)-1)<<s);wr(r,(regs[r]&~m)|((x<<s)&m));}
#define WRITE_VPP_REG(r,x) wr(r,x)
#define WRITE_VPP_REG_BITS(r,x,s,w) rmw(r,x,s,w)
#define WRITE_VCBUS_REG(r,x) wr(r,x)
#define WRITE_VCBUS_REG_BITS(r,x,s,w) rmw(r,x,s,w)
void vpp_set_12bit_datapath2(void){profile=122;}
void vpp_set_10bit_datapath1(void){profile=10;}
void vpp_set_12bit_datapath_g12a(void){profile=123;}
void vpp_set_pre_u2s(enum data_conv_mode_e conv_mode)
{
	/*U12-->U10*/
	if (conv_mode == U12_TO_U10)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA0, 0x2000, 16, 14);
	/*U12-->S12*/
	else if (conv_mode == U12_TO_S12)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA0, 0x800, 16, 14);
	else
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA0, 0, 16, 14);
}
void vpp_set_post_u2s(enum data_conv_mode_e conv_mode)
{
	/*U12-->U10*/
	if (conv_mode == U12_TO_U10)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA1, 0x2000, 16, 14);
	/*U12-->S12*/
	else if (conv_mode == U12_TO_S12)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA1, 0x800, 16, 14);
	else
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA1, 0, 16, 14);
}
void vpp_set_pre_s2u(enum data_conv_mode_e conv_mode)
{
	/*U10-->U12*/
	if (conv_mode == U10_TO_U12)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA0, 0x2000, 0, 14);
	/*S12-->U12*/
	else if (conv_mode == S12_TO_U12)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA0, 0x800, 0, 14);
	else
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA0, 0, 0, 14);
}
void vpp_set_post_s2u(enum data_conv_mode_e conv_mode)
{
	/*U10-->U12*/
	if (conv_mode == U10_TO_U12)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA1, 0x2000, 0, 14);
	/*S12-->U12*/
	else if (conv_mode == S12_TO_U12)
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA1, 0x800, 0, 14);
	else
		WRITE_VPP_REG_BITS(VPP_DAT_CONV_PARA1, 0, 0, 14);
}
void vpp_vd1_if_bits_mode(enum vd_if_bits_mode_e bits_mode)
{
	u32 reg = ((is_meson_g12a_cpu() ||
		is_meson_g12b_cpu()) ?
		G12_VD1_IF0_GEN_REG3 :
		VD1_IF0_GEN_REG3);
	WRITE_VPP_REG_BITS(reg, (bits_mode & 0x3), 8, 2);
}
void vpp_vd2_if_bits_mode(enum vd_if_bits_mode_e bits_mode)
{
	u32 reg = ((is_meson_g12a_cpu() ||
		is_meson_g12b_cpu()) ?
		G12_VD2_IF0_GEN_REG3 :
		VD2_IF0_GEN_REG3);
	WRITE_VPP_REG_BITS(reg, (bits_mode & 0x3), 8, 2);
}
void probe(void){	if (is_meson_txlx_cpu()) {
		vpp_set_12bit_datapath2();
		/*post matrix 12bit yuv2rgb*/
		/* mtx_sel_dbg |= 1 << VPP_MATRIX_2; */
		/* amvecm_vpp_mtx_debug(mtx_sel_dbg, 1);*/
		WRITE_VPP_REG(VPP_MATRIX_PROBE_POS, 0x1fff1fff);
	} else if (is_meson_txhd_cpu())
		vpp_set_10bit_datapath1();
	else if (is_meson_g12a_cpu() || is_meson_g12b_cpu())
		vpp_set_12bit_datapath_g12a();}
void fallback(void){	if (is_meson_gxm_cpu()) {
		WRITE_VCBUS_REG_BITS(VIU_MISC_CTRL1, 0xff, 16, 8);
		WRITE_VCBUS_REG(VPP_DOLBY_CTRL, 0x22000);
		/*
		 *default setting is black for dummy data1& dumy data0,
		 *for dummy data1 the y/cb/cr data width is 10bit on gxm,
		 *for dummy data the y/cb/cr data width is 8bit but
		 *vpp_dummy_data will be left shift 2bit auto on gxm!!!
		 */
		WRITE_VCBUS_REG(VPP_DUMMY_DATA1, 0x1020080);
		WRITE_VCBUS_REG(VPP_DUMMY_DATA, 0x42020);
	} else if (is_meson_txlx_cpu() ||
		cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {
		/*black 10bit*/
		WRITE_VCBUS_REG(VPP_DUMMY_DATA, 0x4080200);
	}}

int main(void){int c,seed,helper,mode;u32 seeds[]={0,0xffffffff,0x08000800,0x20002000};
for(c=0;c<128;c++)for(seed=0;seed<4;seed++){
cpu_id=c;regs[0x1a07]=regs[0x1d93]=regs[0x1d94]=regs[0x1d95]=seeds[seed];profile=writes=0;probe();fallback();
printf("P %x %x %d %x %x %x %x\n",c,seeds[seed],profile,regs[0x1a07],regs[0x1d93],regs[0x1d94],regs[0x1d95]);}
cpu_id=0x2a;
for(helper=0;helper<4;helper++)for(mode=0;mode<5;mode++)for(seed=0;seed<4;seed++){
regs[0x1d94]=regs[0x1d95]=seeds[seed];writes=0;
switch(helper){case 0:vpp_set_pre_u2s(mode);break;case 1:vpp_set_post_u2s(mode);break;case 2:vpp_set_pre_s2u(mode);break;case 3:vpp_set_post_s2u(mode);break;}
printf("C %d %d %x %x %x %x\n",helper,mode,seeds[seed],last_addr,regs[0x1d94],regs[0x1d95]);}
{int cpus[]={0x21,0x2a,0x28,0x29};for(c=0;c<4;c++)for(helper=0;helper<2;helper++)for(mode=0;mode<4;mode++){
cpu_id=cpus[c];writes=0;if(helper==0)vpp_vd1_if_bits_mode(mode);else vpp_vd2_if_bits_mode(mode);
printf("M %x %d %d %x\n",cpu_id,helper,mode,last_addr);}}
return 0;}
