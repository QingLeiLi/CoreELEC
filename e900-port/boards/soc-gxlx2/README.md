# GXLX2 / E900V21C 硬件与兼容性档案

寄存器与驱动说明：[统一参考索引](REGISTERS-AND-DRIVERS.md)。包含字段依据、调用链、手册入口及未决项。

[A4-07 矩阵/LUT 已补审](A4-07-CACHE-RESTORE-REVIEW.md)。[A5-02 已核对 OSD RDMA 与开关层](A5-02-OSD-LIFECYCLE.md)，[A5-03 已核对 HDMI 分发和 PHY/PLL/HPD](A5-03-HDMI-DISPATCH.md)，[A5-04 已核对 Kodi 晚接 HDMI](A5-04-KODI-HOTPLUG.md)。[A6-01 已核对普通 H.264 / Canvas](A6-01-H264-CANVAS.md)。[A6-02 已核对 MMU、双写及 DMC 写者](A6-02-H264-MMU.md)。[A7-01 已核对原生 HEVC DMC](A7-01-HEVC-DMC.md)。[A7-02 已核对 HEVC 时钟、MMU 与 SAO](A7-02-HEVC-CLOCK-SAO.md)。[A7-03 已核对 VP9](A7-03-VP9.md)。[A7-04 已核对 MPEG-2、MPEG-4 与 AV1](A7-04-MPEG-AV1.md)。[A7-05 已盘点余下解码模块](A7-05-REMAINING-CODECS.md)。[A8-01 已核对 HDR10/HLG](A8-01-HDR10-HLG-DISPATCH.md)。[A8-02 已核对 Dolby/DVLL](A8-02-DOLBY-DVLL.md)。[A8-03 已核对动态 HDR](A8-03-DYNAMIC-HDR.md)。[A9-01 已核对媒体时钟](A9-01-MEDIA-CLOCKS.md)。[A9-02 已核对复位与供电](A9-02-MEDIA-POWER-RESET.md)。[A9-03 已核对共享 RDMA](A9-03-RDMA-MANAGER.md)。[A9-04 已核对 Canvas](A9-04-CANVAS-OWNERSHIP.md)。[A9-05 已核对 PSCI/BL31](A9-05-PSCI-BL31-ABI.md)。[A10-01 已核对板级 DT 与存储启动](A10-01-STORAGE-BOOT.md)。[A10-02 已核对 SDIO/UHS 和 Wi-Fi](A10-02-SDIO-WIFI.md)。[A10-03 已核对 Ethernet/PHY 和有线唤醒](A10-03-ETHERNET-PHY.md)。[A10-04 已核对蓝牙绑定、恢复及遥控器](A10-04-BLUETOOTH.md)。[A10-05 已核对红外与 AO 唤醒](A10-05-IR-WAKE.md)。[A10-06 已核对 PM 与唤醒入口](A10-06-PM-WAKE.md)。[A11-01 已核对 Kodi/GPU 装配](A11-01-KODI-GPU.md)。[A11-02 已核首启与升级](A11-02-FIRST-BOOT.md)。[A11-03 已核更新与 AML 交付](A11-03-UPDATE-AML.md)。下一项 A12 汇总与验收。

前一小批：[A4-06白平衡与共享矩阵](A4-06-WHITEBALANCE.md)。默认WB关/独立增益；可选矩阵selector有单行未启用候选，缓存交错与系数继承分开记录。

前一小批：[A4-05 PQ使能/过滤及候选修正](A4-05-PQ-CONTROL.md)。确认legacy VADJ2保护地址/位错误与共享CTRL提前返回，候选仅归档、未启用。

前一小批：[A4-04 VADJ锁存与恢复条件](A4-04-VADJ-LIFECYCLE.md)。软件归零不等于硬件即刻归零；有效帧消费后模型恢复同用户基准，默认2a已选legacy。

前一小批：[A4-03 HDR策略位与消费者](A4-03-HDR-FLAGS.md)。不是HDR2/layout开关；低两位相同，2a关闭可选亮度offset，bit4策略调用受布局门禁。

前一小批：[A4-02混合位宽字段与初始化来源](A4-02-BITDEPTH-CONTRACT.md)。2a不进probe位深profile；部分寄存器保留既有值，硬件格式仍待证。

前一小批：[A4-01背景色输入/打包/覆盖](A4-01-BACKGROUND.md)。eight2ten普通分支只换槽；auto标志默认关闭，开启后另有后写覆盖。

前一小批：[A3-03速度估算/skip策略](A3-03-SPEED-CHECK.md)。422纵向缩小才消费125/205；不是寄存器布局缺陷，硬件最佳值未证。

前一小批：[A3-02 PPS控制与有效层](A3-02-PPS-CONTROL.md)。bit24提交差异已隔离；默认VD2无PPS提交，硬件能力仍待证，下一速度估算。

前一小批：[A3-01 SR生命周期及窗口/总控区别](A3-01-SR-LIFECYCLE.md)。默认初始化/提交/关闭已审首批；未全审手工入口和恢复。

前一小批：[A2-03 Dolby匹配与PQ表内容](A2-03-VE-REACHABILITY.md)。归档DT无Dolby匹配；内置表检查未发现VE目标，动态输入仍未决。

已推进：[A2-01 VPP输出尺寸与路径白盒](A2-01-VPP-OUTPUT-REVIEW.md)。

执行计划：[分阶段能力审查总表 A0–A12](CPU-CAPABILITY-AUDIT-PLAN.md)。

最新：[2026-12-09剩余非legacy分支逐项审计](LEGACY-BRANCH-FOLLOWUP-20261209.md)。

更新2026-12-05；本轮源码基准`cd41cd4757`正在由用户构建。目的：把身份、模块差异、已做试验和代码入口放在一起，后续先查本档案，避免重新猜代际。它是开发知识库，不是芯片厂商规格书或已通过全部测试的承诺。

- [VPP、格式器、PPS及dummy data白盒记录](VPP-MIF-PPS-NOTES.md)
- [本轮固定源码/函数位置/哈希](source-index-20261205.json)
- [全量CPU分发盘点、边界与阶段计划](../CPU-DISPATCH-AUDIT-20261205.md)
- [DI修正与待验标准](../DI-LEGACY-REPAIR-20261205.md)

## 1. 先区分三个层次

| 层次 | 本机记录 | 证据/限制 |
|---|---|---|
| 板级实物 | 创维E900V21C，S905L3-B/GXLX2，1GB DDR3L、8GB eMMC、UWE5621DS | 用户提供的硬件资料及此前系统记录；不是本轮重新测量的芯片规格 |
| 软件识别 | GXLX2 major ID=0x2a；Android曾读到gxlx2_p291_1g | 更换固件的model曾显示E900V22E/p201_iptv，不能拿固件产品名反推主板；CPU API结果也要注明识别来源 |
| 模块能力 | DI、VPP/CSC、HDMI访问、解码、时钟、存储分别决定 | 不存在一个安全的全局legacy/G12开关；软件选择与真实硬件能力也不是同一层证据 |

GXL=0x21、G12A=0x28、G12B=0x29、GXLX2=0x2a、SM1=0x2b，是固定源码中的枚举数值。`cpu_after_eq()`直接做数值比较，因此2a会满足>=G12A/B；这不是芯片寄存器布局等同G12B的证明。内核和外置media_modules的CPU枚举是独立接口，必须两边查，不能只修改其中一个。

本机运行过ARM64内核加ARM32 Kodi用户态，不能把用户态位数误认为SoC不支持ARM64，也不能把Armbian可启动视作CE媒体链路已适配。

## 2. 模块兼容矩阵：目前知道什么

| 模块 | 代码/实机依据 | 当前选择 | 不可推广的结论 |
|---|---|---|---|
| SoC身份 | 内核0001和media0001显式加入GXLX2匹配，板级CPU compatible独立 | 保留0x2a | 不全局改GXL，也不全局改G12A |
| DI数据通路 / IRQ分离 | 0065 legacy写值落地后完成位0→3仍缺IRQ；单bit31使IRQ25→26、ready0→1 | MIF/NR继续0065/66 legacy；0067独立IRQ汇总mode2，初始化与ACK同步 | 单pulse支持首个IRQ阻塞点；持续默认DI/重播/质量仍待新构建 |
| VPP/CSC/PQ | 全legacy策略的历史播放对照；0066合并55处现有例外 | G12A寄存器边界统一走公共函数，GXLX2返回false | 55处是等价重构；其它TXL/TXLX/G12B细分判断没有因此全部证明正确 |
| VD1 MIF | 原legacy地址与G12探针曾分别测试；G12 VD1 GEN0x3200与旧SR0 size地址冲突曾实测 | 当前保留既有legacy MIF与SR能力保护，详见0008/0009/0021/0030 | 不能混用一个模块的新寄存器表和另一个模块的旧写者；数值地址可映射不等于安全访问 |
| HDMI | 0002保持GXL逻辑chip_type，另加GXLX2直接寄存器访问；现机已有菜单/声音 | 保留逻辑身份与访问方式分离 | 直接映射访问不意味着PHY、VPP、DI都变成G12 |
| OSD | 使用DT匹配的osd_device_data；源码osd_gxl.cpu_id为GXL | 先追DT数据来源，再审OSD的比较 | OSD里的cpu_id字段未必是全局真实2a；不能见>=G12就替换 |
| 解码器 | 社区TVBian补丁把HEVC/VP9按G12A类处理，同时保留HEVC前端时钟/SAO linealign/DMC等例外 | 本项目暂保留既有解码选择，按codec独立审计 | 社区实现/说明不是本板全格式验收；不能套用DI的GXL能力等级 |
| 时钟 | media的clkg12注册表本就服务多种旧SoC，0002显式加入GXLX2；DI缺可选clkb仅ENOENT特殊处理 | 保留已有表及限定错误处理 | 文件名clkg12不等于所有调用者是纯G12；不能把所有缺失时钟一律忽略 |
| DDR/eMMC/SDIO、PHY、PM | 各自DT/控制器/BL契约，已有独立文档与实机验收边界 | 不接入VPP/DI代际函数 | 显示使用legacy不意味着存储或唤醒接口也应按GXL改写 |

## 3. 集中能力定义的准确含义

0066生成内核公共头`include/linux/amlogic/media/utils/meson_compat.h`：

- `meson_di_capability_id(legacy_gxlx2)`：仅DI寄存器能力等级；开启时GXLX2局部返回GXL，关闭时返回真实CPU；全局识别不变。
- `meson_di_irq_mode(legacy_gxlx2)`：0067新增，GXLX2 legacy模式使用2（bit31=1、bit30=0），与MIF/NR代际独立；其余CPU及显式opt-out保留原raw阈值。首个中断/ready有单bit实证，持续播放待验。
- `di_get_capability_id()`：DI导出的查询，video侧DI写者使用，避免局部模块开关与下游消费者分裂。
- `meson_vpp_has_g12a_layout()`：集中已有VPP/CSC G12A边界例外。GXLX2现在已返回false，不等下一阶段再统一翻转。

新硬件差异要增加清晰的能力定义或设备数据，不扩大各能力函数的含义。SR0是否可用仍由SR能力位决定；HDMI访问仍由其独立匹配数据决定；外置解码器仍须按自己的IP能力审计。

## 4. 证据等级与复用规则

1. 本机同boot、同流、实际完成/像素/用户画面：可以限定场景判断是否成功，不能自动外推所有格式。
2. 固定源码的真实函数与写入路径：能证明会写什么，不能证明该硬件支持该位或已完成输出。
3. 主线/社区对照：用于提出具体差异与试验，不直接等同本板硬件规格。
4. 通用S905X手册：是GXL参考，未经交叉确认不能把保留位直接当GXLX2寄存器定义。

每条记录都区分“支持/已验证”“候选”“已做阴性”“未检查”。检查源码时先定位实际调用路径，再查常量，最后才讨论试验；不能仅修改一个休眠/默认初始化以外的备用分支，就宣称改变了当前设备行为。

## 5. 历史结论索引：防止重复试验

- [MIF/SR碰撞、格式器bit29阴性、原尺寸PPS旁路](../HARDWARE-VIDEO-MIF-PROBE.md)：诊断191–194已确认清格式器bit29仍黑；196–200原尺寸/清PPS top仍黑。这些是当时黑屏的阴性，不能据此说相关位永远无影响，也不能无新依据重复。
- [丢失的初始化写与默认延迟完成路径](../VIDEO-REGISTER-INIT-FIX-20261123.md)：dummy data有GXLX2独立写者，不能只看原video_hw_init分支。
- [SR0初始化访问故障](../SR0-INIT-REGRESSION-20261124.md)：可读地址不能凭CPU排序认定安全。
- [社区参考与资料边界](../GXLX2-COMMUNITY-RESEARCH-20261121.md)：主线HDMI、TVBian、旧issue的具体价值与限制。
- [当前唯一执行入口](../VD1-VPP-CONVERGENCE.md)：决定下一步实机验证，不从历史资料自行恢复旧试法。

## 6. 可复查的源码出处

- [固定内核CPU定义](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/include/linux/amlogic/cpu_version.h)
- [固定CE外置解码CPU枚举](https://github.com/CoreELEC/media_modules-aml/blob/60561618f2bf154c1438d3c790b625ff01f215c3/drivers/common/chips/decoder_cpu_ver_info.h)
- [固定内核video_hw.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/video_sink/video_hw.c)；本项目有效源码还须按顺序应用patches/linux，不能直接拿上游行号与已打补丁行号比较。
- [主线v6.18 VPP](https://github.com/torvalds/linux/blob/v6.18/drivers/gpu/drm/meson/meson_vpp.c)、[寄存器常量](https://github.com/torvalds/linux/blob/v6.18/drivers/gpu/drm/meson/meson_registers.h)：本轮使用已有本地参考副本，哈希在source-index；在线重新打开失败，未声称本轮再次验证了远端内容。
- TVBian固定参考版本及补丁见上一项社区文档和source-index；社区补丁头的能力断言需对照它引用的具体BSP版本，不能当成当前CE固定media源码已经逐字段核验的结论。

后续追加资料必须保留版本、文件/函数、证据等级和适用模块；不把“同SoC”写成“每个IP都同代际”。
