# A7-04 MPEG-2、MPEG-4 与 AV1 分派

按媒体固定 revision `60561618f2bf154c1438d3c790b625ff01f215c3` 核对九个 Git blob，并从同一固件包读取条目，校验相关实际数据 CRC。build296 归档有五个对应模块加载记录，未检出本机这三类流的解码实例、微码选择日志或画面。[源码、固件条目与模块日志](../evidence/a7-04-legacy-av1-20261210/dispatch-and-package.json)

| 格式 | 已核对的构建和驱动行为 | E900 证据边界 |
| --- | --- | --- |
| MPEG-1/2 | `VFORMAT_MPEG12` 走 VLD，映射 `amvdec_mpeg12` / `ammvdec_mpeg12`。单实例请求 `mpeg12`，多实例请求 `mpeg12_multi`。固定包预期分别选 `gxl_mpeg12.bin` / `gxl_mpeg12_multi.bin`。单实例给出 packed Canvas。多实例给出两平面 NV21 配置，`canvas0Addr=-1` 表示下游需按描述设置 Canvas。场序、重复场和 DI 是独立验证点。 | 驱动入口和微码齐备。待同一 boot 各取逐行和隔行样本，核对实际模式、首帧、场序、DI 以及 EOF 后菜单。 |
| MPEG-4 Part 2 / H.263 | `VFORMAT_MPEG4` 走 VLD。两个初始化分别请求 `xvid` / `xvid_multi`，包内对应 GXL 微码。H.263 单实例请求 `h263`，包内有 `gxl_h263.bin`。源码虽有多实例 H.263 分支，固定包缺 `h263_multi` 条目；`vdec_set_decinfo` 对 H.263 跳过从 single 自动提升到 multi 的分支。多实例的 MPEG-4 输出同样交两平面 NV21 描述。 | 使用实际 Xvid 和 H.263 样本分别验收。现有代码只在这两个子格式分支获取微码，不能据此给其它 MPEG-4 子格式标支持。 |
| AV1 | single 与 multi probe 均要求 TM2 rev B 或 CPU ID 严格大于 TM2。GXLX2 为 `0x2a`，在分配/固件查询之前返回 `-EFAULT`，模块初始化仍可完成并注册 `av1_unsupport` profile。 | **当前内核分派不提供 AV1 硬解。** 模块加载及包内其它平台微码均不能改变 probe 结果。软件解码是否可用及性能另行验证。 |

共同的 VLD 启停和 reset 继续用 media/0003 的 GXLX2 bit13。MPEG 的 vframe 格式和 DI 时序不同于 A6-01 的 H.264 样本，后续不沿用 H.264 旁路结论来判定 MPEG-2 隔行。此次记录三组入口及证据边界，没有启用新能力。0067 实机验收继续独立。

下一批盘点包中其余解码器及同名 profile，先确认哪些在当前设备构建和使用范围内，再进入 A8。
