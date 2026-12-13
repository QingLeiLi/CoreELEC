# E900V21C 原厂 DI 多场白盒对照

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
