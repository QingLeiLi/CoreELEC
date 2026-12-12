# E900 隔行 DI 的提交顺序验证

用 `decoder / image` 构建。默认关闭 `source_trace` 与 `vdin_capture`，沿用盒子的现有显示配置。启动阶段、回环采集和 DI 提交记录是独立开关。

## 下载后确认

工作流的 **Verify linked DI diagnostics** 检查原始 ARM64 Image 及配套内核配置。归档 `logs/di-diagnostics-<run>-<attempt>.json` 给出提交号、Image SHA-256 和内核内的标记。完整镜像的 `*-USB-TEST.img.gz.json` 中 `fat_readback.e900-Image` 应与此 SHA-256 一致。另确认 `build-metadata.json` 中 `usb_image_prepared=true` 且为同一个 run。0081、0082 的代码已做独立的本地检查，归档标记确认的是链接和产物身份，实机结论以采集为准。

上机后确认两项运行时版本均为 1。

```sh
cat /sys/module/di/parameters/e900_di_weave_ref_api
cat /sys/module/rdma_mgr/parameters/gxlx2_submit_di_api
```

## 两个观察窗口

在同一启动、同一本地 1080i50 样片、同一 HDMI 输出模式及静音下，比较默认多场（`debug_blend_mode=-1`，实读 `post_blend=5`）和双场直织（`debug_blend_mode=3`，实读 `post_blend=3`）。两侧先停播再设置，各取首次活动提交和稳定换场两个短窗口。保持 `bypass_all=0` 和 `mcpre_en=N`。直织需要用户确认彩条持续运动，默认多场需要用户确认异常。发布内核的系数临时试验默认关闭。不要沿用之前二进制试验时的寄存器控制值作为本轮默认值。

从构建归档的 `debug-tools/` 拷贝 `e900-submit-trace.py` 和 `e900-collect-di-motion.sh` 到盒子。打开 `/sys/module/di/parameters/e900_di_trace` 取得 `E900-DI-FIELD` 及 `E900-DI-POST`，采完恢复原值。提交采集的一个短窗示例在下方。首场窗口应在触发开播前开始，等待实际解码启动后立即冻结。若计数溢出，保留记录并缩短窗口重取。

```sh
dest=/storage/e900-di-rdma
mkdir -p "$dest"
trace=$(python3 e900-submit-trace.py start) || exit
generation=$(printf '%s\n' "$trace" | python3 -c 'import json,sys; print(json.load(sys.stdin)["generation"])')
sleep 0.3
python3 e900-submit-trace.py stop --generation "$generation" --out "$dest/default-steady.json"
```

对每个窗口分别保存原始 JSON、对应的 dmesg 日志、播放进度和解码错误计数。按 boot、代次、handle、batch 和 item 顺序检查 `1702` 大小、`1701` 初始与最终复位、`17e8/2010` GEN、`17e9/2011` Canvas 和 `170d` 混合控制。关联 `E900-DI-FIELD` 的 ready / request / live。两侧允许队列内容和场号变化，关注同一场请求对应的下一次读回。没有捕获首场、批次欠缺或 overflow 时，不把缺行解读成漏写。已有采集只能验证软件批次和 IRQ 关联，GO_FIELD 的硬件作用仍需要有效画面对照。

## 48837273421 U 盘对照

同 boot `56808c7b-6f8b-4f85-8e8c-616d90859eac`，`/flash=/dev/sda1`、`/storage=/dev/sda2`，两个诊断接口均为 1。用同一 25 秒 1080i50 样片，播放输出均为 1080p50 12-bit YUV444 SDR。用户确认直织彩条持续运动、默认多场稳定浅蓝。两次解码错误和丢帧均为零。两个首场窗口和两个稳态窗口均未溢出。

首个完整配置批次，两侧的大小和初始 POST_CTRL 分别在 item 43、53，IF1 GEN 在 62、IF2 GEN 在 74，且 GEN 都是 `0x3a445701`（bit29=1）。最后的 POST_CTRL 都在 90，相关批次均有关联 IRQ。两侧共享的 GEN bit29 与复位提交顺序未分叉。首批开始在 IF2 Canvas（直织 0，多场 d8）以及混合和最终控制上分叉。稳态多场的 MTNRD、IF2 Canvas 和最终 POST_CTRL 依序落在同批。首组多场的三场 seq 1/2/3、场序及地址均与各自 pre-ready 对应，第三场运动地址同为 `0x375f2000`。未检查缓冲像素或 GO_FIELD 的硬件行为。后续优先验证处于活动状态的 IF2 和 blend，保留正常硬件控制组合。原始 JSON 在本地 `cloud-artifacts/48837273421/usb-di-{weave,default}.json`。

### 抓帧边界与无需重构建的对照

- `amvideocap` 用显示 vframe 的 Canvas 作 GE2D 输入。`dump_pic capture_post` 会取出并归还 vframe，随后读取其 NR 地址。这两个入口都无法看到 inline DI 混合后的像素，也无法按 post 消费的序号读取指定 IF2 场。
- `de_post_process()` 的 DI 写回分支同时关 inline 的 `di_vpp_en`、开 `di_ddr_en`，板级默认也未声明 `post-wr-support`。写回会改变被测路径。USB 产物的 kernel config 和补丁清单也确认这版未编入已校准的 VDIN 回环。日后启用 VDIN，可在 ENCP 验证新鲜输出像素，位置在 DI 与 VPP 之后。
- 源码另有 `debug_blend_mode=6`（`PULL_DOWN_NORMAL_2`）。`mcpre_en=N` 且无翻转时，相比多场模式 5，IF1/IF2 的前后场对调，IF0 仍取当前场，运动图仍取后场，硬件 blend 模式仍为 3。可用当前 U 盘做一轮对照。先在菜单空闲态处理首次设置向导，之后同片、同 HDMI 模式确认默认多场仍复现。试验期间用提交表核对控制字和运动 Canvas，用源码核对两场如何绑定到 IF1/IF2。两路仍用固定的两个 Canvas 槽，交换的是槽所指的缓冲。0080 的场来源日志仅覆盖模式 5，模式 6 缺少实际槽地址回读。
- 若对调后彩条恢复且持续运动，优先核对 IF1/IF2 的场分配和读口配置；若仍浅蓝，仅排除这次对调能恢复画面，继续保留 IF2 读口/像素、运动图及 blend 候选。画面或提交与预期不符、解码停顿、出现设置向导时，结束该轮并还原 `debug_blend_mode=-1`。

同次 U 盘启动的 Kodi 日志显示，设置向导 XML 于 09:13:31 载入，首个样片于 09:19:33 打开。运行中的设置插件在未完成向导时独立启动 `openWizard` 线程。用户观察到向导叠在彩条上，首次可见时刻未测得。后续目视对照先在停播状态处理向导，再开始回放，以便分清首次设置界面和视频层。

同一 USB boot `56808c7b-6f8b-4f85-8e8c-616d90859eac` 实测。Kodi 空闲时在主界面，`mcpre_en=N`、`overturn=N`。同片同 HDMI（1080p50、12-bit YUV444 SDR），用户确认默认模式 5 和对调模式 6 都稳定浅蓝。第一次模式 6 的提交成功采到，用户未看到画面；第二轮有目视确认。两轮模式 6 均在播放退出后还原 `debug_blend_mode=-1`，只使用 U 盘系统。

目视对照两侧的稳态 `DI_POST_CTRL`（`0xc008117d/0xe008117d`）、`DI_BLEND_CTRL`（`0x81f00000`）、MTNRD（`0x1d100/0x1d700`）和 IF1/IF2 槽集合一致，记录均未溢出，解码采样零错误。本次对调前后场仍不能恢复画面。下一次补观测时，应按同一场序号记录两路读口对应的完整 Canvas 地址、场像素和运动图，再用经彩条校准的下游回采确认输出。单独使用 `canvas_read()` 只能读取软件影子。原始数据在本地 `cloud-artifacts/48837273421/usb-di-swap{,-baseline,-repeat}.json`。

### 0084 按场关联硬件完成状态

在 `pre_de_process()` 提交新场前清除本缓冲的旧完成位。接收 pre IRQ 时，把应答前读取的 NRWR/MTNWR 状态最低两位保存到该次写入的缓冲。进入 pre-ready 时从这个缓冲取完成位、NR/MTN 地址及步长。这样 pre RDMA 延迟入队时，记录跟着缓冲走，避免把下一次 IRQ 归给前一场。模式 5 和 6 的 post 记录均包含前场和后场各绑定的 Canvas 槽及 IF1/IF2 实际使用的槽，配合 0082 的提交序列核对。

`pre_de_done_buf_config()` 可能在持有 `plist_lock` 并关本地 IRQ 时执行。已有 `dump_pic` 会做映射、文件操作或取出并归还帧，不能放到这个钩子。`di_vmap()` 对低端 CMA 使用直接映射，对高端页可能分配并建立映射，`codec_mm_dma_flush()` 的方向和调用时机也不能直接套用。像素探针下一步需先确定两种分配路径的 CPU/DMA 同步方案和容量边界，在同一所有权周期保存小块 NR/MTN 样本，避免在临界区分配或写文件。原始完成位和 Canvas 绑定只证明中断状态和软件选址，不能证明内存内容或混合输出有效。

0084 已用本地固定源码编译 ARM64 的 `deinterlace.o` 和 `deinterlace_hw.o`，并验证补丁零模糊应用。整镜像、实机和原始像素采集待完成；像素探针见下节，与 0084 在同一次 U 盘构建验收。

### 0085 完成场的原始像素取样

实机只读核对了 48837273421 的设备树和启动日志。DI 使用 `flag_cma=1`、40 MiB CMA，每个局部缓冲单独分配。0085 仅访问这种可确认所有权的 ARM64 内建 DI 缓冲，要求分配首地址与 CMA 页相符、源明确报告非安全视频，并按对应的 NRWR/MTNWR 完成位分别采样。未知类型、未完成或范围不符都有状态记录。在原 pre-ready 临界区内每个平面只同步与读取同一已完成场的数据，不映射新地址、不分配、不写盘；对齐的缓存无效化范围必须完整落在各自平面内。

取样默认关闭。诊断时先开 `e900_di_trace`，在片源打开前向 `/sys/module/di/parameters/e900_di_sample` 写入 `1`，每次触发最多记录八场。每场 NR 和 MTN 各在四分之一高度取横跨八处的八字节，dmesg 的 `E900-DI-PIXEL` 行带场序号、缓冲索引、行和步长。每次播放使用新的 dmesg 时间窗口，结束后向两个参数写入 `0`。这些原始字节可比对条带、变化或零值；取样点落在静止区时，字节相同不能单独判定数据停滞。缺 MTN 完成位时也只说明该 IRQ 未呈现完成位。

实机判据：先用同一份 25 秒片源在双场直织下确认运动彩条，保留 NR 正常参照；再切回默认多场，按序号将 NR/MTN 样本和 0084 的 post 缓冲身份配对。若找到首个异常样本，沿该缓冲追 pre 写入；若样本与参照相符，只能确认被取样位置，下一界面为 IF 读出和 DI 混合后的像素。现有取样不替代 VDIN 下游回采。ARM64 DI 对象、实际采样函数的主机边界测试和零模糊补丁应用通过，完整镜像及真实 CMA 样本仍待 U 盘验证。

### 0086 详细日志与同版验收

在相同的运行时 `e900_di_trace` 开关下，新增下表。默认关闭，现有 pre/post 限流继续生效；原始像素仍需单独启用 `e900_di_sample`。

| 日志 | 内容与关联键 |
| --- | --- |
| `E900-DI-WR` | pre 请求的 NR/MTN 写口地址、Canvas、窗口、NR 位深及 MADI/MCDI 状态。按 `pre` 和 `idx` 连接实际入队的场 |
| `E900-DI-FIELD ready` | 该场已接受的 IRQ 状态和掩码、位深、地址和步长。按 `seq`、`idx` 对应 `E900-DI-PIXEL`，按 `pre` 和 `idx` 对应 `E900-DI-WR` |
| `E900-DI-OWN` | 多场 post 请求的前、中、后三个 pre 序号及各自 IRQ 状态。按 `call` 与 post 配置和缓冲绑定关联 |
| `E900-DI-READ` | 每个 post 回调的 IF0、IF1、IF2 请求配置，含 Canvas、亮度/色度窗口、位深、分平面、隔行和输出场。即使端口没使能也可记录其配置，是否启用需看混合请求和提交值 |
| `E900-DI-MIX` | 模式、运动图窗口、MC、方向、输出路由（VPP/写回）、hold、urgent 和垂直跳行。区分直织、正常多场和对调多场的请求参数 |

0086 的日志只来自请求或驱动保存的中断状态。使用同一启动里的 RDMA 提交和 live 记录核对输出前的配置，仍以实际像素判断画面质量。构建产物的 `di-diagnostics` 报告校验取样参数和新日志是否链接进 ARM64 Image。先验证同片的直织与默认多场，再按结果决定是否需要同版启用回环。源级启动追踪独立于上述日志。

### 一轮取得两侧的证据

Workflow 选择 `decoder / image`，保留默认勾选的 `vdin_capture`，`source_trace` 可关。构建会校验 VDIN/VIUIN 内建配置、VDIN 回采链接标记及 DI 日志链接标记。对照脚本在构建产物的 `debug-tools` 中。在 U 盘系统刚启动、HDMI 为 1080p50、Kodi 主界面空闲时，运行：

```sh
python3 e900-di-compare.py /storage/e900-di-test/diag-1080i50-bff-h264-25s.ts
```

使用同一 ENCP 会话。直织必须先取得有效完成号、CRC、时间戳和两帧变化的正常彩条正例。通过后再播放默认多场。每段保存初始及稳态 RDMA 批次、按场的 NR/MTN 日志、ENCP 图像和 VPP 稀疏候选。稀疏候选在对应 ENCP 采样之后运行；未恢复选择器时立即中止。报告及原始图像写到脚本输出的 `/run/e900-di-…`，运行结束须在重启前取回。结果记录回采会话与代次，VDIN 无新中断时标记失败。脚本在两个片段之间不重新开 VDIN，也不补开共享时钟以强取第二组图。

观测边界：ENCP 位于 VPP 之后；现有稀疏 VPP 选择器只保留候选值，需逐级场景校准。没有已核实的 inline DI 混合器输出回采点。若两路历史场与运动图样本有内容而 ENCP 已异常，故障范围会收窄到 DI 读出、混合及 VPP，不能只凭这一组判定其中某一级。主机验证覆盖正常采集、校准失败停止和参数恢复；盒子硬件结果待这版构建。

### 0087 读口实际寄存器与提交查对

现有源码能确认 `DI_DIWR_*` 是 DI 输出写回通路。打开常规写回会改变 IF0 取数路径、输出模式、写回中断和队列流转，无法将写回结果直接等同现场故障。因此本轮维持当前播放配置，补诊断证据。

`E900-DI-PORT live` 在现有总线可用及 inline 路由有效的保护下，分别记录 IF1/IF2 的 GEN/GEN2/GEN3、亮度和色度 XY、repeat、formatter 和宽度。顺序提交记录同步覆盖两路对应的配置字和运动读口 XY。配对时将 live 读回与此前已提交的表对齐；同一个回调号的 request 是后续请求，不能用作 live 所属批次。直织的 IF2 无法作为活动读口的正常像素参照，比较该窗口只用于确认哪些配置发生了变化。新日志与采集控制不改供电、RDMA 策略、混合参数、输出路径或写回使能。

### 全链路快照包

对照脚本对每个播放窗口分别保存空闲、活动取样前和活动取样后的状态。各窗口有 boot 和 uptime 边界，并与同一片源 SHA-256 关联。包内容如下：

| 位置 | 文件或记录 |
| --- | --- |
| Kodi、解码器和提供者 | 窗口内 `kodi.log`、decoder/VFM 状态、首帧与供帧生命周期 |
| DI pre、IF0/IF1/IF2、运动与混合 | `dmesg.txt` 按场的写口、完成状态、字节取样、槽绑定、混合请求和活动读回，配套初始与稳态有序 RDMA 表 |
| 显示 Canvas | `canvas.png`、`canvas.bgr`、GE2D 的捕获状态与时间戳 |
| VD1 DCU、PPS、HDR/CSC、blend/OSD | `playback/first.json` 或 `playback/replay.json` 的生命周期、写入、读回、表及 IRQ，配套活动 `e900-stage`／`e900-snapshot` 和 VPP 稀疏候选 |
| ENCP 到 HDMI | 校准过的 ENCP 双帧、原始回采包、槽关联及 CRC，以及独立的 HDMI TX 配置、AVMUTE 和 Kodi GUI 状态 |

`result.json` 索引窗口、可用日志、环溢出、取样文件和失败原因。快照先写 `/run`，成功或部分失败都尽量打包到 U 盘的 `/storage/e900-evidence/`。仅当 /flash 和 /storage 仍是本次 U 盘时归档。空间不足时保留 `/run`，重启前可将其取回。整个窗口内是相邻取样，并非同一硬件帧上的原子快照。DI 混合直出没有已校准的独立像素口，HDMI TX 只存配置和状态，电视画面仍需实物观察。

### 0088 查到读口硬件 Canvas 地址

0087 的 IF1/IF2/MTNRD 实时寄存器只给出 Canvas 槽号。0088 进一步把当前硬件槽号查到真实 LUT 项，同时取驱动影子，逐字保存地址、stride、height 和包含块布局与 endian 的原始字。查询用既有 Canvas 读选择器，和驱动配置共享 Canvas 锁，只读实际启用的 packed 路由候选。每路 `E900-DI-LUT` 与同一 `call` 的实际端口和运动读值配对；再按时间、有效批次及前一请求的场身份，核对期望物理地址。不同寄存器顺序读取，仍非原子硬件锁存。

- 读口槽号偏离前一有效提交时，追 IF1/IF2 或 MTNRD 对应 RDMA 批次。
- 槽号正确但 LUT 实址、stride 或布局偏离该场绑定时，追 Canvas 配置或槽覆盖。用同锁下的硬件与影子比较区分两者。
- 槽号、硬件 LUT 和 NR/MTN 样本一致且回采仍浅蓝时，记录剩余边界为读请求实际取数、DI 混合及 VPP；不能把地址正确当成像素被消费。

厂商同树内的 DI ready 调试序列在禁用代码里会切换选择器并复位 pre；新版 DI CRC 地址与本代的运动读／写配置重叠。两者都未用作 GXLX2 现场探针。没有确认可靠的 inline DI 混合直出读口。

### 48918901401 同启动实机对照

USB 版源码 `a38b3e0a41`，boot ID `7b434a25-85b0-4a68-b0cf-f31684b9a20c`。同一长片和接收模式为 1080p50、12-bit YUV444 SDR。工具运行时在 RAM 修正开播后校验 HDMI 输出、Kodi RPC 超时与本地六色长片的校准模板。USB 保留之前的启动文件，试验完成后自动归还运行参数。原包为 `cloud-artifacts/48918901401/e900-di-1797083192468865373.tar.gz`。

- 直织 ENCP 是两张不同的六色彩条，默认多场的两张 ENCP 均为 RGB 全零。四张图通过同会话槽号、完成代次和 CRC 检查，完成代次依次为 35、605、1655、2154。两轮 Canvas 受控取像均有非零图像，解码器帧错误及硬件错误均为 0。
- 前八场 NR 样本两轮均为非零，七场按序号字节相同。运动图两轮均有六场非零，七场采样相同。每场取局部字节，直织不消费运动图，两组相似不能单独证明运动图正确。
- 异常组在 43 个调用点记录 IF1、IF2、运动读口，129 条硬件 Canvas LUT 原字均与同锁下影子一致，无读回错误。首个有效三场提交后，读口地址为 IF1 `36dfa000`、IF2 `373f4000`、运动 `375f2000`，对应前一请求绑定。四个提交窗口均未溢出。
- VPP 稀疏探针两组均在 5 秒到达 125/128，并成功还原选择器。本轮无有效 VPP 候选值，后续采样窗口修正为 8 秒。结论落在 DI 取数、混合至 VPP 输出这段，需有效的中间像素才能进一步划界。

### VPP 稀疏补测与运动混合对照

在同一 USB boot 和 1080p50 输出下，直织与默认多场各补采两轮 VPP 稀疏探针，每轮 128 点且选择器正常恢复。直织两轮中，VADJ1 输入／输出和 VADJ2 输入／输出各自每轮均为 16/16 非零。默认多场上述候选点每轮全零。postblend/OSD1 两侧始终全零，不纳入判断。VADJ1 输入是目前最早可重复区分两组的候选选择器，物理位置及字格式仍待校准。

同启动追加 `PULL_DOWN_MTN`（2）对照。该路径继续使用下一场运动图并开启运动读、EI 和 blend，选择硬件 blend 模式 0，并不为 IF2 绑定第三场。采集窗口记录实际寄存器与槽号。若结果仍零，说明故障不只在正常三场分支复现，保留两模式共用的运动读和混合路径。若恢复响应，沿正常模式 3 与该模式之间的 IF2 绑定和混合选择差异追查。模式 2 同时更改这些变量，结果不能单独证明其中某一项有缺陷。采集完退出播放并恢复原参数。

运动混合模式 2 实测两轮同样 128 点全零，两轮均完成选择器恢复。活动态 `DI_BLEND_CTRL=81c00000`，默认三场为 `81f00000`。两组的 `DI_POST_CTRL` 低位仍是 `0x117d`，两者均开启运动读、EI 和混合。模式 2 的 23 次活动读回都保留 `IF2_CANVAS0=d8`，表明这一轮没有取得干净的 IF2 隔离。源码解释了这个残留：`PULL_DOWN_MTN` 不给 IF2 分配新槽，但共用的后级配置和换场函数仍可能提交 IF2。故障可以在硬件混合模式 0 下复现，默认混合模式 3 本身并非必要条件。现场两次扫描未做同步 ENCP 回采，结论限于 VPP 候选读值。原始数据为 `cloud-artifacts/48918901401/vpp-followup.json` 和 `vpp-motion-console.log`。

干净的 USB 软件重启后，在本次 boot 第一次开播直接选运动模式 2，再播放直织作为同启动正例。boot 为 `9e7d8362-c573-4768-8458-7a85c20d641d`。两组各完成两次 128 点扫描且选择器均恢复。模式 2 的 23 次活动读回与直织的 16 次活动读回，IF2 Canvas 均为 0，IF2 GEN 的使能位均为 1。运动模式的 VADJ1 输入两轮各 16 点全零，直织两轮各 16 点非零。旧 IF2 槽 d8 可以排除为故障前置条件。该实验未关闭 IF2 读口硬件，也未隔离运动读与混合。两种实际配置的 `DI_POST_CTRL` 低位为 `0x117d` 与 `0x1142`，应追同组变化的运动读、EI、混合及其行缓冲，而不是继续尝试改 IF2 旧槽。原始数据为 `cloud-artifacts/48918901401/vpp-motion-fresh-console.log` 和 `vpp-motion-fresh.json`。
