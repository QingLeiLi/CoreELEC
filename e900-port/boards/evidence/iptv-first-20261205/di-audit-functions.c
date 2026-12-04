#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
#define MESON_CPU_MAJOR_ID_G12A 0x28
#define MESON_CPU_MAJOR_ID_G12B 0x29
#define MESON_CPU_MAJOR_ID_GXLX 0x26
static unsigned cpu,registers[0x4000];
static unsigned short line_num_pre_frst=5;
static bool cpu_after_eq(unsigned x){return cpu>=x;}
static bool is_meson_txlx_cpu(void){return cpu==0x24;}
static void wr(unsigned r,unsigned v){registers[r]=v;}
static void bits(unsigned r,unsigned v,unsigned start,unsigned len){unsigned m=((1U<<len)-1)<<start;registers[r]=(registers[r]&~m)|((v<<start)&m);}
#define RDMA_WR wr
#define DI_Wr wr
#define RDMA_WR_BITS bits
#define DI_Wr_reg_bits bits
#define DI_CHAN2_GEN_REG3 0x20aa
#define DI_IF1_GEN_REG3 0x20a7
#define DI_IF2_GEN_REG3 0x2022
#define DI_INP_GEN_REG3 0x20a8
#define DI_INTR_CTRL ((0x1730)) 
#define DI_MEM_GEN_REG3 0x20a9
#define DI_MTN_1_CTRL1 ((0x1740)) 
#define DI_MTN_1_CTRL4 ((0x1743)) 
#define DI_MTN_1_CTRL7 ((0x17aa)) 
#define DI_MTN_CTRL ((0x170b)) 
#define DI_MTN_CTRL1 ((0x170c)) 
#define DI_PRE_GL_CTRL 0x20ab
#define DI_PRE_HOLD ((0x1733)) 
#define VD1_IF0_GEN_REG3 0x1aa7
#define DI_IF0_LUMA_FIFO_SIZE 0x203A
#define DI_ARB_CTRL ((0x170f)) 
void di_hpre_gl_sw(bool on)
{
	if (!cpu_after_eq(MESON_CPU_MAJOR_ID_G12A))
		return;
	if (on)
		RDMA_WR(DI_PRE_GL_CTRL,
			0x80200000 | line_num_pre_frst);
	else
		RDMA_WR(DI_PRE_GL_CTRL, 0xc0000000);
}
static void ma_di_init(void)
{
	/* 420->422 chrome difference is large motion is large,flick */
	DI_Wr(DI_MTN_1_CTRL4, 0x01800880);
	DI_Wr(DI_MTN_1_CTRL7, 0x0a800480);
	/* mtn setting */
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12B)) {
		DI_Wr_reg_bits(DI_MTN_CTRL, 1, 0, 1);
		DI_Wr_reg_bits(DI_MTN_CTRL, 1, 30, 1);
		DI_Wr_reg_bits(DI_MTN_CTRL, 0xf, 24, 4);
		DI_Wr(DI_MTN_1_CTRL1, 0x202015);
	} else
		DI_Wr(DI_MTN_1_CTRL1, 0xa0202015);
	/* invert chan2 field num */
	DI_Wr(DI_MTN_CTRL1, (1 << 17) | 2);
		/* no invert chan2 field num from gxlx*/
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_GXLX))
		DI_Wr(DI_MTN_CTRL1, 2);

}
void di_interrupt_ctrl(unsigned char ma_en,
	unsigned char det3d_en, unsigned char nrds_en,
	unsigned char post_wr, unsigned char mc_en)
{

	RDMA_WR_BITS(DI_INTR_CTRL, ma_en?0:1, 17, 1);
	RDMA_WR_BITS(DI_INTR_CTRL, ma_en?0:1, 20, 1);
	RDMA_WR_BITS(DI_INTR_CTRL, mc_en?0:3, 22, 2);
	/* enable nr wr int */
	RDMA_WR_BITS(DI_INTR_CTRL, 0, 16, 1);
	RDMA_WR_BITS(DI_INTR_CTRL, post_wr?0:1, 18, 1);
	/* mask me interrupt hit abnormal */
	RDMA_WR_BITS(DI_INTR_CTRL, 1, 21, 1);
	/* mask hist interrupt */
	RDMA_WR_BITS(DI_INTR_CTRL, 1, 19, 1);
	RDMA_WR_BITS(DI_INTR_CTRL, det3d_en?0:1, 24, 1);
	RDMA_WR_BITS(DI_INTR_CTRL, nrds_en?0:1, 25, 1);
	/* clean all pending interrupt bits */
	RDMA_WR_BITS(DI_INTR_CTRL, 0xffff, 0, 16);
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A))
		RDMA_WR_BITS(DI_INTR_CTRL, 3, 30, 2);
	else
		RDMA_WR_BITS(DI_INTR_CTRL, 0, 30, 2);
}
static void pre_hold_block_mode_config(void)
{
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {
		DI_Wr(DI_PRE_HOLD, 0);
		/* go field after 2 lines */
		#ifdef OLD_PRE_GL
		DI_Wr(DI_PRE_GL_CTRL, (0x80000000|line_num_pre_frst));
		#else
		di_hpre_gl_sw(false);
		#endif
	} else if (is_meson_txlx_cpu()) {
		/* setup pre process ratio to 66.6%*/
		DI_Wr(DI_PRE_HOLD, (1 << 31) | (1 << 16) | 3);
		/* block len, after block insert null req to balance reqs */
		DI_Wr_reg_bits(DI_INP_GEN_REG3, 0, 4, 3);
		DI_Wr_reg_bits(DI_MEM_GEN_REG3, 0, 4, 3);
		DI_Wr_reg_bits(DI_CHAN2_GEN_REG3, 0, 4, 3);
		DI_Wr_reg_bits(DI_IF1_GEN_REG3, 0, 4, 3);
		DI_Wr_reg_bits(DI_IF2_GEN_REG3, 0, 4, 3);
		DI_Wr_reg_bits(VD1_IF0_GEN_REG3, 0, 4, 3);
	} else {
		DI_Wr(DI_PRE_HOLD, (1 << 31) | (31 << 16) | 31);
	}
}
static void arb(void){unsigned short fifo_size_di=0xc0;
	if (cpu_after_eq(MESON_CPU_MAJOR_ID_G12A)) {
		DI_Wr(DI_IF0_LUMA_FIFO_SIZE, fifo_size_di);
		DI_Wr(DI_ARB_CTRL, 0);
	} else {
		/* enable di all arb */
		DI_Wr_reg_bits(DI_ARB_CTRL, 0xf0f, 0, 16);
	}
}

int main(void){unsigned cpus[]={0x21,0x2a,0x28,0x29},i;
 for(i=0;i<4;i++){
  cpu=cpus[i];for(unsigned j=0;j<0x4000;j++)registers[j]=0;ma_di_init();di_interrupt_ctrl(1,0,0,0,0);pre_hold_block_mode_config();arb();
  printf("cpu=0x%x motion=0x%x hold=0x%x intr=0x%x arb=0x%x\n",cpu,registers[DI_MTN_1_CTRL1],registers[DI_PRE_HOLD],registers[DI_INTR_CTRL],registers[DI_ARB_CTRL]);
 }
 return 0;
}
