# A8-01 HDR10 / HLG 元数据、转换和 HDMI 信令

2026-12-10，仓库基准 `4653053074`，固定媒体包 `60561618f2bf154c1438d3c790b625ff01f215c3`，有效内核取自 `cpu-followup-20261209/kernel`。本批确认普通 HDR10/HLG 的软件分派和历史证据。

| 交接点 | 2a 的有效路径 |
| --- | --- |
| HEVC → vframe | `vh265.c` 从码流语法取 primaries / transfer / matrix，保存到 picture，输出时带到 `vf->signal_type`；mastering display 和 CLL 是独立 SEI 字段。HDR10+ 与 CUVA 有额外标记，单列审查。 |
| vframe → 格式识别 | `amcsc.c:signal_type_changed` 在 bit29 有效时消费帧信号，缺失时用缺省值，客户元数据覆盖另有开关。legacy `get_hdr_source_type` 将 transfer 16 识别为 PQ HDR10（CUVA 位另分），BT.2020 + transfer 14/18 识别为 HLG（CUVA 位另分）。 |
| Sink 能力 → legacy 转换 | `vpp_matrix_update` 用 `hdr_support_process` 设定每层模式，再走 `video_process`。实际默认 `hdr_mode=0`，SDR sink 上 HDR10 和 HLG 都是 bypass。mode 1 强制匹配，两者转 SDR。mode 2 按 EDID 选，SDR sink 两者转 SDR，双支持 sink 两者透传。只有 PQ 支持且没有 `force_pure_hlg` 的 sink，mode 0/2 下 HLG 走 HLG→PQ。 |
| 转换 → 寄存器族 | `hdr_process`、`hlg_process`、`hlg_hdr_process` 均在 2a 走 legacy。`set_hdr2_v0.c:hdr_func` 另有精确 2a 入口保护。`fresh_tx_hdr_pkt` 从 legacy `hdr_tx_pkt_cb` 到 HDMI TX DRM InfoFrame 回调，记录的是信令，转换效果仍需对照像素和接收端。 |

实读归档的 293L HDR10/HLG 在 SDR sink 的两组首播中，VD1 信号分别是 `0x35091009` / `0x35091209`，`cur_hdr_support=0`，`hdr_mode=0` 且两种 process mode 均为 0。用户看到偏灰，符合当时指定的 bypass 路径，无法用于判断 tone mapping 是否正确。293L 单独的 HLG mode 2 黑屏记录出现 G12 helper。293H 的另一 boot 在 mode 2 中读到 `5,0` / `5,0`，HLG 有画面但偏灰，日志前缀溢出，观察到 legacy 写入的范围仅限该前缀。293H 的 HDR10、当前源码镜像颜色、HDR sink 透传和停播恢复仍待验。[293L 格式与原始记录](../HDR-FORMAT-VALIDATION-20261128.md) [293H 分支与采集限制](https://github.com/QingLeiLi/CoreELEC/blob/712f491d4ae5989260ba9b40b751713fc93a9002/e900-port/boards/BUILD293H-HDR-HELPER-TRIAL-20261128.md)

主机提取实际 `hdr_support_process`，使用 2a HDMI 条件编译并核对 96 组 `mode × EDID × force_pure_hlg × VD path`。已有检查验证 49 处 legacy 分派、14 个 HDR2 入口加 histogram init 的副作用前 guard，以及 55 个整合前后谓词在 CPU ID 0–255 的等价性。有效源码 SHA-256 记录如下。

| 文件 | SHA-256 |
| --- | --- |
| amcsc.c | `3a5da90f1337948caf70043d0f54871e40c422e0f091bee7e6d887ce4c677f51` |
| set_hdr2_v0.c | `0b8c9d2534646893f8ab90e2b120a4529a18511c7ca9a6b460ec01ffb198b424` |
| vh265.c | `a09d5afc989ebaf73ed8f1760659049cfa13490127eb3131c122bce9f6a230a4` |

本批保留现有策略。后续 HDR 实机验收以确认 EDID 的同一 SDR sink、同一片源和模式 0/2 为对照，分别记录软件 CSC 选路、矩阵/LUT 提交、HDMI EOTF 信令及画面，比较首播和重播。HDR sink 透传另组验证。下一小批 A8-02 核 Dolby/DVLL 的静态匹配、运行时入口和可选控制，0067 单独验收。
