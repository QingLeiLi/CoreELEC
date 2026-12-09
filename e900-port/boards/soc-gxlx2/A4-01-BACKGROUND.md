# A4-01：背景色接口、位宽打包与后写者

2026-12-09；基准 `739d00a757`，有效内核补丁至0067。只读白盒及主机模型；没有修改设备、寄存器、默认策略或触发构建。

## 相同颜色意图的写值确实不一致

`test_screen` 接受低24位Y/Cb/Cr，`rgb_screen` 接受低24位R/G/B，再经实际 `rgb2yuv` 整数矩阵得到YUV。不能拿两个接口相同的输入hex比较颜色；本批先用RGB产生YUV，再分别传入，保持同一颜色意图。

GXLX2当前legacy下：

| 入口 | 条件与写值 |
| --- | --- |
| `video_test_screen_store` | 不命中GXM/TXLX等精确特例，直接把24位YUV写 `VPP_DUMMY_DATA1` |
| `video_rgb_screen_store` | raw2a>=TXL，调用eight2ten后写同一寄存器 |
| `post_blend_dummy_data_update` | 自动背景标志开启时，按video enabled选择背景字段，低24位YUV直接写同一寄存器；没有调用eight2ten |

**`eight2ten` 的普通分支不是分量乘4**，只是 `(Y<<20)|(Cb<<10)|Cr`，把原8位数值装到10位宽槽。只有精确TXLX且读取索引0x1d94低16位为0x2000或0x800时，才额外把分量左移2。不能按函数名宣称已经完成10位幅值标定，也不能据此判定GXLX2应该乘4。

RGB黑 `0x000000` 经矩阵得到YUV `0x108080`：GXLX2 test/auto写 `0x00108080`，RGB接口写 `0x01020080`。两种字布局不同已经由源码/模型证实；**哪种布局适配当前混合数据通路，还需要有效位宽/转换模式与像素证据**，尚不能认定某一个必须修改。

不能简单照GXL修：GXL legacy的RGB接口根本不命中任何写入分支，返回成功但不写背景寄存器；其test接口才直接写YUV。这个接口覆盖不完整也存在于其它型号，说明不能把GXL实现直接当作RGB接口的硬件正确参考。

## 默认状态与后续覆盖

自动背景字段来自 `vd_layer`，早期初始化memset为0；本树具名赋值入口为 `video_background_store`，接收开层/关层两个颜色。bit24是自动标志，低24位是颜色；只有选中的字段带标志才写硬件。未开启时每轮调用立即返回，不能把“blend调用了update”写成“每帧覆盖背景”。今天设备上的实际字段未重新读取，默认合同不代表当前运行态。

`test_screen`/`rgb_screen` 的历史高位控制代码被 `#if 0` 或当前 `DEBUG_TMP=0` 排除；给这些接口传bit24不会因此启用自动背景或改blend使能。自动标志属于另一个 `video_background` 接口。

开启自动背景后，RGB接口的直接写值可能在下一轮blend被原始24位YUV覆盖；这是调用顺序可证明的写者竞争，不等于当前用户态真的启用了它。现有 `e900_stage_output` / pixel hook位于这次自动背景更新**之前**，不能把该钩子的状态当成本轮背景写入后的完整状态；若未来用自动背景做对照，需关联后续提交/落地，不能用前置快照排除覆盖。

## 寄存器与其它写者

- `VPP_DUMMY_DATA1` 是VCBUS索引 `0x1d69`，新混合器的 `VPP_POST_BLEND_BLEND_DUMMY_DATA` 是 `0x3968`。两个地址不能仅按都叫dummy互换；GXLX2当前legacy选前者。
- `VPP_DUMMY_DATA`（不带1）是另一寄存器；当前GXLX2延迟初始化对它写0x4080200，不能拿来证明DATA1的有效字段宽度。
- GXM旧初始化另写DATA1=0x1020080及相关模式；该分支并非本板默认初始化。Dolby有多处模式相关DATA1写入，不能把A2-03对VE整字TXLX恢复的结论一并推广成所有Dolby函数绝不可达；各调用条件仍需按A8单列。
- OSD显式debug auto test会保存DATA1，依次写0xff/0/0xff00，最后恢复；它还会改变OSD状态，**不适合当无扰动像素探针**，本批未执行。
- 动态PQ表和任意外部写接口不被具名引用枚举穷尽；不能宣称已抓到全系统全部运行时写入。

## 模型与分类

实际编译RGB/YUV转换、两个store函数及auto更新函数；七种CPU ID、legacy/非legacy、八种颜色、三种TXLX转换寄存器读值、五阶段，共1680条软件记录。检查GXLX2同颜色test/RGB/auto写值、auto flag关闭不写、开启后按状态选色，以及GXL RGB不写。整数解析仅模拟本批正数输入，Dolby关闭；其它型号的legacy组合包含反事实配置，未验证其真实默认值。

证据：[源码/写者引用](../evidence/a4-01-background-20261209/source-evidence.json)、[模型及颜色实例](../evidence/a4-01-background-20261209/model.json)、[原始记录](../evidence/a4-01-background-20261209/trace.txt.gz)。复现：`audit-background.py /path/to/effective-kernel /tmp/e900-background-audit`。MMIO和VSYNC均为替身，结果不是硬件颜色或活动视频像素验证。

分类：**显式接口的打包不一致已证实；硬件合同和故障关联未证**。不改八转十函数、不自动换背景值、不重新跑旧黑屏试验。下一A4-02追DATA1所在混合路径的转换模式与初始化/后写者，区分布局、有效位宽和幅值，不能只比较常量大小。0067新构建独立验收优先级不变。
