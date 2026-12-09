#include <stdint.h>
#include <stdio.h>
#include <stdarg.h>
#include <assert.h>
typedef uint32_t u32;typedef int16_t s16;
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
#define FLAG_VADJ1_COLOR        (1 << 30)
#define FLAG_VADJ1_CON			(1 << 17)
#define FLAG_VADJ1_BRI			(1 << 16)
#define FLAG_BRI_CON            (1 <<  7)
#include "/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/coreelec-audit/cpu-followup-20261209/kernel/drivers/amlogic/media/enhancement/amvecm/arch/vpp_regs.h"

struct vframe_s {unsigned source_type,signal_type;};
#define VFRAME_SOURCE_TYPE_OTHERS 0
#define VFRAME_SOURCE_TYPE_TUNER 1
#define VFRAME_SOURCE_TYPE_CVBS 2
#define VFRAME_SOURCE_TYPE_COMP 3
#define VFRAME_SOURCE_TYPE_HDMI 4
#define PROC_SDR_TO_HDR 1
u32 regs[65536],vecm_latch_flag;int cpu_id,amve_debug,contrast_adj_sel;
s16 saturation_ma,saturation_mb,saturation_ma_shift,saturation_mb_shift;
int vd1_contrast_offset,saturation_offset,sdr_saturation_offset=20,lut_289_en,sdr_process_mode[2];
int writes,unexpected;int requested_contrast=128;
int get_cpu_type(void){return cpu_id;}
int is_meson_gxtvbb_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXTVBB;}
int meson_vpp_has_g12a_layout(void){return cpu_id>=MESON_CPU_MAJOR_ID_G12A && cpu_id!=MESON_CPU_MAJOR_ID_GXLX2;}
void pr_info(const char *fmt,...){(void)fmt;}
#define pr_amve_dbg(...) ((void)0)
u32 rd(u32 r){return regs[r];}
u32 rb(u32 r,unsigned s,unsigned w){return (regs[r]>>s)&((1U<<w)-1);}
void wr(u32 r,u32 v){regs[r]=v;writes++;}
void bits(u32 r,u32 v,unsigned s,unsigned w){u32 mask=((1U<<w)-1)<<s;wr(r,(regs[r]&~mask)|((v<<s)&mask));}
#define READ_VPP_REG(r) rd(r)
#define READ_VPP_REG_BITS(r,s,w) rb(r,s,w)
#define VSYNC_WRITE_VPP_REG(r,v) wr(r,v)
#define VSYNC_WRITE_VPP_REG_BITS(r,v,s,w) bits(r,v,s,w)
void vpp_contrast_adj_by_uv(int u,int v){unexpected++;}
void vpp_vd_adj1_brightness(int b,struct vframe_s *f){unexpected++;}
void vpp_vd1_mtx_rgb_contrast(int c,struct vframe_s *f){unexpected++;}
void vd1_brightness_contrast(int b,int c){unexpected++;}
int calculate_contrast_adj(int l){return requested_contrast;}
void vpp_vd_adj1_contrast(signed int cont_val, struct vframe_s *vf)
{
	unsigned int vd1_contrast;
	unsigned int vdj1_ctl;
	int contrast_uv;
	int contrast_u;
	int contrast_v;

	if ((cont_val > 1023) || (cont_val < -1024))
		return;
	contrast_uv = cont_val + 1024;
	cont_val = ((cont_val + 1024) >> 3);

	if (contrast_uv < 1024) {
		contrast_u = contrast_uv;
		contrast_v = contrast_uv;
	} else {
		contrast_u = (0x600 - 0x400) * (contrast_uv - 0x400) / 0x400
			+ 0x400;
		contrast_v = contrast_uv;
	}

	/*VPP_VADJ_CTRL bit 1 off for contrast adj*/
	vdj1_ctl = READ_VPP_REG_BITS(VPP_VADJ_CTRL, 1, 1);
	if (is_meson_gxtvbb_cpu()) {
		if (vf->source_type == VFRAME_SOURCE_TYPE_OTHERS) {
			if (!vdj1_ctl)
				VSYNC_WRITE_VPP_REG_BITS(VPP_VADJ_CTRL, 1, 1, 1);
		} else {
			if (vdj1_ctl)
				VSYNC_WRITE_VPP_REG_BITS(VPP_VADJ_CTRL, 0, 1, 1);
		}
	}
	if ((meson_vpp_has_g12a_layout())) {
		vd1_contrast = (READ_VPP_REG(VPP_VADJ1_Y_2) & 0x7ff00) |
						(cont_val << 0);
		//VSYNC_WRITE_VPP_REG(VPP_VADJ1_Y_2, vd1_contrast);
		VSYNC_WRITE_VPP_REG_BITS(VPP_VADJ1_Y_2, cont_val, 0, 8);

		vpp_contrast_adj_by_uv(contrast_u, contrast_v);
		return;
	} else if (get_cpu_type() > MESON_CPU_MAJOR_ID_GXTVBB) {
		vd1_contrast = (READ_VPP_REG(VPP_VADJ1_Y) & 0x3ff00) |
						(cont_val << 0);
	} else {
		vd1_contrast = (READ_VPP_REG(VPP_VADJ1_Y) & 0x1ff00) |
						(cont_val << 0);
	}
	VSYNC_WRITE_VPP_REG_BITS(VPP_VADJ1_Y, cont_val, 0, 8);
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
void amvecm_bricon_process(signed int bri_val,
			   signed int cont_val, struct vframe_s *vf)
{
	if (vecm_latch_flag & FLAG_VADJ1_BRI) {
		vecm_latch_flag &= ~FLAG_VADJ1_BRI;
		vpp_vd_adj1_brightness(bri_val, vf);
		pr_amve_dbg("\n[amve..] set vd1_brightness OK!!!\n");
		if (amve_debug & 0x100)
			pr_info("\n[amve..]%s :brightness:%d!!!\n",
				__func__, bri_val);
	}

	if (vecm_latch_flag & FLAG_VADJ1_CON) {
		vecm_latch_flag &= ~FLAG_VADJ1_CON;
		if (contrast_adj_sel)
			vpp_vd1_mtx_rgb_contrast(cont_val, vf);
		else
			vpp_vd_adj1_contrast(cont_val, vf);
		pr_amve_dbg("\n[amve..] set vd1_contrast OK!!!\n");
		if (amve_debug & 0x100)
			pr_info("\n[amve..]%s :contrast:%d!!!\n",
				__func__, cont_val);
	}

	if (0) { /* vecm_latch_flag & FLAG_BRI_CON) { */
		vecm_latch_flag &= ~FLAG_BRI_CON;
		vd1_brightness_contrast(bri_val, cont_val);
		pr_amve_dbg("\n[amve..] set vd1_brightness_contrast OK!!!\n");
	}
}
void amvecm_color_process(signed int sat_val,
			  signed int hue_val, struct vframe_s *vf)
{
	if (vecm_latch_flag & FLAG_VADJ1_COLOR) {
		vecm_latch_flag &= ~FLAG_VADJ1_COLOR;
		vpp_vd_adj1_saturation_hue(sat_val, hue_val, vf);
		if (amve_debug & 0x100)
			pr_info("\n[amve..]%s :saturation:%d,hue:%d!!!\n",
				__func__, sat_val, hue_val);
	}
}
void normalize(int need_adjust_contrast_saturation){int vd_path=0;struct {u32 luminance[2];} value={{1000000,0}},*p=&value;	if (need_adjust_contrast_saturation & 1) {
		if (lut_289_en &&
			(get_cpu_type() <= MESON_CPU_MAJOR_ID_GXTVBB))
			vd1_contrast_offset = 0;
		else
			vd1_contrast_offset =
			calculate_contrast_adj(p->luminance[0] / 10000);
		vecm_latch_flag |= FLAG_VADJ1_CON;
	} else {
		vd1_contrast_offset = 0;
		vecm_latch_flag |= FLAG_VADJ1_CON;
	}
	if (need_adjust_contrast_saturation & 2) {
		vecm_latch_flag |= FLAG_VADJ1_COLOR;
	} else {
		if (((get_cpu_type() == MESON_CPU_MAJOR_ID_GXTVBB) ||
			(get_cpu_type() == MESON_CPU_MAJOR_ID_TXL)) &&
			(sdr_process_mode[vd_path] == PROC_SDR_TO_HDR))
			saturation_offset = sdr_saturation_offset;
		else
			saturation_offset = 0;
		vecm_latch_flag |= FLAG_VADJ1_COLOR;
	}}

int main(void){int c,base,step;int cpus[]={0x21,0x2a};struct vframe_s vf={0};
for(c=0;c<2;c++)for(base=0;base<2;base++){
cpu_id=cpus[c];saturation_ma=base?-32:0;saturation_mb=0;regs[VPP_VADJ1_Y]=0x2aa00;regs[VPP_VADJ_CTRL]=0;vecm_latch_flag=0;
for(step=0;step<8;step++){
writes=unexpected=0;
if(step==0)normalize(0);
if(step==1){saturation_offset=32;normalize(3);}
/* step2: no frame, no normalization. step3: normalization/preflight only. */
if(step==3)normalize(0);
if(step==6){regs[VPP_VADJ1_Y]=(regs[VPP_VADJ1_Y]&~255U)|0x77;vecm_latch_flag|=FLAG_VADJ1_CON;}
if(step==0||step==1||step==4||step==5||step==6||step==7){amvecm_bricon_process(0,step==6?2048:vd1_contrast_offset,&vf);amvecm_color_process(saturation_offset,0,&vf);}
assert(unexpected==0);
printf("%x %d %d %d %d %x %d %x %x %x %x\n",cpu_id,base,step,vd1_contrast_offset,saturation_offset,vecm_latch_flag,writes,regs[VPP_VADJ1_Y],regs[VPP_VADJ1_MA_MB],regs[VPP_VADJ1_MC_MD],regs[VPP_VADJ_CTRL]);
}}
return 0;}
