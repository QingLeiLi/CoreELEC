#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CSC_ON 1
#define CSC_OFF 0
#define VPP_MATRIX_OSD 0
#define VPP_MATRIX_POST 3
#define VPP_MATRIX_VD1 1
#define VPP_MATRIX_CTRL 0
static int32_t initial_post[24],initial_vd1[24],dvll_RGB_to_YUV709l_coeff[24];
static int32_t *post_mtx_backup,*vd1_mtx_backup,*cur_post_mtx,*cur_vd1_mtx,*cur_osd_mtx;
static int32_t post_on_backup,vd1_on_backup,cur_post_on,cur_vd1_on;
static bool restore_post_table;
void vpp_set_mtx_en_read(void){} void vpp_set_mtx_en_write(void){}
#define VSYNC_WRITE_VPP_REG(r,v) ((void)0)
void set_vpp_matrix(int sel,int *s,int on){if(sel==VPP_MATRIX_POST){cur_post_mtx=s;cur_post_on=on;}else if(sel==VPP_MATRIX_VD1){cur_vd1_mtx=s;cur_vd1_on=on;}else cur_osd_mtx=s;}
int enable_rgb_to_yuv_matrix_for_dvll(
	int32_t on, uint32_t *coeff_orig, uint32_t bits)
{
	int32_t i;
	uint32_t coeff01, coeff23, coeff45, coeff67, coeff89;
	uint32_t scale, shift, offset[3];
	int32_t *coeff = dvll_RGB_to_YUV709l_coeff;

	if ((bits < 10) || (bits > 12))
		return -1;
	if (on && !coeff_orig)
		return -2;
	if (on) {
		/* only store the start one */
		if (cur_post_mtx !=
			dvll_RGB_to_YUV709l_coeff) {
			post_mtx_backup = cur_post_mtx;
			post_on_backup = cur_post_on;
			vd1_mtx_backup = cur_vd1_mtx;
			vd1_on_backup = cur_vd1_on;
		}
		coeff01 = coeff_orig[0];
		coeff23 = coeff_orig[1];
		coeff45 = coeff_orig[2];
		coeff67 = coeff_orig[3];
		coeff89 = coeff_orig[4] & 0xffff;
		scale = (coeff_orig[4] >> 16) & 0x0f;
		offset[0] = coeff_orig[5];
		offset[1] = 0; /* coeff_orig[6]; */
		offset[2] = 0; /* coeff_orig[7]; */

		coeff[0] = coeff[1] = coeff[2] = 0; /* pre offset */

		coeff[5] = (int32_t)((coeff01 & 0xffff) << 16) >> 16;
		coeff[3] = (int32_t)coeff01 >> 16;
		coeff[4] = (int32_t)((coeff23 & 0xffff) << 16) >> 16;
		coeff[8] = (int32_t)coeff23 >> 16;
		coeff[6] = (int32_t)((coeff45 & 0xffff) << 16) >> 16;
		coeff[7] = (int32_t)coeff45 >> 16;
		coeff[11] = (int32_t)((coeff67 & 0xffff) << 16) >> 16;
		coeff[9] = (int32_t)coeff67 >> 16;
		coeff[10] = (int32_t)((coeff89 & 0xffff) << 16) >> 16;

		if (scale > 12) {
			shift = scale - 12;
			for (i = 3; i < 12; i++)
				coeff[i] =
					(coeff[i] + (1 << (shift - 1)))
					>> shift;
		} else if (scale < 12) {
			shift = 12 - scale;
			for (i = 3; i < 12; i++)
				coeff[i] <<= shift;
		}

		/* post offset */
		coeff[18] = offset[0];
		coeff[19] = offset[1];
		coeff[20] = offset[2];

		coeff[5] =
			((coeff[3] + coeff[4] + coeff[5]) & 0xfffe)
			- coeff[3] - coeff[4];
		coeff[8] = 0 - coeff[6] - coeff[7];
		coeff[11] = 0 - coeff[9] - coeff[10];
		coeff[18] -= (0x1000 - coeff[3] - coeff[4] - coeff[5]) >> 1;

		coeff[22] = 2;
		vpp_set_mtx_en_read();
		VSYNC_WRITE_VPP_REG(VPP_MATRIX_CTRL, 0);
		set_vpp_matrix(VPP_MATRIX_OSD,
			cur_osd_mtx, CSC_OFF);
		set_vpp_matrix(VPP_MATRIX_VD1,
			cur_vd1_mtx, CSC_OFF);
		set_vpp_matrix(VPP_MATRIX_POST,
			coeff, CSC_ON);
		vpp_set_mtx_en_write();
		restore_post_table = true;
	} else if (restore_post_table) {
		vpp_set_mtx_en_read();
		VSYNC_WRITE_VPP_REG(VPP_MATRIX_CTRL, 0);
		set_vpp_matrix(VPP_MATRIX_OSD,
			cur_osd_mtx, CSC_OFF);
		set_vpp_matrix(VPP_MATRIX_VD1,
			vd1_mtx_backup, cur_vd1_on);
		set_vpp_matrix(VPP_MATRIX_POST,
			post_mtx_backup, post_on_backup);
		vpp_set_mtx_en_write();
		restore_post_table = false;
	}
	return 0;
}
int candidate_dvll(
	int32_t on, uint32_t *coeff_orig, uint32_t bits)
{
	int32_t i;
	uint32_t coeff01, coeff23, coeff45, coeff67, coeff89;
	uint32_t scale, shift, offset[3];
	int32_t *coeff = dvll_RGB_to_YUV709l_coeff;

	if ((bits < 10) || (bits > 12))
		return -1;
	if (on && !coeff_orig)
		return -2;
	if (on) {
		/* only store the start one */
		if (cur_post_mtx !=
			dvll_RGB_to_YUV709l_coeff) {
			post_mtx_backup = cur_post_mtx;
			post_on_backup = cur_post_on;
			vd1_mtx_backup = cur_vd1_mtx;
			vd1_on_backup = cur_vd1_on;
		}
		coeff01 = coeff_orig[0];
		coeff23 = coeff_orig[1];
		coeff45 = coeff_orig[2];
		coeff67 = coeff_orig[3];
		coeff89 = coeff_orig[4] & 0xffff;
		scale = (coeff_orig[4] >> 16) & 0x0f;
		offset[0] = coeff_orig[5];
		offset[1] = 0; /* coeff_orig[6]; */
		offset[2] = 0; /* coeff_orig[7]; */

		coeff[0] = coeff[1] = coeff[2] = 0; /* pre offset */

		coeff[5] = (int32_t)((coeff01 & 0xffff) << 16) >> 16;
		coeff[3] = (int32_t)coeff01 >> 16;
		coeff[4] = (int32_t)((coeff23 & 0xffff) << 16) >> 16;
		coeff[8] = (int32_t)coeff23 >> 16;
		coeff[6] = (int32_t)((coeff45 & 0xffff) << 16) >> 16;
		coeff[7] = (int32_t)coeff45 >> 16;
		coeff[11] = (int32_t)((coeff67 & 0xffff) << 16) >> 16;
		coeff[9] = (int32_t)coeff67 >> 16;
		coeff[10] = (int32_t)((coeff89 & 0xffff) << 16) >> 16;

		if (scale > 12) {
			shift = scale - 12;
			for (i = 3; i < 12; i++)
				coeff[i] =
					(coeff[i] + (1 << (shift - 1)))
					>> shift;
		} else if (scale < 12) {
			shift = 12 - scale;
			for (i = 3; i < 12; i++)
				coeff[i] <<= shift;
		}

		/* post offset */
		coeff[18] = offset[0];
		coeff[19] = offset[1];
		coeff[20] = offset[2];

		coeff[5] =
			((coeff[3] + coeff[4] + coeff[5]) & 0xfffe)
			- coeff[3] - coeff[4];
		coeff[8] = 0 - coeff[6] - coeff[7];
		coeff[11] = 0 - coeff[9] - coeff[10];
		coeff[18] -= (0x1000 - coeff[3] - coeff[4] - coeff[5]) >> 1;

		coeff[22] = 2;
		vpp_set_mtx_en_read();
		VSYNC_WRITE_VPP_REG(VPP_MATRIX_CTRL, 0);
		set_vpp_matrix(VPP_MATRIX_OSD,
			cur_osd_mtx, CSC_OFF);
		set_vpp_matrix(VPP_MATRIX_VD1,
			cur_vd1_mtx, CSC_OFF);
		set_vpp_matrix(VPP_MATRIX_POST,
			coeff, CSC_ON);
		vpp_set_mtx_en_write();
		restore_post_table = true;
	} else if (restore_post_table) {
		vpp_set_mtx_en_read();
		VSYNC_WRITE_VPP_REG(VPP_MATRIX_CTRL, 0);
		set_vpp_matrix(VPP_MATRIX_OSD,
			cur_osd_mtx, CSC_OFF);
		set_vpp_matrix(VPP_MATRIX_VD1,
			vd1_mtx_backup, vd1_on_backup);
		set_vpp_matrix(VPP_MATRIX_POST,
			post_mtx_backup, post_on_backup);
		vpp_set_mtx_en_write();
		restore_post_table = false;
	}
	return 0;
}
#define EOTF_LUT_SIZE 33
#define OSD_OETF_LUT_SIZE 41
#define VIDEO_OETF_LUT_SIZE 289
void copy_0_0(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < OSD_OETF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < OSD_OETF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (r && r_map)
			for (i = 0; i < OSD_OETF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_0_1(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < OSD_OETF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < OSD_OETF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (b && b_map)
			for (i = 0; i < OSD_OETF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_1_0(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (r && r_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_1_1(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (b && b_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_2_0(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (r && r_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_2_1(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (b && b_map)
			for (i = 0; i < EOTF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_3_0(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < VIDEO_OETF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < VIDEO_OETF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (r && r_map)
			for (i = 0; i < VIDEO_OETF_LUT_SIZE; i++)
				b_map[i] = b[i];}
void copy_3_1(unsigned *r,unsigned *g,unsigned *b,unsigned *r_map,unsigned *g_map,unsigned *b_map){int i;if (r && r_map)
			for (i = 0; i < VIDEO_OETF_LUT_SIZE; i++)
				r_map[i] = r[i];
		if (g && g_map)
			for (i = 0; i < VIDEO_OETF_LUT_SIZE; i++)
				g_map[i] = g[i];
		if (b && b_map)
			for (i = 0; i < VIDEO_OETF_LUT_SIZE; i++)
				b_map[i] = b[i];}

int main(int argc,char **argv){int a,b,bits,variant;
if(argc==1){for(a=0;a<2;a++)for(b=0;b<2;b++)for(bits=10;bits<=12;bits++)for(variant=0;variant<2;variant++){
uint32_t coeff[8]={1024U<<16,0,1024U<<16,0,(12U<<16)|1024U,0,0,0};cur_post_mtx=initial_post;cur_vd1_mtx=initial_vd1;cur_post_on=b;cur_vd1_on=a;restore_post_table=false;
if(variant){candidate_dvll(1,coeff,bits);candidate_dvll(0,NULL,bits);}else{enable_rgb_to_yuv_matrix_for_dvll(1,coeff,bits);enable_rgb_to_yuv_matrix_for_dvll(0,NULL,bits);}
printf("D %d %d %d %d %d %d %d %d\n",a,b,bits,variant,cur_vd1_on,cur_post_on,cur_vd1_mtx==initial_vd1,cur_post_mtx==initial_post);}
return 0;}
{unsigned r[512],g[512],bmap[512],rm[512],gm[512],bm[512];int branch=atoi(argv[1]),impl=atoi(argv[2]),mask=atoi(argv[3]),i;
for(i=0;i<512;i++){r[i]=1+i;g[i]=100+i;bmap[i]=200+i;rm[i]=1000+i;gm[i]=2000+i;bm[i]=3000+i;}
#define CALL(n) if(impl)copy_##n##_1(mask&1?r:NULL,mask&2?g:NULL,mask&4?bmap:NULL,rm,gm,bm);else copy_##n##_0(mask&1?r:NULL,mask&2?g:NULL,mask&4?bmap:NULL,rm,gm,bm)
switch(branch){case 0:CALL(0);break;case 1:CALL(1);break;case 2:CALL(2);break;case 3:CALL(3);break;}
printf("L %d %d %d %u %u %u\n",branch,impl,mask,rm[0],gm[0],bm[0]);}
return 0;}
