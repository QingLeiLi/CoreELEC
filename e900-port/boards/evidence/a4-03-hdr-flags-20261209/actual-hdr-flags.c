#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;typedef unsigned int uint;
#define VMODE_LCD 1
struct master_display_info_s {uint present_flag,primaries[3][2],white_point[2];};
struct vinfo_s {struct master_display_info_s master_display_info;int mode;struct {uint lumi_max;} hdr_info;};
struct vframe_master_display_colour_s {uint present_flag,luminance[2];};
uint hdr_flag;int curve_calls;
void cal_out_curve(uint n){curve_calls++;}
#define INORM	50000
static u32 bt709_primaries[3][2] = {
	{0.30 * INORM + 0.5, 0.60 * INORM + 0.5},	/* G */
	{0.15 * INORM + 0.5, 0.06 * INORM + 0.5},	/* B */
	{0.64 * INORM + 0.5, 0.33 * INORM + 0.5},	/* R */
};
static u32 bt2020_primaries[3][2] = {
	{0.17 * INORM + 0.5, 0.797 * INORM + 0.5},	/* G */
	{0.131 * INORM + 0.5, 0.046 * INORM + 0.5},	/* B */
	{0.708 * INORM + 0.5, 0.292 * INORM + 0.5},	/* R */
};
static u32 bt709_white_point[2] = {
	0.3127 * INORM + 0.5, 0.3290 * INORM + 0.5
};
static u32 bt2020_white_point[2] = {
	0.3127 * INORM + 0.5, 0.3290 * INORM + 0.5
};
static int check_primaries(
	/* src primaries and white point */
	uint (*p)[3][2],
	uint (*w)[2],
	/* dst display info from vinfo */
	const struct vinfo_s *v,
	/* prepare src and dst color info array */
	int64_t (*si)[4][2], int64_t (*di)[4][2])
{
	int i, j;
	/* always calculate to apply scale factor */
	int need_calculate_mtx = 1;
	const struct master_display_info_s *d;

	/* check and copy primaries */
	if (hdr_flag & 1) {
		if (((*p)[0][1] > (*p)[1][1])
			&& ((*p)[0][1] > (*p)[2][1])
			&& ((*p)[2][0] > (*p)[0][0])
			&& ((*p)[2][0] > (*p)[1][0])) {
			/* reasonable g,b,r */
			for (i = 0; i < 3; i++)
				for (j = 0; j < 2; j++) {
					(*si)[i][j] = (*p)[(i + 2) % 3][j];
				if ((*si)[i][j] !=
				bt2020_primaries[(i + 2) % 3][j])
					need_calculate_mtx = 1;
				}
		} else if (((*p)[0][0] > (*p)[1][0])
			&& ((*p)[0][0] > (*p)[2][0])
			&& ((*p)[1][1] > (*p)[0][1])
			&& ((*p)[1][1] > (*p)[2][1])) {
			/* reasonable r,g,b */
			for (i = 0; i < 3; i++)
				for (j = 0; j < 2; j++) {
					(*si)[i][j] = (*p)[i][j];
					if ((*si)[i][j] !=
					bt2020_primaries[(i + 2) % 3][j])
						need_calculate_mtx = 1;
				}
		} else {
			/* source not usable, use standard bt2020 */
			for (i = 0; i < 3; i++)
				for (j = 0; j < 2; j++)
					(*si)[i][j] =
						bt2020_primaries
						[(i + 2) % 3][j];
		}
		/* check white point */
		if (need_calculate_mtx == 1) {
			if (((*w)[0] > (*si)[2][0]) &&
				((*w)[0] < (*si)[0][0]) &&
				((*w)[1] > (*si)[2][1]) &&
				((*w)[1] < (*si)[1][1])) {
				for (i = 0; i < 2; i++)
					(*si)[3][i] = (*w)[i];
			} else {
				for (i = 0; i < 3; i++)
					for (j = 0; j < 2; j++)
						(*si)[i][j] =
					bt2020_primaries[(i + 2) % 3][j];

				for (i = 0; i < 2; i++)
					(*si)[3][i] = bt2020_white_point[i];
				/* need_calculate_mtx = 0; */
			}
		} else {
			if (((*w)[0] > (*si)[2][0]) &&
				((*w)[0] < (*si)[0][0]) &&
				((*w)[1] > (*si)[2][1]) &&
				((*w)[1] < (*si)[1][1])) {
				for (i = 0; i < 2; i++) {
					(*si)[3][i] = (*w)[i];
					if ((*si)[3][i] !=
					bt2020_white_point[i])
						need_calculate_mtx = 1;
				}
			} else {
				for (i = 0; i < 2; i++)
					(*si)[3][i] = bt2020_white_point[i];
			}
		}
	} else {
		/* use standard bt2020 */
		for (i = 0; i < 3; i++)
			for (j = 0; j < 2; j++)
				(*si)[i][j] = bt2020_primaries[(i + 2) % 3][j];
		for (i = 0; i < 2; i++)
			(*si)[3][i] = bt2020_white_point[i];
	}

	/* check display */
	if ((v->master_display_info.present_flag) && (hdr_flag & 2)) {
		d = &v->master_display_info;
		for (i = 0; i < 3; i++) {
			for (j = 0; j < 2; j++) {
				(*di)[i][j] = d->primaries[(i + 2) % 3][j];
				if ((*di)[i][j] !=
				bt709_primaries[(i + 2) % 3][j])
					need_calculate_mtx = 1;
			}
		}
		for (i = 0; i < 2; i++) {
			(*di)[3][i] = d->white_point[i];
			if ((*di)[3][i] != bt709_white_point[i])
				need_calculate_mtx = 1;
		}
		if (v->mode == VMODE_LCD)
			cal_out_curve(v->hdr_info.lumi_max);
	} else {
		for (i = 0; i < 3; i++) {
			for (j = 0; j < 2; j++)
				(*di)[i][j] = bt709_primaries[(i + 2) % 3][j];
		}
		for (i = 0; i < 2; i++)
			(*di)[3][i] = bt709_white_point[i];
	}
	return need_calculate_mtx;
}
int adjust0(struct vframe_master_display_colour_s *master_info,int *sat){int need_adjust_contrast_saturation=0,max_lumin=10000,saturation_offset=0;int extra_sat_lut[]={16,32};		need_adjust_contrast_saturation = 0;
		saturation_offset =	0;
		if (hdr_flag & 8) {
			need_adjust_contrast_saturation |= 2;
			saturation_offset =	extra_sat_lut[0];
		}
		if (master_info->present_flag & 1) {
			max_lumin = master_info->luminance[0]
				/ 10000;
			if ((max_lumin <= 1200) && (max_lumin > 0)) {
				if (hdr_flag & 4)
					need_adjust_contrast_saturation |= 1;
				if (hdr_flag & 8)
					saturation_offset =
						extra_sat_lut[1];
			}
		}
*sat=saturation_offset;return need_adjust_contrast_saturation;}
int adjust1(struct vframe_master_display_colour_s *master_info,int *sat){int need_adjust_contrast_saturation=0,max_lumin=10000,saturation_offset=0;int extra_sat_lut[]={16,32};		need_adjust_contrast_saturation = 0;
		saturation_offset =	0;
		if (hdr_flag & 8) {
			need_adjust_contrast_saturation |= 2;
			saturation_offset =	extra_sat_lut[0];
		}
		if (master_info->present_flag & 1) {
			max_lumin = master_info->luminance[0]
				/ 10000;
			if ((max_lumin <= 1200) && (max_lumin > 0)) {
				if (hdr_flag & 4)
					need_adjust_contrast_saturation |= 1;
				if (hdr_flag & 8)
					saturation_offset =
						extra_sat_lut[1];
			}
		}
*sat=saturation_offset;return need_adjust_contrast_saturation;}

int main(void){int source_case,display,lcd,white,flag,i,j,ret;uint prim[3][2],wp[2];int64_t si[4][2],di[4][2];struct vinfo_s v={0};
for(source_case=0;source_case<3;source_case++)for(display=0;display<2;display++)for(lcd=0;lcd<2;lcd++)for(white=0;white<2;white++)for(flag=0;flag<2;flag++){
memcpy(prim,bt2020_primaries,sizeof(prim));if(source_case==1){for(i=0;i<3;i++)for(j=0;j<2;j++)prim[i][j]=bt2020_primaries[(i+2)%3][j];}else if(source_case==2)memset(prim,0,sizeof(prim));
memcpy(wp,bt2020_white_point,sizeof(wp));if(white)memset(wp,0,sizeof(wp));
memcpy(v.master_display_info.primaries,bt709_primaries,sizeof(bt709_primaries));memcpy(v.master_display_info.white_point,bt709_white_point,sizeof(bt709_white_point));v.master_display_info.present_flag=display;v.mode=lcd;v.hdr_info.lumi_max=1000;
memset(si,0,sizeof(si));memset(di,0,sizeof(di));curve_calls=0;hdr_flag=flag?0x13:0xf;
ret=check_primaries(&prim,&wp,&v,&si,&di);printf("P %d %d %d %d %x %d %d",source_case,display,lcd,white,hdr_flag,ret,curve_calls);
for(i=0;i<4;i++)for(j=0;j<2;j++)printf(" %lld %lld",(long long)si[i][j],(long long)di[i][j]);puts("");}
{int helper,present,lumin,sat,flags[]={0xf,0x13,0x1f};int lumins[]={0,1,100,1200,1201,10000};struct vframe_master_display_colour_s m={0};
for(helper=0;helper<2;helper++)for(present=0;present<2;present++)for(lumin=0;lumin<6;lumin++)for(flag=0;flag<3;flag++){
hdr_flag=flags[flag];m.present_flag=present;m.luminance[0]=lumins[lumin]*10000;
ret=helper?adjust1(&m,&sat):adjust0(&m,&sat);printf("A %d %d %d %x %d %d\n",helper,present,lumins[lumin],hdr_flag,ret,sat);}}
return 0;}
