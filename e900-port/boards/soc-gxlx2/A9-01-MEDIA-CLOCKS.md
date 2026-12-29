# A9-01 媒体时钟生产者、消费者与失败路径

2026-12-10，仓库基准 `d340f0d209`，Linux 固定 revision `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41`，媒体包 `60561618f2bf154c1438d3c790b625ff01f215c3` 与 media/0001–0004。板级绑定来自 run47465732933 的实际 DTB，运行日志来自同次部署及另列的 build294。

| 域 | 绑定、启动与消费者 |
| --- | --- |
| SoC 时钟控制器 | DT phandle 5 指向 `/soc/hiubus@c883c000/clock-controller@0`，匹配 `amlogic,gxl-clkc`。固定内核的 GXL `clk_media.c` 注册 VDEC/HCODEC/HEVC 的双路径 composite 和最终 mux，VPU/VAPB 使用同一时钟控制器。 |
| 码流和媒体核 | `/mesonstream` 的 parser_top/demux/vdec/clk_81 分别是 ID 70/53/26/12。VDEC/HCODEC/HEVC mux 为 160/169/178。amstream 在 probe 中装载共享 gate 表，media/0002 在 CPU 分派表登记 2a。VDEC 消费普通 H.264、MPEG、MJPEG 等，HCODEC 消费 H.264/JPEG 编码，HEVC 前端服务 HEVC/VP9/AVS2 等。AV1 在 2a 被 codec probe 拒绝。 |
| HEVC 后端 | DT 没有 `clk_hevcb_mux`（也没有 SC2 前端名 `clk_hevcf_mux`）。CPU 顺序判断仍将 2a 纳入后端 manager、generic/legacy 开关和 `source_changed`。共享 gate 跳过缺失时钟，随后 back-off 仍减计数并清前端缓存。即使只调速，`vdec_set_clk(VDEC_HEVCB,...)` 也会在判断 mux 存在前整字写 `DOS_GCLK_EN3`。 |
| VPU 与显示 | `/vpu` 匹配 `amlogic, vpu-gxl`，绑定 vapb/interrupt/gpll/VPU 两路径及最终 mux。归档探测请求 666666667 Hz，读回 664000000 Hz。两段 parent/rate 切换忽略 CCF 返回，probe 也未检验 `set_vpu_clk`。HDMI 的 DT 节点没有命名 clocks，GXL TX 仍走自己的系统时钟与 HDMI PLL 流程。[HDMI PHY/PLL 审查](A5-03-HDMI-DISPATCH.md) |
| DI / dummy VENC | `/deinterlace` 没有 `vpu_mux`/`vpu_clkb_composite`；0005 只把 2a 的 `-ENOENT` 归为可选，0066 另管 DI 代际门槛。历史 build294 缺钟日志独立于后端解码时钟。dummy VENC 的 `venci_top_gate` 与查询的 `enci_top_gate` 有明确名称不一致，同次部署日志也有 lookup error。该路径属于 dummy ENCI，当前 HDMI 画面/0067 故障关联未建立。 |

## 已证错误传播

- `vdec_set_clk` 查出 mux 空时返回 -1，但前后端 rate helper 仍更新目标 MHz 并返回正值。CCF 的 `clk_set_rate` 拒绝也只记日志，`vdec_set_clk` 仍返回 0。
- `vdec_source_changed_for_clk_set` 先存前端像素率，再用后端调用覆盖返回值；`hevc_source_changed` 看到相同像素率会直接返回。用真实函数、2a、空后端和模拟 CCF 复现：前端维持 498 MHz，代码返回 500 并缓存前后端各 500；提供者恢复后相同参数仍不重试，变更像素率才再次调频。上述 MHz 用例是主机模型，历史实机证据为前端实际 498→664 MHz、后端空及关停负计数。
- `amports_gate_clk` 对有效句柄的首次 `clk_prepare_enable` 失败也加引用并报成功。真实函数在模拟失败后计数 1，下次加引用变 2，prepare 只被调用一次，最终关停仍调用 disable。函数上的这类错误影响具名 gate 消费者；未观察到本机确实发生 prepare 失败。
- 基础 probe 把 `devm_clk_get` 的不同错误都折为 NULL（包括 defer），没有按“必需”或“可选”决定返回值。2a 后端属于已证不存在的钟，不能用它推断所有 lookup 失败都可忽略。

后端能力修复应统一注册、两套 PM、source 几处入口，明确避免缺失后端产生 DOS 写入并保留正常前端。通用 CCF 错误传播、失败后的重试与引用生命周期单独修。验收用同源同 boot 跟踪实际 rate、前端首帧和 stop/replay，并保留真实双核平台对照；本批只完成 DT 和白盒/主机检查。下一 A9-02 核媒体 reset、VPU 内存供电和域边界，0067 独立实机验收。

[实际镜像 DTB 来源](../evidence/firmware-47465732933-20261206/provenance.json) · [同次部署日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz) · [build294 时钟证据](../evidence/a7-02-hevc-pipeline-20261210/source-clock-sao.json)

固定内核归档中 `clk_media.c` SHA-256 `d98caf70fc628a83e19c23f143280f0aecf38479400b59fde7ac36e9a9371ea8`，绑定头文件 `ce6bdf108023dc5a89b21bad30afbdd091e13ee0fffb56d94207d03f31a39b89`。

## 2026-12-17 调频失败修复

`media/0006` 将 CCF 调频错误返回给调用者，并阻止四个 CCF setter 在失败时覆盖最后一次成功的 MHz。一次调频涉及两个时钟时，只有两段都成功才确认该输入。失败使两个输入缓存失效，下一次收到相同参数时可重试，保留成功时的返回值和既有 CPU 分派。GXLX2 仍只调 HEVC 前端。

用固定媒体源码应用补丁，提取实际 CCF setter 和上层分发，在主机注入缺失 mux、调频拒绝、双时钟第二段失败，检查返回值、缓存和重试。此补丁处理调频，首次 gate enable 引用记账与 lookup defer 仍需独立核查调用者和回滚。ARM 构建与实机回归待验，4K HLG 帧归还故障仍按原证据推进。

## DI 可选时钟的生命周期复核

取现行 DI probe、suspend、resume、remove 的实际代际判断和 0066 的能力函数做主机对照。E900 默认 legacy 下，四处均跳过该可选时钟，核对的 `52045982509` DTB 中该节点也无 `clocks` 和 `clock-names`。显式关闭 legacy 的 GXLX2 则会走四处。TXL 会走 probe 和 resume 的 enable，却跳过 suspend 和 remove 的 disable；TXLX 只在 remove disable，仍会在多次 suspend／resume 时累计有效时钟引用。该差异需要有有效 CCF 时钟才能引发计数不平衡。原 `di_get_vpu_clkb` 还会将有效的 `vpu_mux` 引用留在局部变量里。主机门槛对照及 0005 缺钟、成功、defer 对照均通过，记录在 `e900-port/local/whitebox/di-probe/check-clock-lifetime.py`。修复须兼顾其它板型既有的挂起时钟策略和引用所有权，当前先保留时钟写法。没有证据将该分支关联到 E900 默认黑屏。

## 共享媒体时钟的请求归属

media 0019 将 `amports_switch_gate()` 和 `clkg12` 直连 mux 回调接到同一份启钟状态。原版两个入口共享引用计数，首个 enable 失败后仍记引用，另一入口看到引用非零便跳过启钟，最后释放还会关闭从未打开的时钟。现在两路在节点锁下共用启停更新，后续请求可以重试，最后一个引用才关闭已启用的时钟，多余的释放不会把计数减成负值。HEVC 前后端的直连回调只在 CCF 启用成功后写其内部 gate。主机编译两条实际路径，对四个 mux 逐一注入故障，也复跑了 V4L2 的 stream gate 对照。夹具在 `e900-port/local/whitebox/media-gate/mux/`。核心供电入口仍采用旧返回合同，ARM 与实际时钟行为待验。

media 0018 将检查入口接到 amstream 打开和 TS parser 初始化。amstream 逐项取得 `demux`、`parser_top` 和 `vdec`，错误按原 errno 返回并逆序还回已取得的引用，再销毁已创建的解码实例。TS parser 的独立 `demux` 请求失败时，在改动 PCR 状态或读取 parser 寄存器之前返回。主机执行实际 amstream 打开与 TS 初始化函数，覆盖另一持有者、三路分别失败、双解码器、实例创建失败、正常重试、旧 SoC 和仅音频入口。TS 状态、中断和 PTS 归属回归通过。夹具在 `e900-port/local/whitebox/media-gate/amstream/`。ARM 与实机待验。

media 0017 为 `demux`、`parser_top`、`vdec` 将软件引用与实际 CCF 启用结果分开记录。原调用者在启钟失败后仍照原合同计一次平衡引用。可检查的入口只在启钟成功后领取引用。这样后续请求能重试，原调用者的释放也不会挪用检查入口的引用。V4L2 逐项检查三路时钟并在失败时逆序回滚已取得的项，由已有解码初始化错误出口释放实例。缺失的时钟保持原有空操作语义。直接共享 `ref_count` 的解码 mux 留在既有实现。主机注入每一路失败，验证普通与检查入口交错释放、失败后重试、可选时钟及 M6/M8 门槛。夹具在 `e900-port/local/whitebox/media-gate/v4l2/check.py`。ARM 与实机待验。

`vdec_init()` 的 TS stream buffer 初始化失败后，amstream 的 `video_port_init()` 会执行 `vdec_release()`。它根据 `vbuf.ops` 调用 TS 释放回调，即使初始化从未成功。在 media 0011–0012 上，失败路径已归还本次取得的 `demux` 引用，原回调再次归还，可能减掉 amstream 或另一持有者的引用。media 0013 用成功路径最后设置的 `BUF_FLAG_IN_USE` 判断是否应停 PCR 和释放 TS parser。失败时仍释放已分配的本地缓冲。固定源码主机注入缓冲分配失败与 demux 初始化失败，验证另一持有者的引用保持 1，PCR 未被误停，内部缓冲释放一次，外部缓冲保持。正常释放和重复释放对照通过。主机夹具位于 `e900-port/local/whitebox/media-gate/tsdemux/check-release.py`，ARM 与实机待验。

media 0012 补齐 TS parser 在内建 demux IRQ 注册失败后的清理。固定源码主机对照在 0011 基线上复现 demux 中断掩码已打开、parser 回调摘除时中断仍打开。修复后仅在 demux 注册成功后开其掩码，失败则先关闭 parser 中断、清除两个 hole 寄存器，再摘除已注册的 parser 回调。主机覆盖失败后重试、正常释放及 0011 的时钟引用保持。外部 DVB 回调走独立分支，仍需单独核对。原始对照在 `e900-port/local/whitebox/media-gate/tsdemux/check-irq.py`。ARM 与实机待验。

固定媒体源码全树调用点包括 amstream 文件会话及缓冲状态读取、V4L2 适配层、TS parser、DVB、JPEG/H.264/H.265 编码器、旧平台解码调试读取及解码器电源的 mux 操作。amstream 和 TS parser 各自取得 `demux` 引用。`tsdemux_init()` 失败的调用方直接返回初始化错误，正常释放留给成功初始化的 parser。因此该函数自身必须在失败分支归还自己的引用。

media 0011 将无 `fetchbuf` 的拒绝提前到启钟和寄存器操作之前，并在既有 PTS/IRQ 失败清理后归还 TS parser 的 `demux` 引用。主机编译固定源码实际 init/release 函数，保留另一调用方持有的 1 个引用。原版在无缓冲、视频 PTS、音频 PTS、parser IRQ、demux IRQ 五种失败后都遗留第二个引用。修复后均回到 1，无缓冲时寄存器操作由 22 次降到 0，正常初始化、失败后重试和释放对照通过。模拟仅替换时钟、IRQ、PTS 和寄存器操作，未验证硬件。测试在 `e900-port/local/whitebox/media-gate/tsdemux/`。共享 helper 的失败传播及其余调用者仍待分别验证。

固定媒体源码 `60561618` 的 `amports_switch_gate` 丢弃内部返回，现行 amstream 和 V4L2 启动分支也未逐个保存 gate 是否成功。`52045982509` 的实际 `/mesonstream` 绑定包括 `parser_top`、`demux`、`vdec`，此问题与 DI 的可选时钟分开。主机执行固定源码的真实 gate 函数：首个 prepare 失败后，第二个请求不再启钟。另对照只在共享 helper 返回错误且不记失败引用的候选：第二个请求成功启钟，但第一个调用者仍按现有行为执行 release，会把第二个使用者的时钟关掉。原始对照 `e900-port/local/whitebox/media-gate/check.py`。因此错误传播须与调用者的逐 gate 持有记录和失败回滚一同验证，覆盖失败后重试、两使用者交错、缺失可选时钟、Stop/replay。仅改 helper 的候选保留为反例，未纳入 decoder。 [固定媒体 gate 实现](https://github.com/CoreELEC/media_modules-aml/blob/60561618f2bf154c1438d3c790b625ff01f215c3/drivers/common/media_clock/switch/amports_gate.c)
