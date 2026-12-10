# A7-05 其余解码模块的适用范围

核对固定媒体 revision `60561618f2bf154c1438d3c790b625ff01f215c3` 下十二个 Git blob，逐个解析相关微码条目、校验实体 CRC，并按固件驱动的格式和 CPU 标签优先级排序。下表的微码是固定包在 2a 的预期本地选择。build296 有八个模块的加载记录，归档未检出这些格式的实际解码实例、微码选择日志或画面。[构建来源、固件包与模块证据](../evidence/a7-05-remaining-codecs-20261210/inventory.json)

| 格式 | 微码、输入核与输出 |
| --- | --- |
| MJPEG | 单实例 `mjpeg`、多实例 `mjpeg_multi`，各选择 G12B 标签微码。VLD 输入，单实例使用 packed Canvas，多实例传 plane 描述，留待一组实际图片序列确认。 |
| VC-1 / WMV3 | `vvc1_init` 请求通用 `vc1`，G12A 微码登记在该格式，包内无独立 `vc1_g12a` 条目。WMV3 与 WVC1 使用不同 scratch 参数，VLD / packed Canvas。需分别验证输入子格式及场输出。 |
| AVS / AVS+ | 2a 命中 `>=GXM` 的 `avs` 和 `avs_multi` 正常固件入口，均选择 GXM 标签微码。旧 CPU 的 `avs_no_cabac` 分支及其微码不会由这条 2a 路径选中。VLD；单实例 packed Canvas，多实例视输出配置交 Canvas 索引或描述。 |
| AVS2 | `vavs2.c` 在 2a 发布 G12A 至 SM1 之间的能力级，`avs2_mmu` 实际有专用的 `gxlx2_avs2_mmu.bin`。HEVC input target，多实例运行调用 `hevc_reset_core()`，共享 A7-01 的 DMC bit8 缺口。压缩输出可带 scatter，双写另有 Canvas 交付。模型未替代 AVS2 的首帧、连续输出和退出验证。 |
| RealVideo | 按 RV8 / RV9 分别请求 `real_v8` / `real_v9`，固定包的预期条目均是 TXLX 标签。VLD，packed Canvas。两个子格式分开看待。 |
| H.264 MVC | 局部固件路径请求 `h264_mvc`，预期为 GXM 标签微码；TEE 走另一路。按 MVC 输出写基础视图/附加视图 Canvas，普通 H.264 的播放证据不能推广到 MVC。 |

A6/A7 已覆盖 Amlogic-ng 媒体配方中 17 个解码器构建开关。当前证据可用于确认构建、驱动选择与固件合同，只有已取过样的普通 H.264、HEVC 有本机画面记录。未测试格式按项目采用的路径保留实机待办，AV1 标明当前硬解入口拒绝本板。0067 独立验收不变。[AV1 与 MPEG 审查](A7-04-MPEG-AV1.md)

下一 A8-01 核对 HDR10/HLG 元数据来源、2a 现行格式分派及进入 HDR2 的边界，再对照已归档的画面和状态。保留 A7-01 DMC 与 A7-02 后端时钟各自的修复及实机验收。
