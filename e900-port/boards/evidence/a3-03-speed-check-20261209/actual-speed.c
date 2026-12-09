#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
typedef uint32_t u32;typedef int32_t s32;typedef uint64_t u64;
#define BIT(x) (1U<<(x))
#define MESON_CPU_MAJOR_ID_M6		0x16
#define MESON_CPU_MAJOR_ID_M8		0x19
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
#define VPP_VADJ2_BLMINUS_EN        (1 << 3)
#define VPP_VADJ2_EN                (1 << 2)
#define VPP_VADJ1_BLMINUS_EN        (1 << 1)
#define VPP_VADJ1_EN                (1 << 0)
#define VPP_VD_SIZE_MASK            0xfff
#define VPP_VD1_START_BIT           16
#define VPP_VD1_END_BIT             0
#define VPP_REGION_MASK             0xfff
#define VPP_REGION1_BIT             16
#define VPP_REGION2_BIT             0
#define VPP_REGION3_BIT             16
#define VPP_REGION4_BIT             0
#define VPP_CM_ENABLE               (1 << 28)
#define VPP_VD2_ALPHA_WID           9
#define VPP_VD2_ALPHA_MASK          0x1ff
#define VPP_VD2_ALPHA_BIT           18
#define VPP_OSD2_PREBLEND           (1 << 17)
#define VPP_OSD1_PREBLEND           (1 << 16)
#define VPP_VD2_PREBLEND            (1 << 15)
#define VPP_VD1_PREBLEND            (1 << 14)
#define VPP_OSD2_POSTBLEND          (1 << 13)
#define VPP_OSD1_POSTBLEND          (1 << 12)
#define VPP_VD2_POSTBLEND           (1 << 11)
#define VPP_VD1_POSTBLEND           (1 << 10)
#define VPP_OSD1_ALPHA              (1 << 9)
#define VPP_OSD2_ALPHA              (1 << 8)
#define VPP_POSTBLEND_EN            (1 << 7)
#define VPP_PREBLEND_EN             (1 << 6)
#define VPP_PRE_FG_SEL_MASK         (1 << 5)
#define VPP_PRE_FG_OSD2             (1 << 5)
#define VPP_PRE_FG_OSD1             (0 << 5)
#define VPP_POST_FG_SEL_MASK        (1 << 4)
#define VPP_POST_FG_OSD2            (1 << 4)
#define VPP_POST_FG_OSD1            (0 << 4)
#define VPP_FIFO_RESET_DE           (1 << 2)
#define VPP_OUT_SATURATE            (1 << 0)
#define VPP_PHASECTL_DOUBLE_LINE    (1<<17)
#define VPP_PHASECTL_TYPE           (1<<16)
#define VPP_PHASECTL_TYPE_PROG      (0<<16)
#define VPP_PHASECTL_TYPE_INTERLACE (1<<16)
#define VPP_PHASECTL_VSL0B          (1<<15)
#define VPP_PHASECTL_DOUBLELINE_BIT 17
#define VPP_PHASECTL_DOUBLELINE_WID 2
#define VPP_PHASECTL_INIRPTNUM_MASK 0x3
#define VPP_PHASECTL_INIRPTNUM_WID  2
#define VPP_PHASECTL_INIRPTNUMB_BIT 13
#define VPP_PHASECTL_INIRCVNUM_MASK 0xf
#define VPP_PHASECTL_INIRCVNUM_WID  5
#define VPP_PHASECTL_INIRCVNUMB_BIT 8
#define VPP_PHASECTL_VSL0T          (1<<7)
#define VPP_PHASECTL_INIRPTNUMT_BIT 5
#define VPP_PHASECTL_INIRCVNUMT_BIT 0
#define VPP_PPS_LAST_LINE_FIX_BIT     24
#define VPP_SC_PREHORZ_EN_BIT_OLD       23
#define VPP_LINE_BUFFER_EN_BIT          21
#define VPP_SC_PREHORZ_EN_BIT           20
#define VPP_SC_PREVERT_EN_BIT           19
#define VPP_PPS_LAST_LINE_FIX      BIT(24)
#define VPP_LINE_BUFFER_EN          (1 << 21)
#define VPP_SC_PREHORZ_EN           (1 << 20)
#define VPP_SC_PREVERT_EN           (1 << 19)
#define VPP_SC_VERT_EN              (1 << 18)
#define VPP_SC_HORZ_EN              (1 << 17)
#define VPP_SC_TOP_EN               (1 << 16)
#define VPP_SC_V1OUT_EN             (1 << 15)
#define VPP_SC_RGN14_HNOLINEAR      (1 << 12)
#define VPP_SC_TOP_EN_WID	    1
#define VPP_SC_TOP_EN_BIT	    16
#define VPP_SC_BANK_LENGTH_WID      3
#define VPP_SC_BANK_LENGTH_MASK     0x7
#define VPP_SC_HBANK_LENGTH_BIT     8
#define VPP_SC_RGN14_VNOLINEAR      (1 << 4)
#define VPP_SC_VBANK_LENGTH_BIT     0
#define VPP_HSC_INIRPT_NUM_MASK     0x3
#define VPP_HSC_INIRPT_NUM_BIT      21
#define VPP_HSC_INIRPT_NUM_WID      2
#define VPP_HSC_INIRPT_NUM_BIT_8TAP 20
#define VPP_HSC_INIRPT_NUM_WID_8TAP 4
#define VPP_HSC_INIRCV_NUM_MASK     0xf
#define VPP_HSC_INIRCV_NUM_BIT      16
#define VPP_HSC_INIRCV_NUM_WID      4
#define VPP_HSC_TOP_INI_PHASE_WID   16
#define VPP_HSC_TOP_INI_PHASE_BIT   0
#define VPP_PREHSC_FLT_NUM_BIT_T5      7
#define VPP_PREHSC_FLT_NUM_WID_T5      4
#define VPP_PREVSC_FLT_NUM_BIT_T5      4
#define VPP_PREVSC_FLT_NUM_WID_T5      3
#define VPP_PREHSC_DS_RATIO_BIT_T5     2
#define VPP_PREHSC_DS_RATIO_WID_T5     2
#define VPP_PREVSC_DS_RATIO_BIT_T5     0
#define VPP_PREVSC_DS_RATIO_WID_T5     2
#define VPP_PREHSC_FLT_NUM_BIT      0
#define VPP_PREHSC_FLT_NUM_WID      4
#define VPP_PREHSC_COEF3_BIT        24
#define VPP_PREHSC_COEF3_WID        8
#define VPP_PREHSC_COEF2_BIT        16
#define VPP_PREHSC_COEF2_WID        8
#define VPP_PREHSC_COEF1_BIT        8
#define VPP_PREHSC_COEF1_WID        8
#define VPP_PREHSC_COEF0_BIT        0
#define VPP_PREHSC_COEF0_WID        8
#define VPP_PREVSC_COEF1_BIT        8
#define VPP_PREVSC_COEF1_WID        8
#define VPP_PREVSC_COEF0_BIT        0
#define VPP_PREVSC_COEF0_WID        8
#define VPP_OFIFO_LINELEN_MASK      0xfff
#define VPP_OFIFO_LINELEN_BIT       20
#define VPP_INV_VS                  (1 << 19)
#define VPP_INV_HS                  (1 << 18)
#define VPP_FORCE_FIELD_EN          (1 << 17)
#define VPP_FORCE_FIELD_TYPE_MASK   (1 << 16)
#define VPP_FORCE_FIELD_TOP         (0 << 16)
#define VPP_FORCE_FIELD_BOTTOM      (1 << 16)
#define VPP_FOURCE_GO_FIELD         (1 << 15)
#define VPP_FOURCE_GO_LINE          (1 << 14)
#define VPP_OFIFO_SIZE_WID          13
#define VPP_OFIFO_SIZE_MASK         0xfff
#define VPP_OFIFO_SIZE_BIT          0
#define VPP_COEF_IDXINC         (1 << 15)
#define VPP_COEF_RD_CBUS        (1 << 14)
#define VPP_COEF_SEP_EN	        (1 << 13)
#define VPP_COEF_9BIT           (1 << 9)
#define VPP_COEF_TYPE           (1 << 8)
#define VPP_COEF_VERT           (0 << 8)
#define VPP_COEF_VERT_CHROMA    (1 << 7)
#define VPP_COEF_HORZ           (1 << 8)
#define VPP_COEF_INDEX_MASK     0x7f
#define VPP_COEF_INDEX_BIT      0
#define VPP_H
#define VPP_FLAG_WIDEMODE_MASK      0x1F000000
#define VPP_WIDEMODE_BITS           24
#define VPP_FLAG_INTERLACE_OUT      0x00000010
#define VPP_FLAG_INTERLACE_IN       0x00000020
#define VPP_FLAG_CBCR_SEPARATE      0x00000040
#define VPP_FLAG_ZOOM_SHORTSIDE     0x00000080
#define VPP_FLAG_AR_MASK            0x0003ff00
#define VPP_FLAG_AR_BITS            8
#define VPP_FLAG_PORTRAIT_MODE      0x00040000
#define VPP_FLAG_VSCALE_DISABLE     0x00080000
#define VPP_FLAG_MORE_LOG     0x00100000
#define VPP_FLAG_FORCE_NO_COMPRESS     0x00200000
#define VPP_FLAG_FORCE_SWITCH_VF     0x00400000
#define VPP_FLAG_FORCE_NOT_SWITCH_VF     0x00800000
#define VPP_FLAG_FROM_TOGGLE_FRAME	0x00000001
#define MAX_VSKIP_COUNT	8
#define SPEED_CHECK_DONE	0
#define SPEED_CHECK_HSKIP	1
#define SPEED_CHECK_VSKIP	2
#define VPP_3D_MODE_NULL 0x0
#define VPP_3D_MODE_LR   0x1
#define VPP_3D_MODE_TB   0x2
#define VPP_3D_MODE_LA	 0x3
#define VPP_3D_MODE_FA	 0x4
#define VPP_SELECT_PIC0  0x0
#define VPP_SELECT_PIC1  0x4
#define VPP_PIC0_FIRST	0x0
#define VPP_PIC1_FIRST	0x8
#define VIDTYPE_PROGRESSIVE             0x0
#define VIDTYPE_INTERLACE_TOP           0x1
#define VIDTYPE_INTERLACE_BOTTOM        0x3
#define VIDTYPE_TYPEMASK                0x7
#define VIDTYPE_INTERLACE               0x1
#define VIDTYPE_INTERLACE_FIRST         0x8
#define VIDTYPE_MVC                     0x10
#define VIDTYPE_NO_VIDEO_ENABLE         0x20
#define VIDTYPE_SEC_MD			0x40
#define VIDTYPE_VIU_NV12                0x80
#define VIDTYPE_VIU_422                 0x800
#define VIDTYPE_VIU_FIELD               0x1000
#define VIDTYPE_VIU_SINGLE_PLANE        0x2000
#define VIDTYPE_VIU_444                 0x4000
#define VIDTYPE_VIU_NV21                0x8000
#define VIDTYPE_VSCALE_DISABLE          0x10000
#define VIDTYPE_CANVAS_TOGGLE           0x20000
#define VIDTYPE_PRE_INTERLACE           0x40000
#define VIDTYPE_HIGHRUN                 0x80000
#define VIDTYPE_COMPRESS                0x100000
#define VIDTYPE_PIC		        0x200000
#define VIDTYPE_SCATTER                 0x400000
#define VIDTYPE_VD2			0x800000
#define VIDTYPE_COMPRESS_LOSS		0x1000000
#define VIDTYPE_COMB_MODE		0x2000000
#define VIDTYPE_NO_DW			0x4000000
#define VIDTYPE_SUPPORT_COMPRESS	0x8000000
#define VIDTYPE_PRE_DI_AFBC		0x10000000
#define VIDTYPE_RGB_444			0x20000000
#define VIDTYPE_V4L_EOS			0x80000000
#define VIDTYPE_DI_PW			0x40000000
#define IS_DI_POST(vftype) \
	(((vftype) & (VIDTYPE_PRE_INTERLACE | VIDTYPE_DI_PW)) \
	 == VIDTYPE_PRE_INTERLACE)
#define VPP_SPEED_FACTOR 0x110ULL
enum vframe_source_type_e {
	VFRAME_SOURCE_TYPE_OTHERS = 0,
	VFRAME_SOURCE_TYPE_TUNER,
	VFRAME_SOURCE_TYPE_CVBS,
	VFRAME_SOURCE_TYPE_COMP,
	VFRAME_SOURCE_TYPE_HDMI,
	VFRAME_SOURCE_TYPE_PPMGR,
	VFRAME_SOURCE_TYPE_OSD,
};

struct vpp_frame_par_s {u32 vscale_skip_count,hscale_skip_count,clk_in_pps;int VPP_hsc_endp,VPP_hsc_startp,nocomp;};
struct vinfo_s {u32 sync_duration_den,sync_duration_num,vtotal,htotal,width,height,field_height;};
struct vframe_s {u32 type,source_type;};
static int cpu_id;static u32 clock_hz;
u32 bypass_ratio=205,force_vskip_cnt,min_skip_ratio=1250,max_proc_height=2160;
u32 cur_vf_type,cur_proc_height,cur_freq_ratio,cur_skip_ratio;
int get_cpu_type(void){return cpu_id;}
int is_meson_mtvd_cpu(void){return 0;}
int is_meson_txlx_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXLX;}
int is_meson_txl_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_TXL;}
int is_meson_gxbb_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXBB;}
int is_meson_gxl_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXL;}
int is_meson_gxm_cpu(void){return cpu_id==MESON_CPU_MAJOR_ID_GXM;}
u32 get_vpu_clk(void){return clock_hz;}
u64 div_u64(u64 n,u32 d){return n/d;}
#define READ_VCBUS_REG(r) 0U
#define amlog_mask(...) ((void)0)
static int vpp_process_speed_check(
	u32 layer_id,
	s32 width_in,
	s32 height_in,
	s32 height_out,
	s32 height_screen,
	u32 video_speed_check_width,
	u32 video_speed_check_height,
	struct vpp_frame_par_s *next_frame_par,
	const struct vinfo_s *vinfo, struct vframe_s *vf,
	u32 vpp_flags)
{
	u32 cur_ratio, bpp = 1;
	int min_ratio_1000 = 0;
	int freq_ratio = 1;
	u32 sync_duration_den = 1;
	u32 vtotal, htotal = 0, clk_in_pps = 0, clk_vpu = 0, clk_temp;
	u32 input_time_us = 0, display_time_us = 0, dummy_time_us = 0;
	u32 width_out = 0;
	u32 vpu_clk = 0, max_height = 2160; /* 4k mode */

	if (!vf)
		return SPEED_CHECK_DONE;

	/* store the debug info for legacy */
	if ((layer_id == 0) && (vpp_flags & VPP_FLAG_FROM_TOGGLE_FRAME))
		cur_vf_type = vf->type;

	if (force_vskip_cnt == 0xff)/*for debug*/
		return SPEED_CHECK_DONE;

	if (next_frame_par->vscale_skip_count < force_vskip_cnt)
		return SPEED_CHECK_VSKIP;

	if (vinfo->sync_duration_den >  0)
		sync_duration_den = vinfo->sync_duration_den;

	if (IS_DI_POST(vf->type)) {
		if (is_meson_txlx_cpu())
			clk_in_pps = 250000000;
		else
			clk_in_pps = 333000000;
	} else {
		clk_in_pps = get_vpu_clk();
	}

	next_frame_par->clk_in_pps = clk_in_pps;
	vpu_clk = get_vpu_clk();
	/* the output is only up to 1080p */
	if (vpu_clk <= 250000000) {
		/* ((3840 * 2160) / 1920) *  (vpu_clk / 1000000) / 666 */
		max_height =  4320 *  (vpu_clk / 1000000) / 666;
	}

	if ((layer_id == 0) && (vpp_flags & VPP_FLAG_FROM_TOGGLE_FRAME)) {
		if (max_proc_height < max_height)
			max_height = max_proc_height;
		cur_proc_height = max_height;
	}

	if (width_in > 720)
		min_ratio_1000 =  min_skip_ratio;
	else
		min_ratio_1000 = 1750;

	if (vinfo->field_height < vinfo->height)
		vtotal = vinfo->vtotal/2;
	else
		vtotal = vinfo->vtotal;

	/*according vlsi suggest,
	 *if di work need check mif input and vpu process speed
	 */
	if (IS_DI_POST(vf->type)) {
		htotal = vinfo->htotal;
		clk_vpu = get_vpu_clk();
		clk_temp = clk_in_pps / 1000000;
		if (clk_temp)
			input_time_us = height_in * width_in / clk_temp;
		clk_temp = clk_vpu / 1000000;
		width_out = next_frame_par->VPP_hsc_endp -
			next_frame_par->VPP_hsc_startp + 1;
		if (clk_temp)
			dummy_time_us = (vtotal * htotal -
			height_out * width_out) / clk_temp;
		display_time_us = 1000000 * sync_duration_den /
			vinfo->sync_duration_num;
		if (display_time_us > dummy_time_us)
			display_time_us = display_time_us - dummy_time_us;
		if (input_time_us > display_time_us)
			return SPEED_CHECK_VSKIP;
	}

	if ((vinfo->sync_duration_num / sync_duration_den) > 60)
		freq_ratio = vinfo->sync_duration_num /
			sync_duration_den / 60;

	if (freq_ratio < 1)
		freq_ratio = 1;

	if ((layer_id == 0) && (vpp_flags & VPP_FLAG_FROM_TOGGLE_FRAME))
		cur_freq_ratio = freq_ratio;

	/* #if (MESON_CPU_TYPE >= MESON_CPU_TYPE_MESON8) */
	if ((get_cpu_type() >= MESON_CPU_MAJOR_ID_M8) && !is_meson_mtvd_cpu()) {
		if ((width_in <= 0) || (height_in <= 0) || (height_out <= 0)
			|| (height_screen <= 0))
			return SPEED_CHECK_DONE;

		if ((next_frame_par->vscale_skip_count > 0) &&
		    ((vf->type & VIDTYPE_VIU_444) ||
		     (vf->type & VIDTYPE_RGB_444)))
			bpp = 2;
		if (height_in * bpp > height_out) {
			/*
			 *don't need do skip for under 5% scaler down
			 *reason:for 1080p input,4k output, if di clk is 250M,
			 *the clac height is 1119;which is bigger than 1080!
			 */
			if (height_in > height_out &&
				((height_in - height_out) < height_in/20))
				return SPEED_CHECK_DONE;
			if (get_cpu_type() >=
				MESON_CPU_MAJOR_ID_GXBB) {
				cur_ratio = div_u64((u64)height_in *
					(u64)vinfo->height *
					1000 * freq_ratio,
					height_out * max_height);
				/* di process first, need more a bit of ratio */
				if (IS_DI_POST(vf->type))
					cur_ratio = (cur_ratio * 105) / 100;
				if ((next_frame_par->vscale_skip_count > 0) &&
				    ((vf->type & VIDTYPE_VIU_444) ||
				     (vf->type & VIDTYPE_RGB_444)))
					cur_ratio = cur_ratio * 2;

				/* store the debug info for legacy */

				if ((layer_id == 0) &&
				    (vpp_flags & VPP_FLAG_FROM_TOGGLE_FRAME))
					cur_skip_ratio = cur_ratio;

				if ((cur_ratio > min_ratio_1000) &&
					(vf->source_type !=
					VFRAME_SOURCE_TYPE_TUNER) &&
					(vf->source_type !=
					VFRAME_SOURCE_TYPE_CVBS))
					return SPEED_CHECK_VSKIP;
			}
			if (vf->type & VIDTYPE_VIU_422) {
				/*TODO vpu */
				if (height_out == 0 ||
					div_u64((u64)VPP_SPEED_FACTOR *
					(u64)width_in *
					(u64)height_in *
					(u64)vinfo->sync_duration_num *
					(u64)vtotal,
					height_out *
					sync_duration_den *
					bypass_ratio) > clk_in_pps)
					return SPEED_CHECK_VSKIP;
				else
					return SPEED_CHECK_DONE;
			} else {
				/*TODO vpu */
				if (height_out == 0 ||
					div_u64((u64)VPP_SPEED_FACTOR *
					(u64)width_in *
					(u64)height_in *
					(u64)vinfo->sync_duration_num *
					(u64)vtotal,
					height_out *
					sync_duration_den * 256)
					> clk_in_pps)
					return SPEED_CHECK_VSKIP;
				/* 4K down scaling to non 4K > 30hz,*/
				   /*skip lines for memory bandwidth */
				else if ((((vf->type & VIDTYPE_COMPRESS)
					== 0) || (next_frame_par->nocomp))
					&& (height_in > 2048)
					&& (height_out < 2048)
					&& (vinfo->sync_duration_num >
					(30 * sync_duration_den))
					&& (get_cpu_type() !=
					MESON_CPU_MAJOR_ID_GXTVBB)
					&& (get_cpu_type() !=
					MESON_CPU_MAJOR_ID_GXM))
					return SPEED_CHECK_VSKIP;
				else
					return SPEED_CHECK_DONE;
			}
		} else if (next_frame_par->hscale_skip_count == 0) {
			/*TODO vpu */
			if (div_u64(VPP_SPEED_FACTOR * width_in *
				vinfo->sync_duration_num * height_screen,
				sync_duration_den * 256)
				> get_vpu_clk())
				return SPEED_CHECK_HSKIP;
			else
				return SPEED_CHECK_DONE;
		}
		return SPEED_CHECK_DONE;
	}
	/* #else */
	/* return okay if vpp preblend enabled */

	if ((READ_VCBUS_REG(VPP_MISC) & VPP_PREBLEND_EN)
		&& (READ_VCBUS_REG(VPP_MISC) & VPP_OSD1_PREBLEND))
		return SPEED_CHECK_DONE;

	/* #if (MESON_CPU_TYPE > MESON_CPU_TYPE_MESON6) */
	if (get_cpu_type() > MESON_CPU_MAJOR_ID_M6) {
		if ((height_out + 1) > height_in)
			return SPEED_CHECK_DONE;
	} else {
		/* #else */
		if (video_speed_check_width * video_speed_check_height *
			height_out > height_screen * width_in * height_in)
			return SPEED_CHECK_DONE;
	}
	/* #endif */
	amlog_mask(LOG_MASK_VPP, "vpp_process_speed_check failed\n");
	return SPEED_CHECK_VSKIP;
}
void vpp_bypass_ratio_config(void)
{
	if (is_meson_gxbb_cpu() || is_meson_gxl_cpu() ||
		is_meson_gxm_cpu())
		bypass_ratio = 125;
	else if (is_meson_txlx_cpu())
		/*change from 247 to 210 for bandwidth @20180627*/
		bypass_ratio = 210;
	else if (is_meson_txl_cpu())
		bypass_ratio = 247;/*0x110 * (100/110)=0xf7*/
	else
		bypass_ratio = 205;
}

int main(void){int config,dims,mode,fmt,di,clock,skip,src,force;
int inputs[3][2]={{1920,1080},{1280,720},{3840,2160}};
/* width,height,field_height,htotal,vtotal,fps */
int outputs[5][6]={{1920,1080,1080,2200,1125,60},{1280,720,720,1650,750,60},{720,576,576,864,625,50},{3840,2160,2160,4400,2250,60},{1920,1080,540,2640,1125,50}};
u32 clocks[3]={166000000,250000000,666000000};int forces[3]={0,1,255};
for(config=0;config<3;config++)for(dims=0;dims<3;dims++)for(mode=0;mode<5;mode++)for(fmt=0;fmt<2;fmt++)for(di=0;di<3;di++)for(clock=0;clock<3;clock++)for(skip=0;skip<3;skip++)for(src=0;src<2;src++)for(force=0;force<3;force++){
struct vinfo_s vi={0};struct vframe_s vf={0};struct vpp_frame_par_s f={0};int ret;
cpu_id=config==0?0x21:0x2a;vpp_bypass_ratio_config();if(config==2)bypass_ratio=125;
clock_hz=clocks[clock];force_vskip_cnt=forces[force];cur_skip_ratio=0;
vi.width=outputs[mode][0];vi.height=outputs[mode][1];vi.field_height=outputs[mode][2];vi.htotal=outputs[mode][3];vi.vtotal=outputs[mode][4];vi.sync_duration_num=outputs[mode][5];vi.sync_duration_den=1;
f.vscale_skip_count=skip;f.VPP_hsc_endp=vi.width-1;
vf.type=(fmt?VIDTYPE_VIU_422:0)|(di==1?VIDTYPE_PRE_INTERLACE:di==2?(VIDTYPE_PRE_INTERLACE|VIDTYPE_DI_PW):0);vf.source_type=src?VFRAME_SOURCE_TYPE_TUNER:VFRAME_SOURCE_TYPE_OTHERS;
ret=vpp_process_speed_check(0,inputs[dims][0],inputs[dims][1]/(skip+1),vi.field_height,vi.field_height,1800,1400,&f,&vi,&vf,VPP_FLAG_FROM_TOGGLE_FRAME);
printf("%d %d %d %d %d %d %d %d %d %u %d %u\n",config,dims,mode,fmt,di,clock,skip,src,force,bypass_ratio,ret,f.clk_in_pps);
}return 0;}
