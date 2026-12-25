# E900V21C 原厂 DI 多场白盒对照

旧本地云端产物及部分原始采集已清理。下文保留结果、采样参数和历史文件名，见[本地产物保留说明](LOCAL-ARTIFACTS.md)。

## 输入与边界

原厂样本直接取自旧盒 `1055E4A92BD1（旧）` 的 eMMC 备份。boot 分区偏移 `0x43000000`，解包内核为 2022-06-09 Linux 3.14.29，版本与备份的 `doc/kernel_version.txt` 一致。解压 Image SHA-256 为 `ac373525bf48700c1cba4879ceb3ef9b5e51841ff9c33331cd5ec75776bedc7e`。对照的 CoreELEC 为 48918901401，Image SHA-256 为 `88233ae39be1eb7be4184fc0a7efcda080ea06d19a1173e9d0969bdb05c948bb`，活动日志来自 `e900-di-1797090692498967473`。之前使用的 E900V22E-YYFROM 是 2021 年过渡固件。此次判据以原机 2022 年内核为准。原厂侧证据为镜像参数描述符、控制流及原机 DT；缺少原厂运行同一片源的寄存器和画面。

## 影响多场取数与混合的差异

| 项目 | 原机备份 | 当前 CoreELEC |
| --- | --- | --- |
| 运动补偿（MC）和缓冲 | `di.mcpre_en` 的参数映射到 `ffffffc00203d4ec`，镜像初值为 1。`di_probe` 在 `ffffffc001743438` 检查 0x2a，进入 `ffffffc0017433f8`，写该开关为 1，并置位另一个在 `di_init_buf` 中参与 10-bit 打包的标志。 `de_post_process` 在 `ffffffc00174948c` 读取同一 MC 开关，非零走 `ffffffc0017494a8` 的 `enable_mc_di_post`。原厂函数后续配置运动向量读口 0x2f95–0x2f97 和 MC 控制 0x2f70。 | 当前 U 盘实读 `mcpre_en=N`，故障回采 `mc=0, motion=1`。运动检测图（MTN）和运动向量补偿（MC）是不同路径。现有 `set_di_flag` 对 GXLX2 落到 8-bit/MC 关闭分支，也没有置 `mc_mem_alloc`。打开 sysfs 上的 `mcpre_en` 不会给现有布局补出 `mcvec_adr`、`mcinfo_adr` 及对应空间。 |
| NR/历史场位深 | 原 DT 的 `nr10bit-surpport=1` 被 `di_probe` 从 `…742e8c` 一带读取；`…7433d4–…7433e4` 选择 `di_force_bit_mode=10`，0x2a 分支同时使用上述打包标志。`di_init_buf` 在 `…741f4c–…741f6c` 执行按 5/4 扩展的宽度计算。该证据说明原厂有相应配置和分配路径，具体片源走到的 MIF 位深仍要看实际读回。 | 实读 `nr10bit_support=0`、`di_force_bit_mode=8`、`full_422_pack=N`。当前驱动读的是 `nr10bit-support` 属性。仅调 FIFO 深度保持了当前 8-bit 布局。 |
| CHAN2 场方向 | `di_hw_init` 在 `…74d2ec–…74d2f4` 将 0x170c 写成 0x2，bit17 清零。 | `ma_di_init` 先写 0x20002，只有 `>= GXLX` 的条件成立才写成 0x2。E900 的 DI 布局兼容 ID 为 GXL，因此跳过第二次写。源码将 bit17 解释为 CHAN2 场号反转。运行时已定位到的其他写点更新 [13:12]，还要在相同活动窗口读回 0x170c，以区分 PQ 等后续覆盖。 |
| EI 扩展 | `di_hw_init` 在 `…74d33c–…74d36c` 对 raw CPU 大于 0x25 设置 0x2028[31:30]=3，0x2a 命中。基本 EI0–3 初始化值与当前源码一致。 | 0x2028 的旧 GXLX 访问也放在映射后的 `>= GXLX` 条件里，E900 legacy 路径跳过。当前单场 EI 和清 POST bit5 能出画，故这项要独立验证。 |
| POST hold 与 pulldown | 参数描述符确认持有行数 `post_hold_line` 的镜像初值为 17，`pulldown_enable` 为 1。完整配置和稳态换场都携带 hold 入参写 POST 控制字。原厂现场参数及 PQ 是否覆盖初值未知。 | 实读 `post_hold_line=8`、`pulldown_enable=N`；故障窗口 `hold=8`。hold 单变量可在不改镜像的条件下对照，但需要在活动 POST 控制字确认 [21:16]=17。 |
| IF1/IF2 提交 | 原机 `enable_di_post_2` 的 0x2a packed 分支写 0x17e8、0x2010，不含 GEN bit29；POST 写保留 [31:30] 复位。稳态按 raw CPU 分支更新 IF2 Canvas。 | 同版首批和稳态已经确认 Canvas 映射。两路 GEN 的复位位 bit29 仍为 1，复核与过渡固件中看到的差异一致。直织也带 GEN bit29 且有画，是否影响混合取数待隔离。 |
| FIFO、仲裁、混合开关 | 原机 0x2a 写入仲裁低 16 位 0xffff 后，整组配置 DI FIFO 0x120、VD FIFO 0x180。POST bit5、内部 blend bit31 的正常构造与过渡固件吻合。 | 已实测单独对齐仲裁、两路历史场 FIFO 或 kdeint 均未恢复运动彩条。只清 POST bit5 可旁路恢复，尚无原厂完整配置在 CoreELEC 的对照。 |

## 验证顺序

1. 同源直织与默认多场活动窗口补齐 0x170c、0x2028、0x2f70、0x2f95–0x2f97 实读。核对 CHAN2 场序标记和当前 0x170c bit17 是否仍为 1，并核对 0x2028[31:30] 有无被其它初始化写入。
2. 有明确差异时优先隔离 CHAN2 bit17，原样保持 MC、位深、blend、FIFO 和仲裁。两组初态和片源相同，必须读取 switch 生效与新鲜 ENCP 帧。hold=17 可独立做同样的控制字回读对照。
3. 若要复现原厂 MC 路径，先补齐参数策略、MC 缓冲配置和填充、pre 完成状态及 post 运动向量有效读回，再验证 MC 开/关。保留当前 legacy 布局，通过各子功能能力对齐。禁止用一次 `mcpre_en` 写入代替整条路径的配置验证。

原始反汇编、参数映射与 U 盘参数快照存放在本地 `cloud-artifacts/48918901401/factory-di-whitebox/`。本轮未切播放、改寄存器或写入存储。

## 现版活动读回

同 USB boot `56d61374-b382-4dd7-a76b-ef8800e248c7`，在 HDMI 尚连接、1080p50 下取两段活动快照。直织和默认多场均读到 `0x170c=0x00020002`、`0x2028=0x22312857`，确认当前 CHAN2 bit17 为 1，EI 扩展 [31:30] 为 0。两侧 `0x2f95–0x2f97` 均为 0。POST 低位分别为 `0x1142` 和 `0x117d`，混合分别为 `0x01d00000` 和 `0x81f00000`。这是两种模式共有的原厂差异，不能据此认定黑屏因果。原始快照保存在 `factory-di-whitebox/current-di-active-registers.log`。采集尾段的 Kodi 异步通知触发脚本报错，但活动快照均已返回，另行确认播放器空闲、`debug_blend_mode=-1`。

## CHAN2 bit17 单变量候选

在已验证的 48918901401 二进制上复用开流期 FIFO 试验的调用位置和空闲检查。只调整一次调用和文本段末尾原为零的 204 字节。生成 `e900-Image-48918901401-chan2-runtime`，SHA-256 `530bf04918dce4b3ac7ded89a1ac58b5b5ec13fe275d0f4da62cb0a18d0ea137`。默认 `pldn_ctrl_rflsh=1` 不访问 DI 寄存器。专用测试值 2 只清 `0x170c[17]`，3 在下一次安全开流写回原 bit17。保持 MC、pulldown 和写回关闭，要求 GXLX2 legacy、1080i、PRE/POST 空闲。实现调用原内核的 `DI_Wr_reg_bits(0x170c, value, 17, 1)`，其余位保持。新的云构建 49007274110 包含 0090 和 VDIN，但未加 CHAN2 处理，故不混用其 Image/SYSTEM。

先在无 HDMI 时尝试三组活动读回，验证原值、处理、回退，并核对混合、FIFO、仲裁和 EI 始终为原值。该阶段不判断画面。实机像素验证需先取得 HDMI HPD/ready 和 1080p50 校准，脚本随后在同 boot 用直织、默认多场、bit17 清零的默认多场三段 ENCP 回采。准备文件和脚本在 `cloud-artifacts/48918901401/`，USB 的原内核备份可按既有恢复流程回退。

已部署候选至 USB，软重启 boot `77d5b6f9-2446-4a9b-b962-3eeaa8a27eee`，核实 USB 两分区与内核哈希。无 HDMI 时 HPD=0、ready=0，Kodi 在显示等待超时后正常启动。测试片发出打开请求，8 秒内未达到 H.264 + 默认 DI 多场活动门槛，未打开 CHAN2 处理，不能形成读回或像素结论。已核对播放器空闲、试验参数 1（原行为）、VDIN 仍未启用。保留候选和原内核备份，接回 HDMI 后可沿用这一 boot 做有屏三段对照。eMMC 未写入。

## CHAN2 实机结果

接回 HDMI 后沿用 boot `77d5b6f9-2446-4a9b-b962-3eeaa8a27eee`，经 `192.168.31.102` 运行同一 1080i50 长片、1080p50 12-bit YUV444 SDR 三段对照。直织 ENCP 两帧为有效运动彩条（完成代次 35、605）。默认多场两帧全黑（1703、2207），清 CHAN2 bit17 后两帧仍全黑（3205、3718）。处理组抓帧前后均读到 `0x170c=0x00000002`，默认组为 `0x00020002`。两组保持 `DI_POST_CTRL` 低位 0x117d、混合 0x81f00000、FIFO 0xc0、仲裁低位 0x0f0f、`0x2028=0x22312857`，MC 向量读窗 `0x2f95–0x2f97` 仍为 0。三组捕获无 RDMA 溢出，两个多场组 VADJ1 输入候选均 0/16。

按场序对比的八个 NR 局部样本全部相同，八个 MTN 局部样本中后六个相同，处理组前两个从非零变全零。本采样只有局部字节，未做逐帧原子对齐，无法仅凭此认定运动图值的变化由 CHAN2 位单独造成。实机排除按原厂设置单改 CHAN2 bit17 足以恢复彩条。原始包 `cloud-artifacts/48918901401/e900-di-1797138787949170887.tar.gz`，索引 `binary-runtime-chan2-result.json`。本轮只通过 ENCP 回环判断像素，无电视目视结论。后续保持 CHAN2 现版默认，继续按已核实的原厂配置差异做独立验证。

取回证据后恢复并读回原 U 盘 Image，重启 boot `1c6ce6d9-9937-43a6-a5b2-282fc0e4480c`，确认仍从 U 盘启动且 Kodi RPC 正常。eMMC 未写入。

## 原厂 POST hold 17 实机对照

同一原版 48918901401 USB boot `1c6ce6d9-9937-43a6-a5b2-282fc0e4480c`，使用现有 `post_hold_line` 参数，无二进制修改。以相同 1080i50 长片和同一 VDIN 回环，顺序采直织、默认多场 hold 8、默认多场 hold 17。处理组初始提交、稳态提交及两次活动读回均确认 `DI_POST_CTRL[21:16]=17`，活动值为 `0x2011117d / 0x0011117d`。抓帧前后 `DI_MTN_CTRL1=0x20002`、混合 (0x81f00000)、两路 FIFO、仲裁、EI 扩展与 MC 读窗保持原值，各提交窗口无溢出。

直织两张均为有效动态彩条，默认多场两张全黑。hold 17 的完成代次 3206、3715，像素哈希相同、RGB 范围 0–53，均未通过彩条判据，两组多场在 VADJ1 输入候选均 0/16。原厂的 17 行设置单独无法恢复视频。数据包 `cloud-artifacts/48918901401/e900-di-1797139058991978254.tar.gz`。结束退出测试播放，恢复 8，短时重播实读 `0x2008117d` 后退出并确认播放器空闲。未重启或写入 eMMC。

## EI DRT 原厂使能位对照

沿用 48918901401 经实机验证的开流入口，候选 SHA-256 `6eeea97f836642181616dee31d248a331c5c6ecf7c1a71b3ee7204654ce49f26`。默认诊断开关为 1，开流按原行为。处理组在 GXLX2 legacy 隔行 1080、前后级空闲、MC、pulldown 和写回关闭时，通过原 DI 掩码写函数将 `0x2028[31:30]` 设为 3，预期将实读从 `0x22312857` 改成 `0xe2312857`。原厂与当前基本 EI 四寄存器保持现有设置，其余差异不同时修正。

首次 boot `3ca83818-fc97-4b39-928f-41fed10d55a0` 已复现直织双彩条和默认多场双黑帧。Kodi 在第三组 `Player.Open` 期间先发送 `Player.OnStop`，旧 RPC 解析器提前退出，处理组没有有效结论。原包 `e900-di-1797139511396959016.tar.gz` 已保存。修正采集器以接收指定请求 ID 的回复，并验证通知和跨分片 UTF-8 的处理。

复测 boot `5a72c6ea-a055-4722-9712-373cfd7f5c42`。同一 1080i50 长片、1080p50 12-bit YUV444 SDR 和同一 VDIN 会话，直织双帧为运动彩条（完成代次 35、623），默认多场两帧全黑（1683、2189），EI 扩展对齐原厂后仍全黑（3175、3674）。处理组 ENCP 抓帧前后都读到 `0xe2312857`，同批的 POST、混合、CHAN2、仲裁、FIFO 和 MC 读窗核对通过，初始和稳态 RDMA 无溢出。两组多场的 VADJ1 输入候选均 0/16。排除单独对齐这两个 EI 扩展位可以恢复该样片。原始包 `cloud-artifacts/48918901401/e900-di-1797139695120014415.tar.gz` 和索引 `binary-runtime-ei-retry-result.json`。

原厂对照下一项转向 MC/NR 缓冲与实际向量读写。当前 `di_probe()` 先用默认开启的 `mcpre_en` 调 `di_hw_init()`，随后 `set_di_flag()` 将 E900 的播放期 MC 关闭。当前日志里的 `madi=1 mcdi=1` 是 pre 软件请求状态，不能代替 `mcpre_en` 或实际向量写入。下一项先核对 8-bit/10-bit 各自的 NR、MTN、CNT、MV 和 MCINFO 分配、完成位及 Canvas 上下界，再准备单独的 MC 对照，避免仅切运行时开关。

已恢复原 U 盘内核并读回原哈希。重启 boot `0e4ad202-7296-43f6-81d7-010fe5f6f8e2`，两分区仍挂载自 U 盘，Kodi RPC 正常。eMMC 未写入。

## MC 白盒核对：分配、向量写入、完成与 post 消费

以同一原机镜像为准。用 `llvm-objdump -d --no-show-raw-insn --start-address=0xffffffc00173c000 --stop-address=0xffffffc00174f500 factory-kernel.elf` 可重现下面的跳转与写位。CoreELEC 对照取已应用 E900 补丁的 `drivers/amlogic/media/deinterlace/` 驱动。

| 边界 | 已核实行为 | 下一次现场应取得的证据 |
| --- | --- | --- |
| 分配和格式 | `di_init_buf()` 在首次分配前按 `mc_mem_alloc` 计算容量。每场依次为 NR、MTN、CNT、MV、MCINFO，末尾按页对齐。当前 GXLX2 不分配后两段。旧缓冲有保留路径，分配器还会跳过已有 `pages` 的空闲槽。运行时仅改 `mcpre_en` 会进入 `config_mcvec_canvas_idx()` 等函数，地址仍可能为零。 | 核实实际 CMA 类型、每槽分配长度、各平面地址与大小，新启动后再开流。地址为零、平面越界或旧槽混用时必须在打开 MC 写口前退出。 |
| pre 写向量与信息 | 原机 `pre_de_process` 在 `…74a69c–…74a7cc` 按 MC 开关和路径条件调用 `enable_mc_di_pre()`。原机 `…74da30–…74db3c` 与当前 legacy 函数使用相同的三个 Canvas 端口和控制常数，MV 写为 `0x2f92–94/0x2f65`，MCINFO 写为 `0x2f98–9a/0x2f67`，MCINFO 读为 `0x2f9b–9d/0x2f68`。控制常数分别为 `0x40311000`、`0x40421000`、`0x00420200`，另加 Canvas 与 urgency。当前函数还在前面写 `0x170c[13:12]`、`0x2f04` 和 `0x2f03[1:0]`。原机写口函数无这三笔，归属调用者或其它写者的值仍需核实。 | 记录 pre 启动前真实提交的 Canvas/范围、MC 使能和对应场序号。现有 `madi/mcdi` 软件请求和 NR/MTN 完成位不足以证明向量已写。 |
| pre IRQ 更新 | 原机 `de_irq` 在 `…742968–…742980` 明确接受 `0x26` 或 `0x2a`，连续场数 >3 时在 `…7429d4` 调用 `mc_pre_mv_irq()`。CoreELEC 对应条件仅为 `(GXLX && field_count >= 4) || TXHD`，GXLX2 跳过这一步，即使运行时打开 MC。该函数还会用统计结果更新 `0x2f60` 等 MC 控制，不能当作纯日志。 | 对同一完成场记录是否进入该函数及控制提交；至少覆盖前 3 场和第 4 场以后。目标是将“未配置向量写口”与“完成后没更新 MC 控制”区分开。 |
| post 读向量及混合 | 两边使用 `0x2f95–97/0x2f66`。CoreELEC 的多场模式从 `di_buf_dup_p[2]` 取 MV Canvas。原机 `enable_mc_di_post` 从 `…74dc9c` 起为 0x2a 写 `0x2f70[10]`、`[17]` 和 `[19:18]=3`。当前 legacy 的能力 ID 为 0x21，同一个函数走 `[9]`，跳过这三处。普通换场和方向/标志函数仍会写此控制寄存器，应分别对照首场和稳态的最后写入者。 | 以同一完成场的槽号确认 post MV Canvas 和读范围，并在 ENCP 抓帧窗口读回 `0x2f70`。寄存器吻合只证明配置被提交，不能替代向量内容或画面。 |

以当前 1920×1080 隔行、32 字节对齐、544 行 Canvas 计算，8-bit NR 每槽 2,088,960 B，packed 10-bit 为 2,611,200 B。MTN、CNT 各 522,240 B，MV 为 417,792 B（768 B/行），MCINFO 为 1,088 B。4 KiB 对齐后，8-bit 无 MC 为 `0x2fd000`/槽，8-bit 有 MC 为 `0x364000`/槽，packed 10-bit 有 MC 为 `0x3e3000`/槽。最后一种十槽需要 40,755,200 B（约 38.87 MiB），这是字段缓冲计算值，实际分配余量及分配器路径仍需核实。

用当前源码原样提取 `enable_mc_di_post()` 编译为主机 C99 对照，以相同的 MIF 参数记录 `0x2f70` 的实际写掩码。0x21 为 `0x0721f`，将比较 ID 改为 0x2a 则为 `0xe7c1f`，但原机汇编的这个函数为 `0xe741f`。多出的 `0x800` 是 bit11。四笔向量读口写入两路均有。由此确认不能通过全局放宽 DI CPU ID 恢复原厂 MC 行为。主机试验只覆盖此函数的写意图。

下轮最小有效对照是 **8-bit 固定、从启动时完整建立 MC 路径**，使新分配、IRQ 更新、首场与稳态 post 位写在同一次试验中均可验证；packed 10-bit 留作后续独立变量。先在同一 USB 镜像取得关闭组双运动彩条的直织参考及默认多场双黑，开组的完整向量链、两张新鲜 ENCP 回采和现场画面同时满足，才可判断 MC 是否恢复多场。关闭组若不复现，保留快照并停止。历史快照 `e900-di-1797090508717921107.tar.gz` 中关闭组即未达到预定黑屏判据，比较器在处理组前已退出。另一份因 USB 空间不足未自动归档的 `e900-di-1709054791334901263.tar.gz` 已保存在本地 cloud-artifacts 目录，内有成对结果。两份均属于此前运行。本次仅做白盒与主机对照。

## 0091：同一 U 盘镜像的 MC 三组对照

`0091-gxlx2-di-motion-compensation-trial.patch` 默认 mode 0，既有播放策略保持原样。启动参数 `di.e900_di_mc_trial=1` 启用 pre 写向量和 IRQ 更新，mode 2 额外允许 post 读通过校验的同场向量。两组保留相同 NR/MTN/CNT 读法、8-bit 打包和现有 DI 仲裁。实验组仅接受 ARM64 GXLX2 legacy、逐槽 CMA（`flag_cma=1`）、1920×1080 隔行和有效的非安全缓冲。每槽固定 4 MiB，跨扫描格式切换时页数保持一致；旧槽在回收前拒绝重用。pre 的首个 MCINFO 缓冲在分配时清零，post 等待第 4 场或以后的已接收 IRQ，并检查对应 MV 平面和 Canvas 范围。停止时禁用试验向量读口并回收该场。首次配置、稳态换场、reverse 写入三处按原厂汇编分别处理，禁止扩大整个 DI 的 CPU 代际判断。

完整镜像仅构建一次，选 `decoder / image`，勾选 **VDIN capture**，保持 `source_trace` 关闭。部署该次构建的整个 U 盘镜像。实验只换 U 盘上的 autoscript，保留同一份 Image、DTB、initramfs 和 SYSTEM。需要试验组时，从这次构建使用的 `e900-usb-image.src` 复制一份，在设置 `bootargs` 的引号内追加 ` di.e900_di_mc_trial=1` 或 ` di.e900_di_mc_trial=2`，用下面命令重打包。原 U 盘的 `aml_autoscript`、`s905_autoscript`、`cfgload` 先备份，试验时使用同一份新脚本，复原时三份一起恢复。自动化测试会检查实际挂载的 U 盘和驱动读回的 mode；若固件从其它脚本进入而忽略参数，直接停止。

```sh
mkimage -A arm -O linux -T script -C none -n 'E900 USB test' -d e900-mc-usb.src e900-mc-usb.scr
cat /sys/module/di/parameters/e900_di_mc_mode
python3 e900-di-compare.py /run/diag-1080i50-bff-h264.ts --mc-trial 0
```

每组使用新 boot，`--mc-trial` 分别填 0、1、2。锁定同一片源及 HDMI 1080p50 后先验证 mode 0。直织须有两张不同的运动彩条，默认多场须复现两张黑帧，否则停止。mode 1 检查 pre 向量端口实际启动、第四场起有 IRQ 更新，同时 post 未启用。mode 2 用 pre 序号和槽号匹配 post 请求，并要求活动的向量读口及混合使能读回。日志采样限频，缺匹配时保留原包并标记本轮不成立。post live 是配置前的顺序读回，不能作为同条 post 请求的即时读回。两个处理组的 ENCP 图像无论好坏都要保留。比较 0→1 可判断 pre 向量链是否影响故障，1→2 可进一步判断 post 使用向量是否改变画面。NR 10-bit 与厂商其它初始化差异留作独立变量；三组都黑时仍不能排除 MC 其它配套差异。

已通过 0090/0091 零模糊应用、DI 两份本地 ARM64 对象编译、CPU 分派台账和采集器回归。抽取真实 `enable_mc_di_post()` 验证首写掩码，mode 0/1 均为 `0x0721f`，mode 2 为与原厂一致的 `0xe741f`。完整内核镜像、真实向量数据及电视画面待测。

### 只编译内核的验证路径

也可用一次 `decoder / linux` 构建，勾选 VDIN capture、关闭 source_trace。从同一次成功构建取 raw ARM64 `Image`、`.config`、`Module.symvers`、`include/config/kernel.release` 和 DI 验证报告。先核对报表里的 Image 哈希及 MC、VDIN 标记，核对 U 盘当前 SYSTEM 与用于审核的 SYSTEM 哈希一致。构建只改 DI 内建驱动时，才评估保留现有 DTB、initramfs 和 SYSTEM。如果 VDIN 构建选项、DTB 或 initramfs 的依赖变化，改用匹配的整镜像。

在支持区分文件名大小写的目录提取旧 SYSTEM 中的 `usr/lib/kernel-overlays/base/lib/modules`，使用本次构建目录检查。

```sh
unsquashfs -d retained-modules SYSTEM usr/lib/kernel-overlays/base/lib/modules
python3 e900-port/scripts/check-usb-kernel-abi.py retained-modules /path/to/exported/build/linux-SOURCE
```

检查器逐个比对 vermagic、`module_layout` 与其余符号 CRC。内建提供者以新内核 `Module.symvers` 为准，模块提供者必须仍存在于相同旧 SYSTEM。通过只是复用旧 SYSTEM 的预检查。待通过后只替换 USB 的 `e900-Image`，先以 mode 0 确认 Kodi、网络、HDMI 和 VDIN，再切 mode 1 和 2。已验证的旧 Image 和三个 autoscript 保留用于恢复。

已从 48918901401 的原 USB 镜像提取 SYSTEM，SHA-256 为 `25bb6d04cee400a8136caced42c211dc1019b46bd39cda7c2192744e1d0962b9`。975 个模块的 vermagic 一致，合计 3,274 个内建符号依赖与 1,534 个保留模块符号依赖。用这些真实模块构造的测试符号表通过，将 `module_layout` CRC 改一位后，975 个模块均被拒绝。新内核的真实符号表须等本次构建导出。

### 49074745883 实机 mode 0

从 66487336b7 构建的 ARM64 Image SHA-256 为 `a131f6b97d1fc417ccce78f265f26df32b793bdfaf549b65274e0a67bec1e824`。用实际 `Module.symvers` 核对旧 SYSTEM 的 975 个模块全部通过。板级 DTB 一致，initramfs 去掉归档时间等元数据后仅 BusyBox 二进制有差异。沿用旧 U 盘 SYSTEM、DTB 和 initramfs，只替换 `/flash/e900-Image`，原内核留在 `/flash/e900-Image.pre-49074745883`。启动 a2e83cec-ae5e-4122-a9bd-fb0212cbf851，mode 0，Kodi 在线。eMMC 未写。

HDMI 已连接，播放固定在 1080p50 12-bit YUV444 SDR。首次采集在播放前因旧版 Loopback 不接受新参数退出，换整套同构建采集器后成功抓帧。直织完成代次 38、602 均为不同的运动彩条。默认多场完成代次 1661、2159 都无彩条。前一帧背景为黑，只有中心 loading 图案 307 个像素高于 RGB 3，范围为 x=307–333、y=167–193；后一帧 RGB 全零。两次启动采集均无溢出。原条件要求两张纯黑，脚本因此停止，mode 1/2 未进行。下次使用新 boot 保持 mode 0，待 loading 消失后再取两张稳态帧。

原始包 `cloud-artifacts/49074745883/e900-di-1797163692078125112.tar.gz`，同目录 `mc-mode0-result.json` 和 PNG。像素范围用原始 ENCP 数据经同一 YUV444 BT.601 解码复核。

mode 0 稳态复测 boot `e651c12c-ac4c-4322-a9f2-b82f58d32b59`。三组共用采集器在 HDMI 固定后给 GUI 4 秒稳定时间，保留原有追踪和严格双黑门槛。直织完成代次 236、832 为两张不同运动彩条，默认多场 2091、2597 的 RGB 均全零。HDMI 同为 1080p50 12-bit YUV444 SDR，首播与重播启动采集均无溢出。没有 MC 启用记录，允许进入处理组。原包 `cloud-artifacts/49074745883/e900-di-1797163947784459616.tar.gz`，索引 `mc-mode0-steady-result.json`。

### 49074745883 实机 mode 1

同一个 U 盘内核，boot `530cb7b4-e9cf-4a96-b328-15c0b8ad2d6b`，仅通过 U 盘脚本选 mode 1。同一 1080i50 样片和 HDMI 1080p50 12-bit YUV444 SDR，沿用 4 秒稳定窗口。逐场 CMA 实际分配布局为 4 MiB × 10，MV 417,792 B，MCINFO 1,088 B。默认多场的首个向量写口读回 `0x403110ce`，范围 `0x17f/0x21b`，MC 请求 `0x3`。第四场（pre=4、idx=4）IRQ 状态为 `0x012c00e3`，执行向量更新。默认组记录到 28 次有效 pre 提交、165 次 IRQ 更新，其中按输入序号和槽位匹配 25 次；无 post 向量请求和活动读口。起始和稳态 RDMA 提交均未溢出。

直织完成代次 236、802 是两个不同的运动彩条。默认多场完成代次 2041、2557 均全黑。因此单独启用这套 pre 向量路径未恢复画面。这里证明 MIF 有读回且 IRQ 更新已执行，没有读出 MV 像素来证明向量数据正确。原包 `cloud-artifacts/49074745883/e900-di-1797164116882583439.tar.gz`，索引 `mc-mode1-result.json`。

### 49074745883 实机 mode 2

同一 U 盘内核和样片，boot `b2771194-7254-462d-abfd-bbbcd535aee9`。HDMI 1080p50 12-bit YUV444 SDR，等待 4 秒后抓帧。直织完成代次 235、808 为运动彩条。默认多场完成代次 2077、2650 **均为有效彩条且 RGB 哈希不同**。mode 0 与 mode 1 的默认多场均为两张全黑图。各组保持 8-bit。mode 1/2 共用预缓冲及 pre 设置，区别是本组允许 post 读取同场向量并启用混合。因此已定位到试验中的 post MC 通路能恢复该样片的输出。整组验证覆盖多个控制写点，尚不能归因为一个寄存器位，也没有读取 MV 原始数据。

默认多场记录 50 个不同的 pre 序号/槽位与接受的 IRQ 更新匹配，49 次活动 post 读回的 `MCDI_MC_CRTL=0x00080581`，向量读范围为 `x=0x17f/y=0x21b`。例如 call 1758 的 MV Canvas 读回物理地址 `0x37afd000`、步长 768、544 行，均与软件配置一致。启动和稳态 RDMA 无溢出。原始包 `cloud-artifacts/49074745883/e900-di-1797164284979148075.tar.gz`，索引 `mc-mode2-result.json`。本轮留下 U 盘 mode 2 供电视目视复测，eMMC 未写。接下来用相同 1080i 彩条确认实际电视，再测直播、Stop/replay 和其它隔行规格，之后决定如何扩大当前仅限 1080i 的保护条件。

同一 mode 2 boot 再次从 Kodi 菜单开播上述 1080i50 样片。确认 H.264 和默认多场 policy 5 已进入，静音播放 25 秒，用户目视确认“彩条正常”。播放结束后已停止并恢复原音量。直播和其它隔行格式仍待验。

### mode 2 CCTV-1 高清直播

同一 boot `b2771194-7254-462d-abfd-bbbcd535aee9`，接入 IPTV 专口后以 `192.168.1.5` 访问。USB 的 PVR 列表接口未就绪，且不存在 `/storage/iptv/channels.m3u`，本轮直接播放已有 M3U 的 CCTV-1 高清组播地址。H.264 为 1920×1080，默认多场 policy 5，HDMI 从 1080p60 自动切为 1080p50，保持 12-bit YUV444 SDR。post MC 同场关联 8 个不同输入序号/槽位，向量读口活动读回 22 次，`0x2f70=0x00080581`。开流计数出现 19 个解码错误，片中帧计数从 384 增至 1777 时错误数仍为 19。测试已停止，原音量恢复，物理画面待用户确认。原始日志见 `cloud-artifacts/49074745883/mc-mode2-iptv-cctv1*.log`。

同 boot 停播后复播 CCTV-1 高清，用户目视确认电视画面看着正常。保持默认 DI 多场 policy 5，活动 post MC 仍读到 `0x00080581`，HDMI 稳态 1080p50。开流帧错误和硬件错误计数各到 24，之后帧计数从 316 增长至 2087，两项错误数均保持 24。此结果确认该频道的重播画面，开流错误及其它格式仍待验。原始日志 `cloud-artifacts/49074745883/mc-mode2-iptv-cctv1-repeat*.log`。

### CCTV-1 退出紫闪

用户报告第二次停播时电视下方约四分之一短暂显示纯紫，播放期间画面正常。boot `b2771194-7254-462d-abfd-bbbcd535aee9`。内核时间 852.646 s 进入 DI provider 注销并请求 VD1 关闭，852.698 s 禁用 DI 镜像、请求释放 CMA，H.264 随即停止。853.689 s 开始将 HDMI 从 1080p50 切回 1080p60，随后重设 OSD。两组事件相隔约 0.99 s，没有采到产生紫色的帧，暂不能定位到哪一组。源码核对 mode 2 的 MC 向量读口禁用在发出 CMA 释放请求之前，但此次日志没有这些寄存器的实际读回和提交世代。原始记录 `cloud-artifacts/49074745883/mc-mode2-iptv-stop-purple.log`。

下一轮保持相同 USB 内核、CCTV-1、mode 2 和默认 DI 多场。先用当前自动刷新率设置（Kodi `videoplayer.adjustrefreshrate=2`）做一次停播目视复现。对照优先让 Kodi 桌面与节目同为 1080p50，停播前后实读 HDMI mode、颜色深度和色彩格式，确认没有模式切换。若桌面不能设 1080p50，可临时关闭自动切换做固定 1080p60 对照，结束恢复旧设置。固定 60 的结果还包含播放刷新率变化，需要按此边界解释。仍紫闪时再分离 DI/VD1 关层与 OSD 返回，并抓停播边界的帧或实际提交；仅在切换组紫闪时，优先追 50→60 与 OSD reset。下一轮需用户看电视，两组均记录有无紫闪和相对停播时序。

固定 1080p60 对照仍用同一 boot、同一 CCTV-1 HD、USB mode 2 和默认 policy 5。临时将 `videoplayer.adjustrefreshrate` 由 2 改为 0。播放和停播后 3 秒均为 1080p60、12-bit YUV444 SDR，日志未出现 HDMI 模式重配或 OSD mode reset；活动 post MC 仍读到 `0x00080581`。1251.74 s 发出 Stop，1251.923 s 开始 DI 注销，1251.976 s 请求 CMA 释放。用户目视未见紫色，报告屏幕左侧约三分之一位置的底部有一个方块短闪。自动刷新率与音量均已恢复。原日志 `cloud-artifacts/49074745883/mc-mode2-iptv-stop-fixed60.log`。

这一轮确认固定 HDMI 模式时停播仍可能短闪；紫闪未复现。原组播放为 50 Hz，固定组播放为 60 Hz，紫闪差异还不能归因于 50→60 切换。下一现场对照应改为固定 1080p50，保持原组播放时的刷新率。现有 Loopback 要求抓帧前后解码仍活跃，不能直接用来判读停播后的帧；如需像素边界，应使用跨 Stop 的连续同代 ENCP 回采并以独立的屏幕观察核对时间，或先用高速录像记录方块相对关层与菜单恢复的时点。

### 停播先关视频层的源码对照（2026-12-16）

- 固定 Kodi 源码 `acc0fc66bc6af69c31a93c5d17e36900343263b7` 中，`CAMLCodec::CloseDecoder()` 先执行 `codec_close()`，后执行 `ShowMainVideo(false)`。后者通过 `/sys/class/video/disable_video` 发起异步关 VD1。关闭主视频层可保留 Kodi 菜单和 HDMI 链路。[固定 Kodi 源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDCodecs/Video/AMLCodec.cpp#L2164)。
- 内核已另有更早的关层。DI 先注销 provider，串行通知视频接收端。紫闪那轮记录 `black_out:1`，`video_vf_unreg_provider()` 随即同步清 GXLX2 legacy `VPP_MISC` 的 VD1 混合位并关闭 VD1 MIF/AFBC，约 52 ms 后 DI 才发 CMA 释放请求。现有 Stop 日志证明执行了这些分支。没有连续硬件回读证明旧 RDMA 提交是否重开读口或混合位，也没有抓到紫色帧。
- 下一次先固定桌面和直播均为 `1080p50`，保持同频道和同一 DI 配置。复现时对齐 VD1 混合位与 MIF 的硬件读回、VSYNC/RDMA 提交、DI 缓冲释放、Kodi 首帧和录像。如果看到关层晚于释放或被旧提交覆盖，再单独测试在关闭解码器前关 VD1 并核对关层生效。保持 OSD 与 HDMI 在线。该组测试与频道切换、Reset 和暂停分开。
- 此处的央视样本为 1080i50，每秒 25 帧、50 场。实测去隔行后 VD1 稳态约每秒提交 50 张。Kodi 的桌面 60 Hz 和播放 50 Hz 是两种 HDMI 输出模式。运营商盒子可采用固定的输出模式，官方盒子的实际模式需现场用电视信号信息确认。

### CCTV-1 偶发播放卡顿

用户报告播放过程中偶尔感觉卡顿。三次短播的开流期各见 19、24、12 个解码错误，前两次 1080p50 稳态的抽样窗口内错误数没有增加；既有数据是稀疏总量，不能排除短暂停顿。固定 1080p60 的停播对照也不能用来评估 50 Hz 节目的正常播放节奏。盒子已停回 1080p60 菜单，未另开播放。

下一轮以同一 CCTV-1 和 1080p50 稳态为准，连续采 DMC/解码错误计数、pre_di IRQ、post 调用、VD1 接收/显示/丢弃、eth0 收包与丢包增量，按单调时钟对齐用户看到的卡顿。可与同一模式下的本地 1080i50 彩条比较。若只有直播出现停顿，再看该组播流的 UDP/RTP 序号或 TS 连续性；eth0 累计总丢包不单独作为该节目丢包证据。只用现有计数器，保留 mode 2 和正常刷新率策略。

同 boot 再播 CCTV-1，HDMI 到 1080p50 后开始以 200 ms 间隔采样，共 321 点、64 秒，始终为 DI policy 5，未开启逐场 trace。用户目视未见卡顿。取 6 秒至 64 秒稳态，解码硬件错误与丢帧计数无增量，DI 中断和 post 调用每窗均有进展，VD1 `display_frame_count` 增 2891（约 50/s、每窗 9–11 次）。`drop_frame_count` 净增 11，是源码中接收减显示的差值，四次跳变的窗内显示计数都增 10，不能直接当成观测到的播放失速。eth0 累计丢包增 11，但与上述四次差值跳变不在同窗，并且不是节目流专属计数。本轮没有复现，不能据此排除其它时刻的偶发卡顿。原始包为 `cloud-artifacts/49074745883/mc-mode2-iptv-cadence-01.log`，试播已停，音量恢复。

### 默认启用已验证的 DI MC 路径

0091 的 E900V21C 板级默认值选择 mode 2，启动不再需要修改 autoscript。默认选择同时要求 ARM64、GXLX2 legacy、主 DT compatible `skyworth,e900v21c` 和原有 8-bit CMA 条件。保留实机验证过的逐场地址校验和 1920×1080 隔行多场条件。其它机器缺省不启用；原来的 `di.e900_di_mc_trial=0/1/2` 启动覆盖仍可用，`0` 回退，`1` 仅 pre，`2` 显式 pre+post。资格检查失败时实际 mode 读回为 0。

本次只修改启动选择，沿用验证过的 mode 2 分配、提交和停止路径。合格设备启动时会为 MC 预留 Canvas，符合当前布局的隔行播放仍使用 4 MiB/槽布局。主机执行 1,536 种板级默认、显式覆盖与缓冲配置组合。ARM64 的 DI 两份对象及既有 DI/IRQ/采集回归通过。新内核需要用原样 autoscript 启动并读到 mode 2，再验收 1080i 样片、直播和逐行播放。原 U 盘当前仍跑已经验证过的显式 mode 2。停播短闪和开流解码错误保留为独立事项。
