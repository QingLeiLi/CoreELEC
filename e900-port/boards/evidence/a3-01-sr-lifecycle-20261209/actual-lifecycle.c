#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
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
#include "/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/cpu-followup-20261209/kernel/drivers/amlogic/media/enhancement/amvecm/arch/ve_regs.h"
#include "/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/cpu-followup-20261209/kernel/drivers/amlogic/media/enhancement/amvecm/arch/cm_regs.h"
int cpu_id,lcd,pq_cfg;
#define PQ_TV 1
#define PQ_BOX 0
int cpu_after_eq(int id){return cpu_id>=id;}
int vinfo_lcd_support(void){return lcd;}
int is_meson_gxtvbb_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXTVBB;}
int is_meson_txl_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXL;}
int is_meson_txlx_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXLX;}
int is_meson_txhd_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXHD;}
int is_meson_tl1_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TL1;}
int is_meson_tm2_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TM2;}
int is_meson_g12a_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_G12A;}
int is_meson_g12b_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_G12B;}
int is_meson_sm1_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_SM1;}
int is_meson_gxlx_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXLX;}
int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}
void ai_detect_scene_init(void){puts("call ai_detect_scene_init");}
void adaptive_param_init(void){puts("call adaptive_param_init");}
void sr_init_config(void){puts("call sr_init_config");}
void dnlp_init_config(void){puts("call dnlp_init_config");}
void def_hdr_sdr_mode(void){puts("call def_hdr_sdr_mode");}
void hdr_hist_config_int(void){puts("call hdr_hist_config_int");}
void amve_sharpness_init(void){puts("call amve_sharpness_init");}
void dnlp_alg_param_init(void){puts("call dnlp_alg_param_init");}
void init_pq_control(int v){printf("call init_pq_control %d\n",v);}
void cm_init_config(int v){printf("call cm_init_config %d\n",v);}
void lc_init(int v){printf("call lc_init %d\n",v);}
void vpp_pq_ctrl_config(int v){printf("call vpp_pq_ctrl_config %d\n",v);}
void write_reg(unsigned r,unsigned v){printf("write %x %x\n",r,v);}
void write_bits(unsigned r,unsigned v,int s,int w){printf("bits %x %x %d %d\n",r,v,s,w);}
#define WRITE_VPP_REG(r,v) write_reg(r,v)
#define VSYNC_WRITE_VPP_REG(r,v) write_reg(r,v)
#define VSYNC_WR_MPEG_REG(r,v) write_reg(r,v)
#define WRITE_VPP_REG_BITS(r,v,s,w) write_bits(r,v,s,w)
void init_pq_setting(void)
{
	int bitdepth;

	if (vinfo_lcd_support())
		init_pq_control(PQ_TV);
	else
		init_pq_control(PQ_BOX);

	/*ai pq interface*/
	ai_detect_scene_init();
	adaptive_param_init();

	if (is_meson_gxtvbb_cpu() || is_meson_txl_cpu() ||
		is_meson_txlx_cpu() || is_meson_txhd_cpu() ||
		is_meson_tl1_cpu() || is_meson_tm2_cpu())
		goto tvchip_pq_setting;
	else if (is_meson_g12a_cpu() || is_meson_g12b_cpu() ||
		is_meson_sm1_cpu()) {
		bitdepth = 12;
		/*confirm with vlsi-Lunhai.Chen, for G12A/G12B,
		 *VPP_GCLK_CTRL1 must enable
		 */
		WRITE_VPP_REG_BITS(VPP_GCLK_CTRL1, 0xf, 0, 4);
		sr_init_config();
		dnlp_init_config();
		cm_init_config(bitdepth);
		/*dnlp off*/
		WRITE_VPP_REG_BITS(VPP_VE_ENABLE_CTRL, 0,
				   DNLP_EN_BIT, DNLP_EN_WID);
		/*sr0  chroma filter bypass*/
		WRITE_VPP_REG(SRSHARP0_SHARP_SR2_CBIC_HCOEF0,
			      0x4000);
		WRITE_VPP_REG(SRSHARP0_SHARP_SR2_CBIC_VCOEF0,
			      0x4000);

		/*kernel sdr2hdr match uboot setting*/
		def_hdr_sdr_mode();
		vpp_pq_ctrl_config(pq_cfg);
	}
	return;

tvchip_pq_setting:
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_TL1)) {
		if (is_meson_tl1_cpu())
			bitdepth = 10;
		else if (is_meson_tm2_cpu())
			bitdepth = 12;
		else
			bitdepth = 12;

		sr_init_config();
		dnlp_init_config();
		cm_init_config(bitdepth);
		/*lc init*/
		lc_init(bitdepth);

		if (cpu_after_eq(MESON_CPU_MAJOR_ID_TM2))
			hdr_hist_config_int();
	}

	/* enable vadj1 by default */
	if ((meson_vpp_has_g12a_layout()))
		WRITE_VPP_REG_BITS(VPP_VADJ1_MISC, 1, 0, 1);
	else
		VSYNC_WRITE_VPP_REG(VPP_VADJ_CTRL, 0xd);

	/*probe close sr0 peaking for switch on video*/
	WRITE_VPP_REG_BITS(VPP_SRSHARP0_CTRL, 1, 0, 1);
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_TL1)) {
		WRITE_VPP_REG_BITS(VPP_SRSHARP1_CTRL, 0, 0, 1);
		/*VPP_VADJ1_MISC bit1: minus black level enable for vadj1*/
		WRITE_VPP_REG_BITS(VPP_VADJ1_MISC, 1, 1, 1);
	} else
		WRITE_VPP_REG_BITS(VPP_SRSHARP1_CTRL, 1, 0, 1);
	/*default dnlp off*/
	WRITE_VPP_REG_BITS(SRSHARP0_PK_NR_ENABLE,
			   0, 1, 1);
	WRITE_VPP_REG_BITS(SRSHARP1_PK_NR_ENABLE,
			   0, 1, 1);
	WRITE_VPP_REG_BITS(VPP_VE_ENABLE_CTRL, 0, DNLP_EN_BIT, DNLP_EN_WID);
	/*end*/
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_TXL)) {
		WRITE_VPP_REG_BITS(SRSHARP1_PK_FINALGAIN_HP_BP,
				   2, 16, 2);

		/*sr0 sr1 chroma filter bypass*/
		WRITE_VPP_REG(SRSHARP0_SHARP_SR2_CBIC_HCOEF0,
			      0x4000);
		WRITE_VPP_REG(SRSHARP0_SHARP_SR2_CBIC_VCOEF0,
			      0x4000);
		WRITE_VPP_REG(SRSHARP1_SHARP_SR2_CBIC_HCOEF0,
			      0x4000);
		WRITE_VPP_REG(SRSHARP1_SHARP_SR2_CBIC_VCOEF0,
			      0x4000);
	}
	if (is_meson_gxlx_cpu())
		amve_sharpness_init();

	/*dnlp alg parameters init*/
	dnlp_alg_param_init();
	vpp_pq_ctrl_config(pq_cfg);
}
void close_sr(void){/*auto disable sr when video off*/
	if (!is_meson_txl_cpu() &&
	    !is_meson_txlx_cpu()) {
		VSYNC_WR_MPEG_REG(VPP_SRSHARP0_CTRL, 0);
		VSYNC_WR_MPEG_REG(VPP_SRSHARP1_CTRL, 0);
	}
}
int main(void){for(cpu_id=0;cpu_id<128;cpu_id++)for(lcd=0;lcd<2;lcd++){printf("case %x %d init\n",cpu_id,lcd);init_pq_setting();printf("case %x %d close\n",cpu_id,lcd);close_sr();}return 0;}
