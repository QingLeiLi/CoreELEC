# GXLX2 隔行 DI 代际策略修正（2026-12-05）

**12月6日更新**：0065/66已实机，数据通路legacy寄存器生效但IRQ未恢复；单bit31获得IRQ/ready阳性，IRQ汇总能力必须与数据通路代际分开。0067已修初始化和ACK保持mode2，待ARM/持续默认播放验收。以下是0065原始设计，不能再把“所有DI控制均按GXL”当最终硬件结论；[新证据和补丁](DI-IRQ-ONEPULSE-20261206.md)。

## 依据与范围

本机 build20261204061256、bootb20a456f：CCTV14隔行流进入DI后首帧pre无完成，pre IRQ0、ready0，ARB/HOLD/MTN实读对应G12/G12B分支；临时DI旁路恢复画面，换CCTV1用户确认画面/声音正常。源内测试图与设备叠加已分开。证据见[evidence](evidence/iptv-first-20261205/README.md)与[白盒](evidence/iptv-first-20261205/DI-WHITEBOX.md)。这些证据支持修复DI代际分发，但尚未证明哪个寄存器是唯一根因。

新增 `linux/0065-gxlx2-legacy-di-capabilities.patch`，仅 decoder profile 默认选入。DI内部策略对GXLX2使用GXL能力等级；全局CPU版本仍为GXLX2，其他CPU沿用原分支。初始化、仲裁、时钟门控、buffer对齐、pre/post MIF、复位、完成中断、超时恢复、关层、NR/运动检测、AFBC与诊断寄存器选择统一使用该策略。共7个C文件：deinterlace、deinterlace_hw、deinterlace_mtn、nr_drv、di_afbc、detect3d、deinterlace_dbg。

统一替换DI内数值比较及GXL精确能力判断；其他家族的精确判断不改。di_pps中四个原始CPU比较只涉及 >=GXTVBB / !=GXBB，在GXL与GXLX2结果相同，保留。未修改外部VPU/HDMI/解码器身份或功能，未将bypass设为永久配置。当前GXL DI策略是有实机隔离和源码依据的修复候选，仍需ARM构建与硬件确认，不能将整个GXLX2硬件等同GXL。

## 开关与证据

- `di.e900_di_legacy=1` 默认；`/sys/module/di/parameters/e900_di_legacy` 只读。回退用内核启动参数 `di.e900_di_legacy=0` 后重启，恢复本补丁之前的DI分发。禁止播放中切换代际。
- `e900_di_trace` 默认0，可在播放前 `echo 1 > /sys/module/di/parameters/e900_di_trace`。新增 E900-DI submit、irq-entry、timeout-before-recovery，带in_seq/pre_ready_seq/busy/done/timeout及ARB/HOLD/MTN/CLK/INTR。各阶段独立每5秒4条；关闭后不读取这些寄存器。完成后写0关闭。
- 策略初始化打印actual_cpu/policy_cpu/legacy/intr_mode/ic_id。预期本机actual2a、policy21；不是全局CPU改成21。
- 快照为运行中顺序读回，不原子。submit不证明RDMA已执行，irq-entry不证明有效完成；必须对照pre IRQ增长、ready进展和用户画面。

## 已完成检查

- GNU89/GNU99严格编译真实策略头和真实DI硬件函数；每种标准6272组CPU/开关/中断参数/初始寄存器状态，对照所有写入轨迹与最终寄存器。GXLX2 legacy与GXL参考一致，其余CPU及opt-out保持原行为。覆盖ma_di_init、di_interrupt_ctrl、pre_hold_block_mode_config、di_hpre_gl_sw和真实di_hw_init仲裁分支；不是完整驱动执行。
- 真实snapshot函数：关闭/其他CPU不访问MMIO，三阶段限流独立；两种C标准通过。
- 全部补丁顺序应用、维护DTS一致性、安装器幂等/本地改动保护通过；新测试加入云端构建前置阶段。
- 增量缓存检查通过：Linux变化重建Linux及媒体模块，保留工具链。

## 下一轮实机判据

构建 `profile=decoder, target=image`；source_trace关闭，VDIN沿用原设置。只构建linux不会产出完整部署系统。本次没有推送或触发云端构建，也没有部署到设备。

部署后先确认策略日志及bypass_all=0，保持Wi-Fi管理与现有IPTV有线收流条件，播放前打开e900_di_trace。先同CCTV14隔行流：pre IRQ须增长、pre_ready_seq前进、timeout不持续增加，用户确认画面；再Stop/重播和CCTV1换台，最后回归本地H264/HEVC逐行流。测试图是否存在由源内容判定，不当作DI失败；去隔行质量、声音另按真实反馈验收。

若仍首帧超时，停止叠加寄存器试写，保存首次submit与timeout-before-recovery、/proc/interrupts和debugfs DI state/dumpreg，对照ARB/HOLD/CLK/INTR与旧故障态。修正后仍失败时，进一步查实际时钟/完成事件及MIF，而不是重新泛查HDMI。回退可用boot-only策略开关；临时bypass仅隔离，不是正式修复。

当前盒子仍为旧内核，最后读回No vdec、bypass_all=0；本轮仅本地源码改动，无设备写入或重启。
