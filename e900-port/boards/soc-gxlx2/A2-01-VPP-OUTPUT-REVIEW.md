# A2-01：VPP 公共尺寸与路径分支白盒

日期：2026-12-09。基线：10521116cc；有效源码行为到340787ca22/0067。**无设备操作、无行为补丁，不需要为本批重新构建。** A1/0067完整播放验收仍未完成。

## 范围及原始材料

本批只审 `vpp_set_super_scaler_regs` 的公共尺寸/路径尾部，以及调用参数来源和紧随显示处理的尺寸写者。SR核开关/关层详审属于A3，色彩处理属于A4，不借本批扩改。

- [源码摘要、调用参数摘录与已编译DT](../evidence/a2-01-vpp-output-20261209/source-evidence.json)
- [内核media目录命名/字面引用清单](../evidence/a2-01-vpp-output-20261209/named-and-literal-references.json)：60个引用，含定义、读取和写入，不是60个写者；动态regmap、宏间接别名仍须单独追查。
- [真实函数尾部原文](../evidence/a2-01-vpp-output-20261209/actual-output-block.c)、[真实blend尺寸原文](../evidence/a2-01-vpp-output-20261209/actual-blend-size-block.c)。仅摘录，完整函数源文件摘要随证据保留。
- [704组主机分支运行结果](../evidence/a2-01-vpp-output-20261209/matrix.json.gz)、[8组scaler→blend写序结果](../evidence/a2-01-vpp-output-20261209/writer-order.json)。运行实际源码块，MMIO为主机模型，**不是设备像素/实际RDMA提交结果**。

## 一、寄存器名不同，地址相同

有效 `vpp_regs.h` 定义：

| 名称 | VCBUS索引 | 用途/边界 |
| --- | --- | --- |
| VPP_VE_H_V_SIZE | 0x1da4 | VE尺寸；本块由SR路径及输入尺寸计算 |
| VPP_PSR_H_V_SIZE | 0x1da5 | 老名字 |
| VPP_OUT_H_V_SIZE | **0x1da5** | 与PSR完全同址，不是另一组新地址 |
| VPP_VE_ENABLE_CTRL | 0x1da1 | 多个PQ/路径位共享，不能整寄存器覆盖恢复 |

两套amvecm/vpp头和OSD头的相关索引一致。由此纠正前一轮容易引起误解的表述：这里的G12分支差异是**尺寸来源、写入时机及是否跳过路径更新**，不能称为误写了G12独有的另一寄存器。

## 二、默认能力与参数来源

run47465732933的实际编译DT `/meson-amvideom` 为 `amlogic, amvideom`，匹配默认amvideo数据：SR0/1标记0xff，路径标记0xff，走旧身份识别。GXLX2没有命中G12A/B等精确身份，`vpp_sr_init`把SR能力掩码置0；`get_sr_core_support`返回初始值0。

这里另有一个命名陷阱：`core_support` 的枚举0同时叫 `ONLY_CORE0`，而 `sr_support=0` 才代表无物理SR能力。不能由前者枚举名反推出本板SR0存在。`VPP_VE_H_V_SIZE`计算仍可能进入枚举ONLY_CORE0对应的输入尺寸分支，这与真正访问SR核是两回事；GXL无SR参考也有该枚举结果。

`vpp_set_super_scaler`用sr_support分别清空两核enable/倍率；自动路径在本板精确身份都不命中时选`CORE0_PPS_CORE1=0`。在这一路径、两倍率为0的普通场景中，core1尺寸由视频显示窗口的width_out/height_out给出；并不保证等于整个屏幕尺寸（非全屏、宽高比留边、裁剪等需区分）。

调用链：帧参数计算 → `config_vd_pps`保存 `info->width/info->height` → `vd_scaler_setting(0)` → `vd1_scaler_setting` → `vpp_set_super_scaler_regs`。后者的 `scaler_path_sel` 是传入的frame_par路径，和上游全局同名模块参数不同，不能把全局默认SCALER_PATH_MAX直接当最终写者参数。

## 三、尺寸分支与后续写者的实际结果

GXLX2满足>=G12A，在本函数用全屏参数写0x1da5；GXL走旧路径，path0时用core1尺寸与倍率计算后写同址。

后续 `vpp_blend_update(vinfo)`无论legacy与否，都还会向 `VPP_OUT_H_V_SIZE + vpp_off` 写 `width<<16 | field_height`。legacy分支的 `VPP_POSTBLEND_H_SIZE` 只写width，新分支写复合尺寸，这一区别已有legacy策略，未在本批改动。仅观察一次0x1da5最终值不能判定前一写者是否执行。

| 主机例子 | GXL scaler之后 | GXLX2 scaler之后 | 两者blend尺寸块之后 |
| --- | --- | --- | --- |
| 全屏1920×1080、逐行输出 | 1920×1080 | 1920×1080 | 都为1920×1080 |
| 1280×720视频窗口、1920×1080逐行输出 | 1280×720 | 1920×1080 | 都为1920×1080 |
| 全屏1920×1080、field_height=540 | 1920×1080 | 1920×1080 | 都为1920×540 |

上表是实际源码块顺序执行的结果，不是当前盒子的观测。**输入视频隔行不等于输出模式隔行**，field_height例子只用于揭示两种尺寸来源，不可直接解释IPTV 1080i输入黑屏。

704组模型覆盖两个CPU、4种core枚举、11种路径、4种倍率和两种bit5初值，其中包含本机无SR时不可达的合成组合。它用来界定函数行为，不能称为704种硬件模式验收。352对输入中VE尺寸相同，296对0x1da5中间结果不同；这些差异不是296个缺陷。

**分类：保留当前写法，缺陷证据不足。** 默认全屏无SR逐行场景没有因这处分支生成不同尺寸，不能为了统一legacy就改它。窗口模式的中间差异、RDMA真实提交顺序/覆盖是否可见仍未验证；主机同步模型不证明没有瞬时影响。

## 四、bit5 是独立的状态保持差异

同函数对 `VPP_VE_ENABLE_CTRL` 路径位的规则：TXHD选bit6，其余选bit5；只有CPU<=TXHD执行。GXL对path0清bit5，GXLX2跳过，保留原值。

- 初值bit5=0时，默认path0两者最后都为0。
- 初值bit5=1时，GXL清0，GXLX2仍1。该区别不依赖错误的新寄存器地址，而是**旧状态是否被恢复**。
- `bitdepth.c`的路径配置有明确清bit5写者，代码注释将其描述为SR位置控制；这只是源码说明，仍需核对本板真实位义和调用前提。
- 其它已列写者包括Dolby整寄存器备份/屏蔽/恢复、显式直方图测试整寄存器清零，PQ逻辑对其它字段的RMW；还存在动态寄存器表入口。不能简单把当前值永远视为上电默认0，也不能说是上述某个写者把它写错。

**分类：候选待验证，进入A2-02。** 尚无当前故障场景的bit5异常证据；DI完成IRQ已有独立阳性，不把bit5抢作其根因。下一先完成bit5置位/清位/整字恢复的有效调用条件和全部写者表，查定义/厂商合同，再决定是否需要设备对照。

## 五、批次结论和下一步

| 项目 | 状态 |
| --- | --- |
| 别名地址、默认DT/能力、参数来源 | 已白盒核实 |
| 默认全屏无SR的尺寸差异 | 未发现两CPU写值差异；不改行为 |
| 非全屏/不同输出场高的中间写入差异 | 模型已展示，RDMA/像素影响未知 |
| bit5初始化与所有有效写者 | 部分枚举，**未收口** |
| 实际构建、部署、设备观察 | 本批均未做，不需要用户操作 |

**A2-01本小批白盒已完成，A2阶段尚未完成。** 下一为A2-02的bit5写者/生命周期；A1/0067仍优先做硬件验收。本批不增加新构建需求。

复查已保存的主机模型（仓库根目录，生成可执行文件仅在/tmp）：

```sh
clang -std=gnu99 -Wall -Wextra -Werror \
  e900-port/boards/evidence/a2-01-vpp-output-20261209/host-matrix.c \
  -o /tmp/e900-a2-matrix
/tmp/e900-a2-matrix
clang -std=gnu99 -Wall -Wextra -Werror \
  e900-port/boards/evidence/a2-01-vpp-output-20261209/host-writer-order.c \
  -o /tmp/e900-a2-order
/tmp/e900-a2-order
```

这是固定源码摘录模型，不是新增运行时探针；升级内核/补丁后须重新提取核对，不应把它作为持续追随最新源码的CI测试。
