# A9-02 媒体复位、隔离与内存供电

2026-12-10，仓库基准 `778cd64997`，固定 Linux `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41` 与媒体 `60561618f2bf154c1438d3c790b625ff01f215c3`。核对 run47465732933 的 USB DTB、预备内部 DTB 与部署启动日志。

| 域 | GXLX2 的实际匹配及源码动作 |
| --- | --- |
| 解码器整核 | 两份 DTB 的 `/vdec` 都是 `amlogic, vdec`，无 SM1 powerctrl 匹配，部署日志有 `PM: legacy`。软件选 DOS/AO/HIU 路线，不走可选 power-domain/secure PM dispatch。 |
| 解码器上电 | 2a 选旧 AO mask，VDEC1 sleep/iso 为 `0x0c/0xc0`，HEVC 为 `0xc0/0xc00`。先清 sleep、延时、脉冲 DOS_SW_RESET0/3，再打开时钟、清 DOS_MEM_PD、撤 isolation。关电反向处理隔离、SRAM、时钟、sleep。HCODEC 的旧 mask 为 `0x03/0x30`，独立的 DOS reset/memory。 |
| 解码器运行复位 | `hevc_reset_core` 仍以 bit4/bit8 冻结 DMC，随后执行 SAO/MMU 与 DOS_SW_RESET3，再等 LMEM 完成。DMC idle 与 LMEM loop 无本地超时，主机对照不能证明硬件一定推进。已归档的 bit8 修复候选与本批公开的电源引用计数缺陷分别验收。amstream 的开机强制 `vdec_power_reset` 仅选精确 G12A，2a 沿用启动上下文。[DMC 证据](A7-01-HEVC-DMC.md) |
| VPU 整域 | `/vpu` 匹配 `amlogic, vpu-gxl`，选择 `vpu_power_gxb/vpu_iso_gxb/vpu_reset_gx`。GXL 表用 AO_SLEEP0 bit8/9 控域和隔离。上电顺序为开域、SRAM、脉冲 RESET0/1/2/4/7、撤隔离；probe 依据 VPU CLK gate 初态决定是否执行完整上电。域复位及共用 SRAM 写入与解码器 DOS reset 是两条调用链。 |
| VPU 局部 SRAM | GXL 表的 HIU 索引 0x41 中 OSD1/2 为 bits1:0/3:2，VD1/2 为 bits5:4/7:6，DI PRE/POST 为 bits27:26/29:28；0x42 中 AFBC0 为 bits17:16，VPU ARB 为 bits15:14。写 0 开，字段全 1 关。源代码的 `memory_result` 记录表操作结果，可以和独立读回对照。 |

实际启动日志的模块 57、63、12 分别对应 `VPU_RDMA`、`VPU_HDMI`、`VPU_AFBC_DEC1`。调用来自 RDMA probe、HDMI 硬件初始化、视频层第二路 AFBC 内存管理。三个 ID 均不在 GXL 表，用实际枚举、表和切换函数重放得到 -1、零寄存器写入。公共 switch 返回 void。归档中 RDMA 在同一条警告后已注册，也有 HDMI 输出和播放记录，因此只能确认这些单独的 SRAM 请求不适用于当前表。不能以警告推定整个 RDMA、HDMI 或解码器掉电。[部署日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz)

## 生命周期缺陷与边界

- **VDEC 供电引用**。公共 `vdec_poweron` 先加引用再调用 void PM callback，失败或部分完成不回滚，后续引用大于 1 会跳过重试；`vdec_poweroff` 从零继续减且再次执行关电。对实际封装用模拟 callback 复现了失败抑制重试及下溢。E900 的直接寄存器路径缺少完成结果能回传的接口，当前未有现场引用下溢证据。该计数与 A9-01 的 gate 引用独立。
- **VD 延迟关电**。开启 VD 先撤该层 pending，再给 SRAM 上电。关闭后 shared counter 从 100 个 worker 执行次数倒数，只有归零那轮且相应 PREBLEND 已清才关 SRAM。用实际 worker 的 VD 部分证明，若归零时 PREBLEND 仍为 1，随后它清零时 pending 仍在，但计数不再推进，除非另一关层请求重新设计数。此状态表示关电未完成，不说明 SRAM 掉电致黑屏。关电与重播核对需要同一次的 pending、计数、PREBLEND、SRAM 读回和画面。
- **DI 与 VD1 共用字段**。`diwr_set_power_control` 可直接切 VD1 和 DI POST。两份归档 DT 都未提供 `post-wr-support`，probe 将支持设置为 0，常规 DI 注册/注销调用受 `post_wr_en && post_wr_support` 保护。视频层的 `DI_POST_PWR` 也未定义。保留其它 DT、显式调试或构建变体的独立边界。

本批未修改固件行为。主机核对覆盖 GXL 表、VD1 延迟 worker 关键路径和 DOS 供电封装，不涵盖硬件复位完成。下一 A9-03 核共享 RDMA 提交及完成，承接 OSD 与有效帧对照。0067 独立验收。

有效源码指纹：`vdec_power_ctrl.c` `5ac9b846fea019589efdb1ba3e2beb6da4bf641c65fd48787be15b5e95d037a4`，`vdec.c` `c302c977692bd8a5bfcf1a3f3225da898ee1dc84054f27e878f49b79ed556867`，`vpu_ctrl.h` `b0177175bdfd2d31ff06fef54174d4ca94476e43f981130775ef47a23fc3a572`，`video_hw.c` `e5a92588e6f1c6588397a1375bf29f4f7f4026c04899b0827f2f4975580e712b`。两份 DTB 的来源见[构建归档](../evidence/firmware-47465732933-20261206/provenance.json)和[内部 DTB 归档](../evidence/firmware-47465732933-20261206/internal.dtb.json)。

## 2026-12-17 VDEC 关电引用下溢

`media/0007` 在 `vdec_mutex` 内保护零引用。共享引用仍由最后一个持有者关闭。legacy backend 无引用但 `vdec_on()` 仍报告开着时，允许关掉固件或复位留下的核心。无引用且已关时，跳过关电。基于 runtime PM 的后端在没有 VDEC 引用时跳过释放，避免继续减少底层使用计数。主机测试用实际函数覆盖重复释放、同一核心两次取得后逐次释放、两种 legacy 后端清理、runtime PM 无主时保持、释放后重新打开及非法索引。

`amstream` 的 MPTS 打开路径会预取得 VDEC1、HEVC 两个引用，再按输入格式关掉一个核心。错误回滚、不同调用者的引用归属以及返回 void 的 PM 上电失败仍需跟踪。本补丁使用已有的 `vdec_on()` 判断零引用的硬件状态。部分上电或关电的硬件状态待实机核查。

## 2026-12-17 VD 延迟关电到期后重查

`linux/0092` 保留共享的 100 次 worker 宽限期。到期后，只要某层仍有 pending，后续 VSYNC 调度的 worker 就继续读取硬件 VPP_MISC。该层 preblend 和 postblend 都清零后，只对该层执行一次 SRAM 关电。重新启用仍在同一锁下撤销 pending。移除了只在 worker 中被清除、没有消费者的两项 layer changed 标记，避免它们在另一把锁下读改写同一个 pending 字。Dolby 计数和处理独立保留。

源代码主机回归复现原 worker 到期后无法补关，验证改版在两层先后结束混合、重新启用取消、重复调度以及独立 Dolby 到期时的行为。ARM 和实机待验，尚未关联当前播放故障。现场复测需确认同次播放的 pending、实际混合状态与 SRAM 读回，覆盖停播及快速重开。

### 上电修复的调用者边界

`vdec_poweron()` 和后端 `power_on` 都返回 void。legacy sleep 失败发生在开钟之前，解除隔离失败发生在开钟和 SRAM 上电之后，不能用同一个无条件回滚。当前 `vdec_on()` 仅读取 sleep 与时钟状态，隔离仍然开启时也可能报告已上电。runtime PM 后端从 `pm_runtime_get_sync()` 丢掉错误；该接口在失败时也增加 usage count，需要补偿。

确认了两条普通调用路径的所有权缺口。`amstream_open()` 在 `vdec_create()` 前拿 gate 和解码核引用。主实例或从实例创建失败时只清 port 标志、释放对象，未回滚此前取得的 gate 和解码核引用。多实例 MPTS 在格式确定前取得 VDEC1 和 HEVC，随后根据格式释放一个，关闭时再按最终格式推导释放目标。`vdec_ports_init()` 在 `enable_hardware()` 前建立实例，enable 和 component init 的错误直接向上传递；常规回收根据 port 类型释放，未记录本次实际取得的引用。先为这些路径建立逐实例持有和逐步回退，再传递后端错误，避免失败方的 close 消耗其他实例的引用。此处尚未修改 PM 接口。

### amstream 实例所有权

`media/0008` 把主从构造放在 gate／解码核获取和 port 状态发布之前，仍由 `amstream_mutex` 序列化。主设备只是已构造、尚未启动时，用 `vdec_destroy()` 清理从设备分配失败，跳过面向已运行解码器的停止流程。`vdec_create()` 在结构分配失败时同时归还已保留的实例 ID。

每个 open 的私有结构记录初始 VDEC1／HEVC 引用，MPTS 选核只归还自己曾取的引用。H.264 4K 的额外 HEVC 引用独立记录且同一个 open 只取一次。close 释放实际持有的引用，覆盖尚未设置格式就关闭的情况。用实际 open／close 和所有权函数做主机失败注入，验证主从分配失败不改 gate、解码核计数或已发布状态，以及 close 保留其他持有者的引用。ARM 和实机待验。现有 PM 接口仍返回 void，下一步仍需处理后端上电失败及 V4L2 调用路径。

### V4L2 初始化回滚

`media/0009` 记录 V4L2 实例持有的解码核引用、gate、流缓冲和解析器。初始化失败与正常关闭共用释放路径，失败后恢复原 port 配置。没有开始 `vdec_init()` 的实例只走对象销毁。尝试初始化后释放时，共享已初始化计数与路径占用只由真正完成初始化的实例扣减。流解析器只有在初始化成功后才释放。H.264 4K 的辅助 HEVC 核也由实例归还。

主机故障注入覆盖对象分配、硬件入口拒绝、流缓冲、解码初始化和 ES 解析器失败，另测成功的 frame／ES 关闭、重复关闭和保留另一实例的 HEVC 引用。测试使用实际 V4L2 adapter 控制流程和模拟底层资源，完整 ARM 构建及设备验收待做。更底层的 `power_on` 仍返回 void，实际 CCF 或 PM 上电失败的传播及所有后端回滚继续单列。
