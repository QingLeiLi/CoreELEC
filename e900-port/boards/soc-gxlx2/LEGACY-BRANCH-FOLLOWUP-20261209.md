# 剩余非legacy分支：第二阶段只读审计

后续核查：[A2-01](A2-01-VPP-OUTPUT-REVIEW.md)确认OUT/PSR同址0x1da5，默认全屏无SR写值相同；不能再把这项简单称为误写另一新地址。路径bit5保留旧值仍待A2-02审查，未改行为。

2026-12-09，基于源码提交340787ca22，内核固定50c8e8154c5aba3c7cd8438d04dd5fdd51733e41并顺序应用本项目全部内核补丁（含0067与可选诊断）；外置媒体模块固定60561618f2bf154c1438d3c790b625ff01f215c3。**本轮只有审计/文档，没有追加固件行为修改，没有访问盒子或打断观看。**

这份清单回答“哪些地方还没按模块能力选择legacy”，不是“把所有判断改成GXL”的改动计划。0067实测已经证明：DI数据通路需要legacy，而中断汇总bit31需要独立能力，不能将同目录所有功能当成同一代际。

## 1. 完整枚举已刷新，数量不是缺陷数

重新读取完整内核归档，核验43,830个常规C/头文件Git blob，核验外置媒体203个C/头文件；补丁后3117条关键词命中，其中1011条被文本规则标记为数值排序候选。定义、表项、不可达分支及多行表达式都可能命中；未对3117项逐条完成控制流/硬件证明。

[新完整清单](../evidence/cpu-dispatch-audit-20261209/inventory.json.gz)；[本轮重点源码摘录、文件摘要、补丁摘要和编译DT证据](../evidence/cpu-dispatch-audit-20261209/focused-review.json)。源码行号均指本次有效补丁树，后续提交会移动。现有扫描器不是AST，`meson_di_irq_mode`等新封装的语义仍以0067专项检查为准；不能仅凭命中数减少声明消除风险。

复现全量枚举（仓库根目录）：

```sh
python3 e900-port/scripts/audit-cpu-dispatch.py \
  --kernel-archive ../coreelec-audit/linux-4.9-source.tar.gz \
  --kernel-tree ../coreelec-audit/linux-tree.json \
  --media-root ../media_modules-aml \
  --media-tree ../coreelec-audit/media-tree.json \
  --fixtures ../coreelec-audit \
  --output /tmp/e900-cpu-inventory.json.gz
```

## 2. 优先跟进的剩余分支

| 编号/优先级 | 有效入口与当前行为 | 判断与下一步 |
| --- | --- | --- |
| **VPP-OUT / P1** | `vpp.c:vpp_set_super_scaler_regs`，约2422行：TXLX/TXHD或>=G12A写`VPP_OUT_H_V_SIZE`；GXLX2命中，GXL不命中。约2451行：<=TXHD才设置`VPP_VE_ENABLE_CTRL`路径位，GXLX2跳过而GXL执行。函数明确保留公共VE/输出尺寸写入，即使无SR核也不整体早退 | **本轮新列出的两处活动路径差异**。当前SR能力保护只隔离SR核，不覆盖这两项。需分别对照实际寄存器布局、scaler_path_sel及输出尺寸；不将VPP_OUT和VPP_PSR地址直接互换。不是当前DI缺IRQ根因，也没有实测证据证明这两项错误 |
| **SR-CLOSE / P1** | `video_hw.c:disable_vd1_blend`约3663：只排除TXL/TXLX后直接清`VPP_SRSHARP0_CTRL/1_CTRL`，GXLX2和GXL均执行；同文件`vd1_scaler_setting`约2622在Dolby条件下也有直写 | **不是CPU排序误分支，而是能力保护覆盖缺口候选**。`vpp_set_super_scaler_regs`已有sr_support保护，但上述写者不共享该保护。先审有效关层链→物理核能力→每个访问含义；不能从寄存器名断言会挂或直接批量删写。普通disable入口可达，Dolby项另受开关限制 |
| **BG-COLOR / P2** | `video.c:video_rgb_screen_store`约10132：legacy_vpp下>=TXL执行`eight2ten`再写`VPP_DUMMY_DATA1`，GXLX2执行、GXL跳过。`video_test_screen_store`约10037是另一组精确身份判断，GXLX2走原8bit直写分支 | **本轮新列出的两套同寄存器写者不一致候选**。来自显式sysfs背景色写入，不是每帧/开机自动调用。先确认两个入口输入语义、实际blend位宽和是否被用户工具使用；不得把8→10bit算术直接当硬件格式合同。对照需记录同YUV输入与实际寄存器/像素；目前不改 |
| **PPS-LAST / P2** | `video_hw.c:config_dvel_pps/config_vd_pps`约4025/4742：>=G12B设置`last_line_fix=true`，传到VD1/VD2 scaler设置并写`VPP_PPS_LAST_LINE_FIX` bit24 | **此前已列未决，仍未改**。需要当前尺寸/缩放/隔行输出边界的真实影响，不仅比较CPU数值；当前DI尚无持续有效输出，不在它之前叠加此实验 |
| **FORMATTER / 已有阴性** | `vd1_set_dcu/vd2_set_dcu`约1564/1992：TXLX或>=G12A额外置fmt_ctrl bit29，GXLX2命中。寄存器基址本身已选legacy表 | **仍保留该判断**。旧试验191–194单独去掉仍黑，已找回记录；无新场景证据不重做，不将它写成已经修复或永远正确 |
| **SMC-PROBE / 独立域** | `video_hw.c:vpp_probe_en_set`约6983：>=G12A调用SMC `0x82000080`；本树调用入口为`video.c:probe_en_store`，用户显式写sysfs后触发 | **保留真实身份，不套VPP寄存器legacy函数**。这涉及BL31安全固件ABI；未测固件是否实现该服务。先记录返回值/对应厂商接口，不能贸然删除或拿来开启调试 |
| **DOLBY-OFF / 条件路径** | `disable_vd1_blend`约3657：Dolby enable时>=G12A写`DOLBY_PATH_CTRL`，GXLX2命中。Dolby变量默认static false；CONFIG开启时调用真实实现，不应拿`#ifndef`中的false stub宣称绝对不可达 | **未改，条件性风险**。普通SDR/DI故障不能因此归因Dolby。需要实际模块开关与匹配设备数据/服务前提；未经功能适配不启用Dolby测试 |
| **H264-CANVAS / 独立域P2** | `vmh264.c:config_decode_canvas`（约2054/2072等，原媒体源码行号）：>=G12A额外写`VDEC_ASSIST_CANVAS_BLK32`，解码微码/布局使用媒体侧CPU接口；同文件MMU/HEVC解压复用也按G12边界分发 | **不是可直接统一改legacy的遗漏**。旧版与新版旁路下H264均能出画面，但不证明所有MMU/double-write模式正确。下一只读分普通线性H264与MMU/双写路径，核对实际选用微码、canvas模式、活跃写者，再立能力函数，不能套`meson_vpp_has_g12a_layout` |

P1表示下一小阶段先做白盒与能力出处收敛，不表示应立即加入构建或在盒子上试寄存器。上述条目均未新增行为补丁。

## 3. 已排除“漏切legacy”的几类命中

### 当前legacy DI目录：4个原始控制判断没有造成GXL/GXLX2分歧

去注释后的DI C源码中，未封装的`get_cpu_type/cpu_after_eq`一共5行：1行是启动诊断打印真实身份；另4行均在`di_pps.c`：595/706用>=GXTVBB，1189/1202用!=GXBB。对0x21与0x2a均为true；没有残留原始>=G12A/G12B判断。精确身份判断如is_meson_txlx/g12a/tl1/tm2在两颗CPU上也均false，不能把每个未封装身份函数都改掉。

这只排除了所查谓词的差异，不证明DI所有硬件路径正确。0067的IRQ mode属于已用实测单独建模的例外，不应为了“全legacy”再退回0。

### di_multi：会编译，DT不匹配当前板

顶层Makefile同一CONFIG同时包含deinterlace、di_multi、di_local；所以“没配DI_MULTI就没编译”的旧说法不成立。

本次实际云端DTB（run47465732933）`/deinterlace compatible=amlogic, deinterlace`。legacy驱动的OF表有这个字符串；`di_multi/di_sys.c`的OF表只含`amlogic, dim-*`和`dimv3-*`，通用deinterlace项被注释。由此当前DT节点匹配legacy驱动而不匹配dim驱动；不能把dim目录内大量G12分支算成本板当前运行分支。本结论基于当前板DT及OF匹配，不宣称其它机型/以后DT改动仍一样，也没有本轮远程读driver绑定。

### OSD：设备数据已是GXL

同份编译DTB`/meson-fb compatible=amlogic, meson-gxl`，匹配osd_fb.c的osd_gxl表（cpu_id=GXL、OSD_NORMAL、NO_AFBC）。大量`osd_hw.osd_meson_dev.cpu_id>=...`比较的是这份GXL设备数据，不能把它当实际0x2a。少数直接get_cpu_type与共享电源/注册路径仍需分别审查，未宣称整个OSD目录审完。

### TL1/TM2边界与背景初始化

GXLX2=0x2a，TL1=0x2e；`>=TL1`在GXL/GXLX2均false。不能将所有“较新”比较都视为本板命中。video_hw_init原始dummy分支也不是默认有效写者，GXLX2延迟初始化step4有独立写入；原记录继续有效，不重复修改无效入口。

## 4. 后续顺序与构建影响

1. **先验证已提交0067**：这是单bit硬件阳性指导的具体修复，构建decoder/image；默认DI首IRQ/持续输出/重播和画质验收，不混入本轮新的VPP实验。
2. 同时可以只读继续追VPP-OUT、SR-CLOSE的寄存器和所有写者，准备精确能力定义；有具体源码缺陷或实机必要证据后才改下一批。
3. 背景色按两个显式入口统一解释；SMC、Dolby、解码器各自一条接口合同，保持CPU真实身份。

**本轮新增只有资料和盘点，不需要因为本次整理再重新构建。** 没有将任何候选标记为“已修复”或“黑屏根因”。
