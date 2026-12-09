#include <stdio.h>
#include <stdint.h>
#include <assert.h>
static unsigned cpu,regs[0x4000],nw;
static unsigned get_cpu_type(void){return cpu;}
static int cpu_after_eq(unsigned v){return cpu>=v;}
static int is_meson_txlx_cpu(void){return cpu==0x24;}
static int is_meson_txhd_cpu(void){return cpu==0x27;}
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define MESON_CPU_MAJOR_ID_TXHD 0x27
#define VSYNC_RD_MPEG_REG(r) regs[r]
#define VSYNC_WR_MPEG_REG(r,v) do{regs[r]=(v);nw++;}while(0)
#define VSYNC_WR_MPEG_REG_BITS(r,v,s,n) do{unsigned mask=((1U<<(n))-1)<<(s);regs[r]=(regs[r]&~mask)|((unsigned)(v)<<(s));nw++;}while(0)
enum select_scaler_path_e {
	CORE0_PPS_CORE1 = 0,	/*CORE0_PPS_CORE1_POSTBLEND*/
	CORE0_CORE1_PPS,	/*CORE0_PPS_POSTBLEND_CORE1*/
	/*gxlx only have core1,support below two mode*/
	CORE1_BEFORE_PPS,
	CORE1_AFTER_PPS,
	/*txhd only have core0,support below two mode*/
	CORE0_BEFORE_PPS,
	CORE0_AFTER_PPS,
	/*tl1 have core0/core1, support below mode*/
	PPS_CORE0_CORE1,
	PPS_CORE0_POSTBLEND_CORE1,
	CORE0_PPS_POSTBLEND_CORE1,
	/* t5d only have core1, support below tow mode */
	PPS_POSTBLEND_CORE1,
	PPS_CORE1_CM,
	SCALER_PATH_MAX,
};
enum {
	ONLY_CORE0,
	ONLY_CORE1,
	NEW_CORE0_CORE1,
	OLD_CORE0_CORE1,
};
#define VPP_VE_ENABLE_CTRL 0x1da1
#define VPP_VE_H_V_SIZE 0x1da4
#define VPP_PSR_H_V_SIZE 0x1da5
#define VPP_OUT_H_V_SIZE 0x1da5
static void actual(int scaler_path_sel,int core,int reg_srscl0_hsize,int reg_srscl0_vsize,int reg_srscl1_hsize,int reg_srscl1_vsize,int reg_srscl1_hori_ratio,int reg_srscl1_vert_ratio,int vpp_postblend_out_width,int vpp_postblend_out_height){
struct sr_stub{int core_support;} obj={core},*sr=&obj;
int tmp_data=0,tmp_data2=0;unsigned data_path_chose;
	/*ve input size setting*/
	if (sr->core_support == ONLY_CORE0)
		tmp_data = ((reg_srscl0_hsize & 0x1fff) << 16) |
			(reg_srscl0_vsize & 0x1fff);
	else if ((sr->core_support == NEW_CORE0_CORE1) &&
		((scaler_path_sel == PPS_CORE0_CORE1) ||
		(scaler_path_sel == PPS_CORE0_POSTBLEND_CORE1)))
		tmp_data = ((reg_srscl0_hsize & 0x1fff) << 16) |
			(reg_srscl0_vsize & 0x1fff);
	else
		tmp_data = ((reg_srscl1_hsize & 0x1fff) << 16) |
			(reg_srscl1_vsize & 0x1fff);
	tmp_data2 = VSYNC_RD_MPEG_REG(VPP_VE_H_V_SIZE);
	if (tmp_data != tmp_data2)
		VSYNC_WR_MPEG_REG(VPP_VE_H_V_SIZE, tmp_data);
	/*chroma blue stretch size setting*/
	if (is_meson_txlx_cpu() || is_meson_txhd_cpu()
		|| (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A))) {
		tmp_data = (((vpp_postblend_out_width & 0x1fff) << 16) |
			(vpp_postblend_out_height & 0x1fff));
		VSYNC_WR_MPEG_REG(VPP_OUT_H_V_SIZE, tmp_data);
	} else {
		if (scaler_path_sel == CORE0_PPS_CORE1) {
			tmp_data = (((reg_srscl1_hsize & 0x1fff) <<
				reg_srscl1_hori_ratio) << 16) |
				((reg_srscl1_vsize & 0x1fff) <<
				reg_srscl1_vert_ratio);
			tmp_data2 = VSYNC_RD_MPEG_REG(VPP_PSR_H_V_SIZE);
			if (tmp_data != tmp_data2)
				VSYNC_WR_MPEG_REG(VPP_PSR_H_V_SIZE, tmp_data);
		} else if ((scaler_path_sel == CORE0_CORE1_PPS) ||
			(scaler_path_sel == CORE1_BEFORE_PPS) ||
			(scaler_path_sel == CORE1_AFTER_PPS)) {
			tmp_data = ((reg_srscl1_hsize & 0x1fff) << 16) |
					   (reg_srscl1_vsize & 0x1fff);
			tmp_data2 = VSYNC_RD_MPEG_REG(VPP_PSR_H_V_SIZE);
			if (tmp_data != tmp_data2)
				VSYNC_WR_MPEG_REG(VPP_PSR_H_V_SIZE, tmp_data);
		}
	}

	/* path config */
	if (is_meson_txhd_cpu())
		data_path_chose = 6;
	else
		data_path_chose = 5;
	if (get_cpu_type() <= MESON_CPU_MAJOR_ID_TXHD) {
		if ((scaler_path_sel == CORE0_PPS_CORE1) ||
			(scaler_path_sel == CORE1_BEFORE_PPS) ||
			(scaler_path_sel == CORE0_BEFORE_PPS)) {
			VSYNC_WR_MPEG_REG_BITS(VPP_VE_ENABLE_CTRL,
				0, data_path_chose, 1);
		} else {
			VSYNC_WR_MPEG_REG_BITS(VPP_VE_ENABLE_CTRL,
				1, data_path_chose, 1);
		}
	}
}
int main(void){
unsigned path,core,ratio,initial,i;unsigned ids[2]={0x21,0x2a};
for(core=0;core<4;core++)for(path=0;path<SCALER_PATH_MAX;path++)for(ratio=0;ratio<4;ratio++)for(initial=0;initial<2;initial++)for(i=0;i<2;i++){
 cpu=ids[i];regs[VPP_VE_H_V_SIZE]=0;regs[VPP_PSR_H_V_SIZE]=0;regs[VPP_VE_ENABLE_CTRL]=initial?32:0;nw=0;
 actual(path,core,1280,720,1920>>(ratio&1),1080>>((ratio>>1)&1),ratio&1,(ratio>>1)&1,1920,1080);
 printf("%u %u %u %u %u %u %u %u %u\n",cpu,core,path,ratio,initial,regs[VPP_VE_H_V_SIZE],regs[VPP_PSR_H_V_SIZE],regs[VPP_VE_ENABLE_CTRL],nw);
}
return 0;}
