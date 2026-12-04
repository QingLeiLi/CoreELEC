# IPTV隔行视频：DI白盒定位

2026-12-05，同bootb20a456f，未改寄存器/旁路、未重启或重播。先前音视频stall仍保留，所有快照是运行中顺序采样，不是原子快照；不能用后期错误反推播放开始瞬间。

## 实机观测

- /sys/class/deinterlace/di0/frame_format=interlace。
- pre_di GIC78(设备树SPI46)中断计数四CPU全0。注册本身正常，不证明IRQ路由或硬件完成正常。
- provider状态pool7/free0/avail6是上游提供者状态，不应笼统称DI有六帧有效输出。
- debug/di/state：init_flag1、is_bypass0:0、mem_flag1、in_seq1/pre_ready_seq0、pre_de_busy1/pre_de_process_done0、pre_de_irq_timeout_count487。pre_ready/post_ready/display队列空。指向第一帧pre处理未完成，不是只有最终HDMI没信号。
- 寄存器快照：DI_ARB_CTRL170f=0；DI_PRE_HOLD1733=0；DI_MTN_1_CTRL1 1740=202015；DI_CLKG_CTRL1718=80000000；DI_INTR_CTRL1730=812c0000；PRE_GL20ab=0。
- 后读vdec计数42、err/drop13，与早先16/error0不同；不可把它写成整个直播硬解无错，更不能以该后期计数否定先前抓取窗口码流连续。

## 源码可证的误分支

实际固定内核50c8e8154c5aba3c7cd8438d04dd5fdd51733e41，原source tree无本轮源文件修改。cpu_after_eq直接比较get_cpu_type>=id；GXLX2=2a、G12B=29，DI内尚未隔离该比较。

| 函数 | GXL cpu21的写入意图 | GXLX2 cpu2a实际走向 | 本机值 |
|---|---|---|---|
| di_hw_init的仲裁分支 | DI_ARB_CTRL低16位=f0f | 当作G12，整寄存器=0 | 0 |
| pre_hold_block_mode_config | DI_PRE_HOLD=801f001f | 当作G12，=0并执行PRE_GL控制 | 0 |
| ma_di_init | DI_MTN_1_CTRL1=a0202015 | 当作G12B，=202015并改DI_MTN_CTRL | 202015 |
| di_interrupt_ctrl | DI_INTR_CTRL[31:30]=0 | 当作G12，=3 | 后期812c0000不等于初始化写值，不冒称这一项静态证明已命中 |
| set_di_flag | DI_IC_ID_GXL | 选择DI_IC_ID_G12B、intr_mode3 | ic_id/intr_mode未直接读出，仅源码推导 |

register.h明确DI_ARB_CTRL[15:0]为di_arb_req_en。**此项零值与pre无完成吻合，但尚未证明本硬件唯一根因**。时钟1718=80000000也是异常候选，须结合完整初始化/关层顺序解释，不能直接改零或fef60001。deinterlace.c di_reg_process_irq同样按>=TXLX选择新gate/nrwr_done控制，不走旧GXL DI_CLKG写入分支；修复不能只改一个intr_mode。

本地执行固定源码真实ma_di_init/di_interrupt_ctrl/pre_hold_block_mode_config、di_hw_init中的实际仲裁语句，MMIO mock结果见di-branch-audit.txt；它证明分支写值，不证明硬件适配完成。audit-di-branches.py保存本机复现脚本与提取C（源码哈希另存），不是CI或新硬件补丁。

## 当前结论

故障最早明确观测在DI pre提交后、pre完成中断/有效输出前；不是仅凭绿屏猜HDMI，也不是断言所有H264解码都正确。已找到DI漏做CPU家族隔离的具体源码缺口；本机三项读取与G12/G12B写值一致。

## 下一轮最小判别

用户先确认能观察，再保存原bypass_all0，通过既有模块参数临时bypass_all1并对同频道做一次干净Stop→Play；旁路若通，确认本机隔行直出可用、故障优先DI；若仍黑，停止叠加操作，再检查被堵后的状态是否需要正常复位。实验不改BL/永久参数，回退bypass_all0。此次尚未执行。

源码修复应限定DI子系统、保留CPU真实身份、梳理deinterlace.c/deinterlace_hw.c/nr_drv和相关分发，覆盖init/enable/reset/irq/disable路径；不能全局把2a伪装成21，也不能永久bypass代替硬件去隔行。新日志应有启动时actual CPU/DI策略、首帧pre提交及超时计数/IRQ和关键寄存器（有界），避免再凭后期快照反推首次写入。
