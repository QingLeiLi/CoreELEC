# GXLX2 寄存器与驱动参考

更新：2026-12-09。随审查增补；这是项目维护的说明，不是晶晨官方 GXLX2 完整手册。未取得能直接覆盖本芯片所有模块的公开手册，不用其他 SoC 的位定义替代本机验证。

## 来源与使用规则

每个条目区分：**手册定义、固定版本源码行为、实机证据、尚待确认**。驱动的注释也可能只适用于部分代际；源码写了某位，不代表该位在 GXLX2 上有相同物理作用。地址先注明总线和索引，不能直接当物理地址；RMW、W1C、RDMA 排队、直接 MMIO 分别记录。

固定内核：[CoreELEC/linux-amlogic 50c8e815](https://github.com/CoreELEC/linux-amlogic/tree/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41)。本项目有效源码还包含 `e900-port/patches/linux/`，不能只看链接中的上游文件。逐批证据保存有效文件 SHA256、行号和原文，后续变动据此追踪。

现有公开资料入口：

- [S905X 数据手册 v0.2](https://www.scs.stanford.edu/~zyedidia/docs/amlogic/s905x.pdf)：旧代参考，不是 GXLX2 手册。
- [S922X 数据手册 v0.2](https://www.scs.stanford.edu/~zyedidia/docs/amlogic/s922x.pdf#page=437)：DI 中断字段参考；其保留位定义不能直接推广到本芯片。
- [A311D2 数据手册](https://dl.khadas.com/products/vim4/datasheet/a311d2-datasheet-rev-c-0.2.pdf#page=665)：DI 中断模式交叉参考，不代表本板使用该芯片布局。

这些是已有研究的资料入口，未在本次重新下载 PDF；已核对的具体字段和实机适用性见下面专项证据。

## 当前已整理寄存器

| 寄存器 | 地址与已知字段 | 驱动、写入和限制 | 专项记录 |
| --- | --- | --- | --- |
| DI_INTR_CTRL | VCBUS 索引 `0x1730`；本项目物理映射 `0xd0105cc0`。低位完成状态含 W1C 语义；16/17 为屏蔽；bit31 为本机单次试验支持的中断汇总选择 | `deinterlace` 初始化、pre/post IRQ ACK 及可选检测 ACK 必须同步保留模式。不能用普通读改写把低位状态误清掉 | [0067 修复与实测](../DI-IRQ-ONEPULSE-20261206.md)；持续运行待新构建验收 |
| VPP_VE_ENABLE_CTRL | VCBUS 索引 `0x1da1`。源码：bit2 DNLP、bit3 black extension、bit4 chroma correction；bit5 被注释为 SR4 在 postblend 前/后的位置选择 | `video_sink/vpp.c`、`amvecm`、特定 Dolby 路径。bit5 的 GXLX2 物理定义及当前故障关联未证；不能把清零当修复 | [A2-02 写者和调用条件](A2-02-VE-CONTROL-REVIEW.md) |
| VPP_VE_H_V_SIZE | VCBUS 索引 `0x1da4`；驱动按高16位宽、低16位高写入 | `vpp_set_super_scaler_regs`；比较的是实际写值，不以寄存器有值判像素有效 | [A2-01](A2-01-VPP-OUTPUT-REVIEW.md) |
| VPP_OUT_H_V_SIZE / VPP_PSR_H_V_SIZE | 两个符号均为 VCBUS 索引 `0x1da5`；驱动使用高16位宽、低16位高 | scaler 写后，blend 还会写输出宽/field_height；不同名字不代表两处硬件 | [A2-01 写序列模型](A2-01-VPP-OUTPUT-REVIEW.md) |
| VPP_MATRIX_CTRL | VCBUS `0x1d5f`。矩阵 helper 的使能缓存覆盖 bits 0、4–7，写回经视频 VSYNC API | `amcsc.c` 从总线读，按运行状态直接写或排入视频 RDMA。寄存器读值不能代替软件表状态 | [A4-07](A4-07-CACHE-RESTORE-REVIEW.md) |
| VIU_OSD1_MATRIX_CTRL / EOTF_CTL / OETF_CTL | VCBUS `0x1a90/0x1ad4/0x1adc`。OSD 恢复对软件副本检查矩阵 bit0、EOTF bit31、OETF bits31:29 | GXL 设备数据选用 OSD reset RDMA，色彩表由单独句柄提交。字段按驱动解释，硬件触发结果仍需实测 | [A4-07](A4-07-CACHE-RESTORE-REVIEW.md) |
| VIU_OSD1_CTRL_STAT / VPP_MISC | VCBUS `0x1a10/0x1d26`。fetch 为前者 bit0，OSD1/2 postblend 为后者 bits12/13，共享 postblend 为 bit7 | OSD 请求与视频 legacy 混合均可写入 VPP_MISC。追普通 OSD 表、视频后写和硬件读回 | [A5-02](A5-02-OSD-LIFECYCLE.md) |
| RDMA_ACCESS_AUTO / RDMA_STATUS | VCBUS `0x1110/0x1115`。P291 RDMA-v1 CH3 配置判据为 AUTO mask `0xff000088` 下的 `0x01000080` | 0048 读回 CH3 配置，manager ISR 按通道消费状态。独立 reset 表的完成看其本身句柄 | [A5-02](A5-02-OSD-LIFECYCLE.md) |
| HHI_HDMI_PLL_CNTL / HHI_HDMI_PHY_CNTL0/1/3/5 | HHI 索引 `0xc8`、`0xe8/e9/eb/ed`。GXL 挂起代码使用 PLL bits28/30，PHY 关闭写 CTRL0/3/5 | HDMI 芯片类型来自 DT；直连属性不改变 HHI 选择。以实际模式和时序对照旧电视 | [A5-03](A5-03-HDMI-DISPATCH.md) |
| HDMITX_TOP_INTR_STAT / CLR | TOP 索引 `0x004/0x005`，本板由直连访问器按字读取/确认，HPD 升降沿在 bits1/2 | 处理程序分开维护原始与对外发布的 HPD，具备热插拔通知时仍须观察模式结果 | [A5-03](A5-03-HDMI-DISPATCH.md) |
| VDEC_ASSIST_CANVAS_BLK32 / ANC0_CANVAS_ADDR | DOS 索引 `0x005/0x0990`。普通 H.264 在 2a 为 Y/UV 各发一笔 assist 写，随后写相同 ANC packed 索引 | 外置媒体 `vmh264.c`。功能位义按写入表达式，2a 硬件必要性尚未单独测定 | [A6-01](A6-01-H264-CANVAS.md) |
| DMC_REQ_CTRL / DMC_CHAN_STS | DMC 索引 `0x00/0x32`，旧现场 DT 基址 `0xc8838000`。2a 的 VLD 修正选 bit13，HEVC 启停修正仅用 bit4 | 复位及流式 drain 尚会写 bit8，历史只恢复 bit8 可恢复 VPU/RDMA。区分准入与 idle，避免把复位尾部值当作间隔全程值 | [A6-02](A6-02-H264-MMU.md) |
| HEVC_ASSIST_MMU_MAP_ADDR / HEVC_SAO_CTRL1 / HEVC_DBLK_CFGB | DOS 索引 `0x3009/0x3602/0x350b`。2a MMU 选择前者；SAO bits1:0 为双写/压缩禁用，DBLK bits9:8 为双写/压缩使能 | 原生 HEVC SAO 配置保留 bits15:14。已测旧样本走压缩输出，线性双写的硬件 stride 待证 | [A7-02](A7-02-HEVC-CLOCK-SAO.md) |

表中 VE 位含义依据源码字段名、调用和注释，尚不是独立手册认证。未列出的位保留未知，不据此写寄存器。

## 驱动调用关系与阅读顺序

1. **显示尺寸与路径**：`video_hw.c:config_vd_pps` 准备参数，`vd_scaler_setting` / `vd1_scaler_setting` 调用 `vpp.c:vpp_set_super_scaler_regs`；`vpp_blend_update` 后续提交混合尺寸。VSYNC 宏表达准备/排队意图，不能替代落地读取或像素证据。
2. **PQ/色彩控制**：`amvecm` 接受配置和 ioctl，`amcm` 处理寄存器表，`amve` 处理 PQ 使能/屏蔽。动态表必须核对实际 addr/mask/value，不能只枚举寄存器符号。
3. **Dolby**：`amdolby_vision` 的局部 `cpu_id` 来自 DT match data；不是全局 `get_cpu_type()`。先确认设备匹配、功能启用和调用条件，再判定整字备份/恢复可达。
4. **DI**：将数据通路、硬件完成标志、中断汇总、GIC 投递、软件 ACK 分开追踪。0067 正是数据路径保持 legacy、IRQ 能力独立的例子。

全链路 Canvas/MIF/PPS 的既有材料见 [VPP-MIF-PPS-NOTES](VPP-MIF-PPS-NOTES.md)。每批新增寄存器需补：地址来源、字段证据、所有有效写者、初始化/提交/完成/关闭/恢复路径、读取副作用、正常/异常对照及未决项。没有新证据时，不能将“源码审过”升级成“硬件已验证”。

## 2026-12-09 条件补充

[A2-03](A2-03-VE-REACHABILITY.md)核对了实际归档DT与内置表：无Dolby节点匹配；31个表实例经C初始化和raw GXLX2地址映射，没有VE控制寄存器目标。不能把TXLX整字恢复或内置PQ表当作当前bit5实际写者；外部动态表和显式调试入口仍需独立证据。此结果只缩小写者范围，不确认VE bit5有硬件故障。

## SR 寄存器窗口与VPP总控

[A3-01](A3-01-SR-LIFECYCLE.md)区分VPP总控1d91/1d92与SR内部HVSIZE/SR2/SYNC。video头的SR0 HVSIZE=3200、SR1=3280；amvecm头分别定义3e00/3f00，GXLX2经offset helper映射到相同地址。不要跨头文件照抄裸地址或把VPP总控清零写入认作内部窗口访问。GXLX2默认不走精确型号限定的PQ SR表初始化；手工调试/动态表仍另计。

## PPS/格式器与速度策略

[A3-02](A3-02-PPS-CONTROL.md)：VPP_SC_MISC=VCBUS 1d19、VD2_SC_MISC=3958，均还需加当前misc_off。video.h定义bit24为LAST_LINE_FIX、bit16为TOP_EN。旁路只清bit16，再启用整字重写；残留bit24不是PPS正在处理的证明。当前legacy配置仅VD1支持PPS。VIU_VD1/2_FMT_CTRL旧表为1a68/1a88，bit29物理含义仍未证，保留此前单独清除仍黑的阴性。逐场phase写者没有CPU排序判断；上游速度估算bypass_ratio是软件负载策略，不属于寄存器布局能力，下一单独审查。

## 速度估算不是布局寄存器

[A3-03](A3-03-SPEED-CHECK.md)追到`vpp_bypass_ratio_config`→`vpp_process_speed_check`→skip/滤波重算。bypass_ratio默认GXL125/GXLX2 205；min_skip_ratio默认1250是另一参数。direct DI post与post-write条件不同，不能统称DI输出；前者按源码333MHz估计，后者使用VPU时钟。125/205仅在特定422纵向缩小分支进入公式，不能按legacy布局能力一并替换，也不能把源码估计时钟当实测。

## 背景色地址与打包

[A4-01](A4-01-BACKGROUND.md)：VPP_DUMMY_DATA1=VCBUS 1d69，新混合器POST_BLEND_BLEND_DUMMY_DATA=3968；与不带1的DUMMY_DATA分开。同色黑在GXLX2 test/auto写108080、RGB写1020080。eight2ten普通分支仅按10位字段打包8位数值，TXLX特定转换模式才额外乘4；函数名不是本板有效位宽的证明。video_background的bit24为软件自动标志，真正写硬件时被掩掉；标志关闭则无auto写入。stage/pixel钩子先于auto更新，不能把前置观测当最后写入。

## 位深/转换字段来源

[A4-02](A4-02-BITDEPTH-CONTRACT.md)整理1a07的bypass/extend、1d93的路径/dither、1d94/95的pre/post 14位u2s/s2u字段。1a0c是DOLBY_PATH_CTRL，不能与1d93混同。GXLX2未命中probe位深profile，默认视频延迟配置也不重置这些模式，不能把继承值当0或固定8/10/12位。MIF helper按精确G12A/B选地址，2a已选legacy；VD1输入位深不能直接推导DATA1格式。字段解释属于源码合同，尚非本板硬件认证。

## hdr_flag 与硬件地址分发分开

[A4-03](A4-03-HDR-FLAGS.md)：软件hdr_flag默认GXL/GXM=0xf、GXLX2=0x13。bit0/1控制primary选择；2/3参与legacy HDR/HLG的可选亮度offset；4在PIP输出策略中消费，调用受layout保护，不是HDR2寄存器使能。legacy另由hdr_support_process处理HLG策略。不要为切legacy直接把flag换成0xf；offset/latch仍需追到真实写入和恢复。

## VADJ消费与恢复条件

[A4-04](A4-04-VADJ-LIFECYCLE.md)：legacy VADJ_CTRL=1d40、Y=1d41、MA_MB=1d42、MC_MD=1d43。默认2a用这套地址；Y低8位存(cont+1024)>>3，色度写矩阵并使能CTRL bit0。offset和FLAG锁存是软件状态；CHECK_OUTPUT/无帧不消费，下一有效VD1帧才提交。越界对比度会先清latch后拒绝写入，实际可达性仍待证。色度解包需保留内核-fno-strict-overflow编译合同，普通C报错不代表当前ARM行为。

## PQ关闭保护与真正使能位

[A4-05](A4-05-PQ-CONTROL.md)交叉核对两个实际写者：legacy VADJ1/2均在1d40，分别bit0/bit2；1d44是VADJ2_Y而非使能。现有表过滤器用错地址/位，且VADJ1提前返回，候选合并legacy控制mask已验证但未安装。过滤保护只阻止表修改特定位，不是主动修复已有硬件状态；直接COLOR/显式VADJ/PQ配置仍可互相覆盖。DV恢复应用pq_cfg软件配置，不是恢复任意旧寄存器快照。

## 白平衡与矩阵共享字段

[A4-06](A4-06-WHITEBALANCE.md)：GAINOFF_CTRL0..4=1d6a..1d6e，CTRL0.bit31使能；MATRIX_CTRL=1d5f，bit6共用于legacy XVY矩阵，selector[10:8]为三位。可选矩阵WB只写两位的候选修正未安装。归档DT wb_en=0、wb_sel缺省，默认独立增益；开关不装载完整单位系数。CSC使能缓存可回写bit6，需区分真正发生的时序和合成可达交错，不据此宣称实机竞态。

## OSD 地址与设备身份

归档 DT 的 meson-fb 绑定 GXL 数据。共享数组前两项的 OSD1/2 控制分别为 1a10/1a30，画面块配置为 1a1b/1a3b，FIFO 为 1a2b/1a4b。备份和恢复使用 OSD 设备身份，实际 GXLX2 身份另用于启动时序。详见 [A5-01](A5-01-OSD-BINDING.md)。
