# A8-03 HDR10+ 与 CUVA 动态元数据

2026-12-10，仓库基准 `10c61593d9`，有效内核取自 `cpu-followup-20261209/kernel`，媒体包固定 revision `60561618f2bf154c1438d3c790b625ff01f215c3`。

| 交接点 | HDR10+ | CUVA |
| --- | --- | --- |
| HEVC → vframe | T.35 SEI 置格式标志，有效帧信号的 transfer 写入内部标识 `0x30`，payload 有单独缓冲。 | T.35 SEI 置格式标志，有效帧信号设 bit31；动态负载依赖 frame/provider aux 通道。 |
| 格式 → 元数据 | `get_csc_type` 用 BT.2020 + `0x30` 选 DYNAMIC；toggle 或强制信号才解析，HDR10+ packet 参数填充另查 sink 支持。 | PQ/HLG + bit31 选 CUVA；从动态解析结果构造 VSIF 和 EMDS 候选参数。格式标志和解析入口均不能证明收到有效的本帧负载。 |
| 色彩转换 | 默认模式 0 选 bypass。模式 1 及模式 2 无 HDR10+ 能力时选 MATCH，2a 的 `hdr10p_process` 调普通 legacy `hdr_process`；逐帧动态 OOTF 曲线更新跳过。 | `video_process` 没有独立 CUVA 转换，走通用 bypass。CUVA policy/转换和曲线更新属于 2a 已跳过的 G12 路径。 |
| HDMI 信令 | legacy bypass 分支排队静态 PQ DRM + HDR10+ VSIF。外层可被普通 PQ/HLG 能力放行，内层只查模式和 CSC，模式 0 因而可在仅支持 PQ 的 sink 上排队 VSIF，虽然本帧参数未按 HDR10+ sink 条件填充。 | legacy 依据 HDR/HLG 等的外层条件进入，并以 `cuva_hdr_process_mode==0` 排队；外层缺单独 CUVA 能力，内层也无 CUVA sink 校验。启动初值是 0，legacy 处理尾部会把它同步为缓存初始的 PROC_OFF。这个窗口取决于此前是否已调用过 `video_process`。 |

默认延迟为 1。两种排队都从 `amvecm_video_process` 的 VD1 非 `CHECK_OUTPUT` 入口消费；先尝试发送排队项，再处理当前帧。HDMI TX 的 HDR10+ 路径写 VSIF，CUVA 按 monitor mode 走 VSIF 或 EMP/EMDS。EMP consumer 有独立的 TOP 控制和 DMA 地址写入，本机能力仍待证。

**确认的源码缺陷。** `hdr_tx_pkt_cb` 的 CUVA 延迟分支传入尚未赋值的栈上 `send_info`，`update_cuva_pkt` 整体复制，`send_cuva_pkt` 随后把它作为 DRM 信息交给 HDMI TX。用实际 `hdr_tx_pkt_cb` 和模拟回调编译 7 组分派，编译器填充的模式值原样进入模拟队列，证明该分支未给 `features` 赋值。其它用例确认无能力的外层门控、PQ-only sink 的 HDR10+ 排队、MATCH 清 VSIF、转静态 PQ 分支未主动清 VSIF、CUVA mode OFF 进入清理。回调模型验证软件调用，不证明实际 HDMI 发包或接收端状态。

**恢复待证。** 从动态 HDR 转到 SDR 的 legacy 常规尾部有 VSIF/EMDS 清理，HDR10+ 转静态 PQ 的分支只调静态 DRM。显式将软件 pending 置 IDLE 的 `update_*_pkt(false)` 位于 G12 packet policy 调用链。因而不能仅用发送日志或单帧判断 legacy 队列和线上 vendor/EMP 状态已清。现有 HDR10/HLG 彩条不含这两种动态元数据；归档出现的 `null vsif` 是清除日志。没有检到本机 HDR10+/CUVA 发包或画面验收记录。[测试片归档](../evidence/build293/hdr-formats/samples.json) [清除日志](../evidence/build297/bt-off-resume/netconsole-after-ir.log)

本批记录独立缺陷，保留默认策略。后续应先定义 legacy 动态格式回退与信令的合同，再处理 CUVA DRM 初始化和模式转换清理，测试需具名片源及可确认能力的接收端，核对排队、硬件提交与线上包三者。0067 独立验收。下一 A9-01 从媒体时钟的生产者、消费者和错误返回开始，承接 A7-02 的 HEVC 时钟记录。

| 有效源码 | SHA-256 |
| --- | --- |
| amcsc.c | `3a5da90f1337948caf70043d0f54871e40c422e0f091bee7e6d887ce4c677f51` |
| amcsc_pip.c | `1660387838be98caccf2f3be74486ad6f2a912674a12a89b6a1a3b37525d5315` |
| amvecm.c | `2b256d704a1435f138878d2348957bb11928f8a3ddcce6bb53ca8e66a2147691` |
| am_hdr10_plus.c | `8a40fff236647637dcc66140e5409b20ec82fef35e66b827c3090c9a13787456` |
| hdmi_tx_main.c | `6f86516dfbffff1ccf4c8bb22caea861a5c5329a2170cdce773a4848827ae132` |
| vh265.c | `a09d5afc989ebaf73ed8f1760659049cfa13490127eb3131c122bce9f6a230a4` |
