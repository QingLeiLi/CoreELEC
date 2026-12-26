# A7-01 原生 HEVC 输入与 DMC 写者

外置媒体固定 revision `60561618f2bf154c1438d3c790b625ff01f215c3`，现行补丁至 media/0004。归档 build294 一次 720p Main10 播放走 `ammvdec_h265` / `VDEC_TYPE_FRAME_BLOCK`，微码为本地 `g12a_hevc_mmu.bin`，VFM 提供者为 `vdec.h265.00`，随后有首帧输出日志。日志中的 `double_write_mode=8192` 是原生 HEVC 的参数值，不套 H.264 的位定义。同一时段 HEVC front 时钟 498→664 MHz，back mux 报 0 Hz。这是一次采样，不能从 CPU 数值或 back mux 日志推断本板具备 HEVCB。[归档日志与源码指纹](../evidence/a7-01-hevc-dmc-20261210/source-and-runtime.json)

## 四个 HEVC DMC 入口

| 入口 | 调用条件及顺序 | 当前 GXLX2 行为 |
| --- | --- | --- |
| `vdec_enable_DMC` | `vdec_init` 为 HEVC、VP9、AVS2、AV1 指定 HEVC input target。该 enable 由 single 路线或 debug bit1 调用。 | media/0004 已限定 OR bit4。 |
| `hevc_reset_core` | `ammvdec_h265_probe` 把 `run` 注册到调度器；每次 run 先 reset，再 `vdec_prepare_input`，包括输入不足提前退出的轮次。H.264 MMU 和条件电源管理路径也会调用。 | 仍清 bit4/8，轮询 DMC idle，执行 DOS reset 和 LMEM 等待，再 OR 两位。帧输入也能走它。 |
| `hevc_wait_ddr` | `vdec_save_input_context` 仅在流式输入且 `swap_needed` 时走 swap，HEVC 分支保存读指针和计数后调用 drain。清理输入和调度轮转都有上下文保存入口。 | 仍清 bit4/8，只做状态等待。归档的 frame-block 样本排除这个入口，但不能排除旧故障发生于其它输入模式。 |
| `vdec_disable_DMC` | `vdec_release` 等待 IRQ 线程后，仅在最后一实例调用，然后注销 platform device。解码器里的 `amhevc_stop` 停止核和等待指令/本地 DMA，未走这里的准入写入。 | media/0004 已限定清 bit4。历史 EOF 丢位瞬间没有写者追踪。 |

对照了 `vdec.c` 的全部七处 `DMC_REQ_CTRL` 写入。上述四个 HEVC 入口包含五次写入，剩余两次在 VLD 的 `vdec_reset_core`，已有 media/0003 的独立 bit13 选择。读过 `vh265`、`vmh264`、`amhevc_stop` 和 legacy power 调用链。本轮覆盖固定源码中的具名入口与上述调用路径，未遍历每个外置 codec 或平台变体的所有 DMC 写者。

旧电视整屏黑时 bit8 关闭，历史单独恢复该位后 RDMA 和菜单恢复。本轮确认 frame-block 原生 HEVC 的 reset 仍会临时清该位，但没有同次 reset、EOF 与画面对照，不能把历史 EOF 直接归给 reset。[历史对照](../HEVC-DMC-BIT8-20261128.md)

## 待选入构建的候选

在有效媒体源码基础上集中四处 mask，GXLX2 统一只取 bit4，其余 CPU 的选择和 DOS/reset-register 写序列保持原样。候选仅归档，未加入构建。实际函数对 49,152 组模拟输入通过，其中 192 组 2a reset/drain 对比验证 bit8 保持初值，包括原本为 0。模拟状态固定为 idle，未覆盖真实 poll 延迟、DMA 和同时写者。候选也未改变现有等待及复位策略。[候选差异及可复跑脚本](../evidence/a7-01-hevc-dmc-20261210/)

实机验收需区分持续播放、自然 EOF、活跃 Stop/replay，帧输入与流式输入分开取证。先在同 boot 建立正常菜单与 RDMA 参考，再关联实际函数、mask、DMC 位读回、RDMA 计数及用户画面。只观察复位后的 DMC 值会漏掉中间清位，或把本来关闭的位被置回误写成成功。

下一 A7-02 审原生 HEVC 的 G12 能力入口，包括 clock-back、MMU 页表、SAO 与双写，再决定候选构建批次。0067 实机验收仍独立。

## 2026-12-27 当前补丁链复核

以固定外置模块源码和当前 media 0001–0009 重跑原函数对照，49,152 组通过，含 192 组 GXLX2 reset/drain 保持 bit8 的比较。补充了顺序读值对照。首个 `DMC_CHAN_STS` 样本仅 bit8 为 1，下一样本补 bit4，旧 reset/drain 在第一读即退出，候选在第二读退出。该差异来自同一 mask 同时用于写请求准入和等 idle，原测试用全 1 状态掩盖了差异。非 GXLX2 的寄存器轨迹仍与基准相同。 [原函数测试](../evidence/a7-01-hevc-dmc-20261210/check-candidate.py)

候选继续留在归档。旧 293H 故障态及 build296 黑屏快照中的 `CHAN_STS=0xfffff` 只说明当时 bit4 为 1，缺少有效 HEVC reset/drain 同一轮从忙到 idle 的状态。现有等待无本地超时，不能用快照证明把 poll 条件收紧到 bit4 会正常返回。后续先在已知正常会话用受限观测记录本来发生的 reset/drain，标出首次通过时的状态和所用寄存器。取得原 mask 退出时 bit4 已置位，或后续有效样本证明 bit4 可达，才安排候选实机对照。若只看到 bit8 或记录失效，停止该轮并保留现有行为。该门槛不影响现有 0004 及其它 USB 验收项。 [旧 293H 读回](../HEVC-DMC-BIT8-20261128.md) · [build296 读回](../evidence/build296/extended-regression/coldblacka24076f3/dmc-readonly.json)
