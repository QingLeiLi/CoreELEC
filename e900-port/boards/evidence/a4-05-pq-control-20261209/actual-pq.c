#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8;typedef uint32_t u32;typedef int16_t s16;
#define BIT(x) (1U<<(x))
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
struct pq_ctrl_s {
	u8 sharpness0_en;
	u8 sharpness1_en;
	u8 dnlp_en;
	u8 cm_en;
	u8 vadj1_en;
	u8 vd1_ctrst_en;
	u8 vadj2_en;
	u8 post_ctrst_en;
	u8 wb_en;
	u8 gamma_en;
	u8 lc_en;
	u8 black_ext_en;
	u8 chroma_cor_en;
	u8 reserved;
};
enum dv_pq_ctl_e {
	DV_PQ_BYPASS = 0,
	DV_PQ_CERT,
	DV_PQ_REC,
};

struct vframe_s;
struct am_reg_s {u32 type,addr,mask,val;};
struct pq_ctrl_s pq_cfg,dv_cfg_bypass;int dv_pq_bypass,cpu_id,dnlp_en,cm_en,gamma_en,lc_en;
u32 regs[65536],vecm_latch_flag;
struct {u32 vadj1_en,vadj2_en;} vdj_mode_s;
s16 saturation_ma,saturation_mb,saturation_ma_shift,saturation_mb_shift;
int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}
int is_meson_tl1_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TL1;}
int is_meson_tm2_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TM2;}
void wr(u32 r,u32 v){regs[r]=v;}
void bits(u32 r,u32 v,unsigned s,unsigned n){u32 mask=((1U<<n)-1)<<s;wr(r,(regs[r]&~mask)|((v<<s)&mask));}
#define VSYNC_WRITE_VPP_REG(r,v) wr(r,v)
#define VSYNC_WRITE_VPP_REG_BITS(r,v,s,n) bits(r,v,s,n)
#define READ_VPP_REG_BITS(r,s,n) ((regs[r]>>(s))&((1U<<(n))-1))
#define pr_amve_dbg(...) ((void)0)
#define pr_amvecm_dbg(...) ((void)0)
void ve_enable_dnlp(void){} void ve_disable_dnlp(void){} void amcm_enable(void){} void amcm_disable(void){}
void amvecm_wb_enable(int x){} void lc_disable(void){}
#define FLAG_VADJ_EN            BIT(9)
int vpp_pq_ctrl_config(struct pq_ctrl_s pq_cfg)
{
	VSYNC_WRITE_VPP_REG_BITS(
		SRSHARP0_PK_NR_ENABLE,
		pq_cfg.sharpness0_en, 1, 1);

	VSYNC_WRITE_VPP_REG_BITS(
		SRSHARP1_PK_NR_ENABLE,
		pq_cfg.sharpness1_en, 1, 1);

	if (pq_cfg.dnlp_en) {
		ve_enable_dnlp();
		dnlp_en = 1;
	} else {
		ve_disable_dnlp();
		dnlp_en = 0;
	}

	if (pq_cfg.cm_en) {
		amcm_enable();
		cm_en = 1;
	} else {
		amcm_disable();
		cm_en = 0;
	}

	if ((meson_vpp_has_g12a_layout()))
		VSYNC_WRITE_VPP_REG_BITS(
			VPP_VADJ1_MISC,
			pq_cfg.vadj1_en, 0, 1);
	else
		VSYNC_WRITE_VPP_REG_BITS(
			VPP_VADJ_CTRL,
			pq_cfg.vadj1_en, 0, 1);

	VSYNC_WRITE_VPP_REG_BITS(
		VPP_VD1_RGB_CTRST,
		pq_cfg.vd1_ctrst_en, 1, 1);

	if ((meson_vpp_has_g12a_layout()))
		VSYNC_WRITE_VPP_REG_BITS(
			VPP_VADJ2_MISC,
			pq_cfg.vadj2_en, 0, 1);
	else
		VSYNC_WRITE_VPP_REG_BITS(
			VPP_VADJ_CTRL,
			pq_cfg.vadj2_en, 2, 1);

	VSYNC_WRITE_VPP_REG_BITS(
		VPP_POST_RGB_CTRST,
		pq_cfg.post_ctrst_en, 1, 1);

	amvecm_wb_enable(pq_cfg.wb_en);

	gamma_en = pq_cfg.gamma_en;
	VSYNC_WRITE_VPP_REG_BITS(
		L_GAMMA_CNTL_PORT,
		pq_cfg.gamma_en, GAMMA_EN, 1);

	if (pq_cfg.lc_en) {
		lc_en = 1;
	} else {
		lc_en = 0;
		if (is_meson_tl1_cpu() ||
		    is_meson_tm2_cpu())
			lc_disable();
	}

	VSYNC_WRITE_VPP_REG_BITS(
		VPP_VE_ENABLE_CTRL,
		pq_cfg.black_ext_en, 3, 1);

	VSYNC_WRITE_VPP_REG_BITS(
		VPP_VE_ENABLE_CTRL,
		pq_cfg.chroma_cor_en, 4, 1);

	return 0;
}
int dv_pq_ctl(enum dv_pq_ctl_e ctl)
{
	struct pq_ctrl_s cfg;

	switch (ctl) {
	case DV_PQ_BYPASS:
		memcpy(&cfg, &dv_cfg_bypass, sizeof(struct pq_ctrl_s));
		cfg.vadj1_en = pq_cfg.vadj1_en;
		vpp_pq_ctrl_config(cfg);
		dv_pq_bypass = 2;
		pr_amve_dbg(
			"dv enable, pq disable, dv_pq_bypass = %d\n",
			dv_pq_bypass);
		break;
	case DV_PQ_CERT:
		vpp_pq_ctrl_config(dv_cfg_bypass);
		dv_pq_bypass = 1;
		pr_amve_dbg(
			"dv certification mode, pq disable, dv_pq_bypass = %d\n",
			dv_pq_bypass);
		break;
	case DV_PQ_REC:
		vpp_pq_ctrl_config(pq_cfg);
		dv_pq_bypass = 0;
		pr_amve_dbg(
			"dv disable, pq recovery, dv_pq_bypass = %d\n",
			dv_pq_bypass);
		break;
	default:
		break;
	}
	return 0;
}
unsigned int baseline_filter(struct am_reg_s *p)
{
	unsigned int ret = 0;
	struct pq_ctrl_s cfg;

	if (dv_pq_bypass == 2) {
		memcpy(&cfg, &dv_cfg_bypass, sizeof(struct pq_ctrl_s));
		cfg.vadj1_en = pq_cfg.vadj1_en;
	} else if (dv_pq_bypass == 1) {
		memcpy(&cfg, &dv_cfg_bypass, sizeof(struct pq_ctrl_s));
	} else {
		memcpy(&cfg, &pq_cfg, sizeof(struct pq_ctrl_s));
	}

	if (!cfg.sharpness0_en) {
		if (p->addr ==
			(SRSHARP0_PK_NR_ENABLE)) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.sharpness1_en) {
		if (p->addr ==
			(SRSHARP1_PK_NR_ENABLE)) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.cm_en) {
		if (p->addr == 0x208) {
			if ((meson_vpp_has_g12a_layout()))
				ret |= 1 << 0;
			else
				ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.vadj1_en) {
		if ((meson_vpp_has_g12a_layout())) {
			if (p->addr == VPP_VADJ1_MISC) {
				ret |= 1 << 0;
				return ret;
			}
		} else {
			if (p->addr == VPP_VADJ_CTRL) {
				ret |= 1 << 0;
				return ret;
			}
		}
	}

	if (!cfg.vd1_ctrst_en) {
		if (p->addr == VPP_VD1_RGB_CTRST) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.vadj2_en) {
		if ((meson_vpp_has_g12a_layout())) {
			if (p->addr == VPP_VADJ2_MISC) {
				ret |= 1 << 0;
				return ret;
			}
		} else {
			if (p->addr == VPP_VADJ2_Y) {
				ret |= 1 << 0;
				return ret;
			}
		}
	}

	if (!cfg.post_ctrst_en) {
		if (p->addr == VPP_POST_RGB_CTRST) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (p->addr == VPP_VE_ENABLE_CTRL) {
		if (!cfg.black_ext_en)
			ret |= 1 << 3;
		if (!cfg.chroma_cor_en)
			ret |= 1 << 4;
		return ret;
	}

	return ret;
}
unsigned int candidate_filter(struct am_reg_s *p)
{
	unsigned int ret = 0;
	struct pq_ctrl_s cfg;

	if (dv_pq_bypass == 2) {
		memcpy(&cfg, &dv_cfg_bypass, sizeof(struct pq_ctrl_s));
		cfg.vadj1_en = pq_cfg.vadj1_en;
	} else if (dv_pq_bypass == 1) {
		memcpy(&cfg, &dv_cfg_bypass, sizeof(struct pq_ctrl_s));
	} else {
		memcpy(&cfg, &pq_cfg, sizeof(struct pq_ctrl_s));
	}

	if (!cfg.sharpness0_en) {
		if (p->addr ==
			(SRSHARP0_PK_NR_ENABLE)) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.sharpness1_en) {
		if (p->addr ==
			(SRSHARP1_PK_NR_ENABLE)) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.cm_en) {
		if (p->addr == 0x208) {
			if ((meson_vpp_has_g12a_layout()))
				ret |= 1 << 0;
			else
				ret |= 1 << 1;
			return ret;
		}
	}

	/* Legacy VADJ1/2 share CTRL; protect both enable bits together. */
	if (!meson_vpp_has_g12a_layout() && p->addr == VPP_VADJ_CTRL) {
		if (!cfg.vadj1_en)
			ret |= 1 << 0;
		if (!cfg.vadj2_en)
			ret |= 1 << 2;
		return ret;
	}
	if (!cfg.vadj1_en && meson_vpp_has_g12a_layout() &&
	    p->addr == VPP_VADJ1_MISC) {
		ret |= 1 << 0;
		return ret;
	}

	if (!cfg.vd1_ctrst_en) {
		if (p->addr == VPP_VD1_RGB_CTRST) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (!cfg.vadj2_en && meson_vpp_has_g12a_layout() &&
	    p->addr == VPP_VADJ2_MISC) {
		ret |= 1 << 0;
		return ret;
	}

	if (!cfg.post_ctrst_en) {
		if (p->addr == VPP_POST_RGB_CTRST) {
			ret |= 1 << 1;
			return ret;
		}
	}

	if (p->addr == VPP_VE_ENABLE_CTRL) {
		if (!cfg.black_ext_en)
			ret |= 1 << 3;
		if (!cfg.chroma_cor_en)
			ret |= 1 << 4;
		return ret;
	}

	return ret;
}
void amvecm_vadj_latch_process(void)
{
	/*vadj switch control according to vadj1_en/vadj2_en*/
	unsigned int cur_vadj1_en, cur_vadj2_en;
	unsigned int vadj1_en = vdj_mode_s.vadj1_en;
	unsigned int vadj2_en = vdj_mode_s.vadj2_en;

	if (vecm_latch_flag & FLAG_VADJ_EN) {
		vecm_latch_flag &= ~FLAG_VADJ_EN;
		if ((meson_vpp_has_g12a_layout())) {
			cur_vadj1_en = READ_VPP_REG_BITS(VPP_VADJ1_MISC, 0, 1);
			cur_vadj2_en = READ_VPP_REG_BITS(VPP_VADJ2_MISC, 0, 1);
			if (cur_vadj1_en != vadj1_en) {
				VSYNC_WRITE_VPP_REG_BITS(
					VPP_VADJ1_MISC, vadj1_en, 0, 1);
				pr_amvecm_dbg("[amvecm.]vadj1 switch[%d->%d]success.\n",
					      cur_vadj1_en, vadj1_en);
			} else {
				pr_amvecm_dbg("[amvecm.] vadj1_en status unchanged.\n");
			}

			if (cur_vadj2_en != vadj2_en) {
				VSYNC_WRITE_VPP_REG_BITS(
					VPP_VADJ2_MISC, vadj2_en, 0, 1);
				pr_amvecm_dbg("[amvecm.] vadj2 switch [%d->%d] success.\n",
					      cur_vadj2_en, vadj2_en);
			} else {
				pr_amvecm_dbg("[amvecm.] vadj2_en status unchanged.\n");
			}
		} else {
			cur_vadj1_en = READ_VPP_REG_BITS(VPP_VADJ_CTRL, 0, 1);
			cur_vadj2_en = READ_VPP_REG_BITS(VPP_VADJ_CTRL, 2, 1);

			if (cur_vadj1_en != vadj1_en) {
				VSYNC_WRITE_VPP_REG_BITS(
					VPP_VADJ_CTRL, vadj1_en, 0, 1);
				pr_amvecm_dbg("[amvecm] vadj1 switch [%d->%d] success.\n",
					      cur_vadj1_en, vadj1_en);
			} else {
				pr_amvecm_dbg("[amvecm] vadj1_en status unchanged.\n");
			}

			if (cur_vadj2_en != vadj2_en) {
				VSYNC_WRITE_VPP_REG_BITS(
					VPP_VADJ_CTRL, vadj2_en, 2, 1);
				pr_amvecm_dbg("[amvecm] vadj2 switch [%d->%d] success.\n",
					      cur_vadj2_en, vadj2_en);
			} else {
				pr_amvecm_dbg("[amvecm] vadj2_en status unchanged.\n");
			}
		}
	}
}
void vpp_vd_adj1_saturation_hue(signed int sat_val,
	signed int hue_val, struct vframe_s *vf)
{
	int i, ma, mb, mab, mc, md;
	int hue_cos[] = {
			/*0~12*/
		256, 256, 256, 255, 255, 254, 253, 252, 251, 250, 248, 247, 245,
		/*13~25*/
		243, 241, 239, 237, 234, 231, 229, 226, 223, 220, 216, 213, 209
	};
	int hue_sin[] = {
		/*-25~-13*/
		-147, -142, -137, -132, -126, -121, -115, -109, -104,
		 -98,  -92,  -86,  -80,  -74,  -68,  -62,  -56,  -50,
		 -44,  -38,  -31,  -25, -19, -13,  -6,      /*-12~-1*/
		0,  /*0*/
		 /*1~12*/
		6,   13,   19,	25,   31,   38,   44,	50,   56,  62,
		68,  74,   80,   86,   92,	98,  104,  109,  115,  121,
		126,  132, 137, 142, 147 /*13~25*/
	};

	i = (hue_val > 0) ? hue_val : -hue_val;
	ma = (hue_cos[i]*(sat_val + 128)) >> 7;
	mb = (hue_sin[25+hue_val]*(sat_val + 128)) >> 7;
	saturation_ma_shift = ma - 0x100;
	saturation_mb_shift = mb;

	ma += saturation_ma;
	mb += saturation_mb;
	if (ma > 511)
		ma = 511;
	if (ma < -512)
		ma = -512;
	if (mb > 511)
		mb = 511;
	if (mb < -512)
		mb = -512;
	mab =  ((ma & 0x3ff) << 16) | (mb & 0x3ff);
	if ((meson_vpp_has_g12a_layout()))
		VSYNC_WRITE_VPP_REG(VPP_VADJ1_MA_MB_2, mab);
	else
		VSYNC_WRITE_VPP_REG(VPP_VADJ1_MA_MB, mab);
	mc = (s16)((mab<<22)>>22); /* mc = -mb */
	mc = 0 - mc;
	if (mc > 511)
		mc = 511;
	if (mc < -512)
		mc = -512;
	md = (s16)((mab<<6)>>22);  /* md =	ma; */
	mab = ((mc&0x3ff)<<16)|(md&0x3ff);

	if ((meson_vpp_has_g12a_layout())) {
		VSYNC_WRITE_VPP_REG(VPP_VADJ1_MC_MD_2, mab);
		VSYNC_WRITE_VPP_REG_BITS(VPP_VADJ1_MISC, 1, 0, 1);
	} else {
		VSYNC_WRITE_VPP_REG(VPP_VADJ1_MC_MD, mab);
		VSYNC_WRITE_VPP_REG_BITS(VPP_VADJ_CTRL, 1, 0, 1);
	}
}

int main(void){int c,a,b,mode,addr;u32 targets[]={VPP_VADJ_CTRL,VPP_VADJ1_Y,VPP_VADJ2_Y,VPP_VADJ1_MISC,VPP_VADJ2_MISC,VPP_VE_ENABLE_CTRL,VPP_VD1_RGB_CTRST,0xffff};
for(c=0;c<128;c++)for(a=0;a<2;a++)for(b=0;b<2;b++)for(mode=0;mode<3;mode++)for(addr=0;addr<8;addr++){
struct am_reg_s p={0};u32 before,after;cpu_id=c;memset(&pq_cfg,0,sizeof(pq_cfg));memset(&dv_cfg_bypass,0,sizeof(dv_cfg_bypass));pq_cfg.vadj1_en=a;pq_cfg.vadj2_en=b;dv_pq_bypass=mode;p.addr=targets[addr];before=baseline_filter(&p);after=candidate_filter(&p);
printf("F %x %d %d %d %x %x %x\n",c,a,b,mode,p.addr,before,after);
}
cpu_id=0x2a;pq_cfg.vadj1_en=0;pq_cfg.vadj2_en=0;memset(&dv_cfg_bypass,0,sizeof(dv_cfg_bypass));
vpp_pq_ctrl_config(pq_cfg);printf("S 0 %x\n",regs[VPP_VADJ_CTRL]);
vpp_vd_adj1_saturation_hue(0,0,NULL);printf("S 1 %x\n",regs[VPP_VADJ_CTRL]);
vdj_mode_s.vadj1_en=0;vdj_mode_s.vadj2_en=0;vecm_latch_flag|=FLAG_VADJ_EN;amvecm_vadj_latch_process();printf("S 2 %x\n",regs[VPP_VADJ_CTRL]);
vpp_vd_adj1_saturation_hue(0,0,NULL);printf("S 3 %x\n",regs[VPP_VADJ_CTRL]);
pq_cfg.vadj1_en=1;pq_cfg.vadj2_en=1;dv_pq_ctl(DV_PQ_BYPASS);printf("D 0 %x %d\n",regs[VPP_VADJ_CTRL],dv_pq_bypass);
dv_pq_ctl(DV_PQ_CERT);printf("D 1 %x %d\n",regs[VPP_VADJ_CTRL],dv_pq_bypass);
dv_pq_ctl(DV_PQ_REC);printf("D 2 %x %d\n",regs[VPP_VADJ_CTRL],dv_pq_bypass);
return 0;}
