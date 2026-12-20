# E900V21C 当前待办

- [ ] **IPTV 节目单异步刷新（2026-12-19）**。Kodi 启动时先使用上次完整验证的本地 XMLTV 缓存，频道列表和自动播放不等待节目单网络请求。首次没有缓存时先进入直播，指南暂为空。后台下载到临时文件并验证下载完整性及 XMLTV 解析，成功后原子替换缓存并通知 PVR 刷新指南，保持当前直播。超时、截断、解析失败或中途退出时继续使用旧缓存，下次重试。验收覆盖有缓存、无缓存、源超时、损坏文件、成功替换和播放中刷新，并记录指南与直播各自可用的时间。[12-19 启动证据](VD1-VPP-CONVERGENCE.md#当前状态与下一项)。
  - **源码复核（IPTV Simple 21.11.0）**。启用回看或媒体时，`ConnectionEstablished → Epg::Init` 会同步取 XMLTV。即使已有缓存，`FileUtils::GetCachedFileContents` 仍会先查远端文件状态，远端时间戳为零时会再下载，且在 XML 解析前直接覆盖缓存。`GetEPGForChannel` 也能在持有 `m_mutex` 时重新触网。实现时要改启动和按频道取指南两个入口。让两条路径只读当前有效版本，网络 I/O 和解析均在后台，完整验证后再发布内存快照和磁盘缓存。复用已有 `TriggerEpgUpdate` 通知，不重载频道列表。按实例和来源隔离缓存，变更来源期间旧任务完成也不得覆盖新来源。优先用本地测试服务器注入慢响应、断流和坏 XML，测频道查询是否仍能即时完成。[固定插件源码](https://github.com/kodi-pvr/pvr.iptvsimple/blob/21.11.0-Omega/src/iptvsimple/Epg.cpp)
  - **后台刷新及镜像构建（2026-12-20）**。HTTP(S) XMLTV 的启动和按频道查询走本地快照。后台完整读取并验证 XML，再写入同目录临时文件，最后按实例及当前来源校验并原子替换，随后触发 Kodi 指南刷新。无缓存时先启动频道，失败时约两分钟重试，成功后约半小时刷新。启用缓存时按实例编号和来源地址校验。decoder/image 构建并预装源码生成的 ARM IPTV Simple 21.11.1.1，验证版本、入口库和镜像库存。主机通过固定 Kodi SDK 语法编译、XMLTV 和压缩完整性检查、缓存暂存替换与插件预装路径测试。包含节目单与 HDR 起播对照的 `c0ff41308e` 已成功生成 decoder/image 构建 50529545185。实机仍需验有缓存、无缓存、超时、截断、成功刷新和直播不中断。[构建产物](https://github.com/QingLeiLi/CoreELEC/actions/runs/50529545185#artifacts)

  - **U 盘实机首轮（50529545185）**。软重启 boot `883b5afa-2915-4421-bc72-058aa2579a09`，旧 XMLTV 缓存仍在。PVR 后台首次取指南在盒子旧日期下因 TLS 校验失败，日志确认保留缓存。约 0.60 秒后记录直播开始，1080p25 解码计数随后由 5539 增至 7295。ConnMan 在开机 46.386 秒校时。截至开机 184 秒未观察到后台成功发布，当时缓存大小和修改时间均未变化。稍后在北京 HDR 播放期间成功发布 2729 条，写入 528459 字节的 `xmltv.xml.cache-1.verified`，同一播放会话随后持续出帧。仍待验从新缓存启动、无缓存、源超时、坏 XML 和电视端切台观感。已补系统校时后重载本地快照并提前触发后台重试的源码，主机检查通过，待随新镜像实测。[实机记录](evidence/pvr-usb-50529545185-20261220.md)。

- [ ] **PVR 启动期 JSON-RPC 开频道崩溃（2026-12-20）**：Kodi HTTP 已可访问、PVR 仍初始化时，`Player.Open(channelid)` 可在 `CPVRChannelGroup::GetByChannelID` 处崩溃。12 MB 临时库及原库各发生一次，同栈。固定 Kodi 源码确认 PVR Manager 先卸载旧组，再加载数据，到最后才置 `STATE_STARTED`。容器已存在时仍可能拿不到电视或电台的全部频道组，原 `GetChannelById()` 直接解引用。decoder 的 `kodi/0003-pvr-channel-lookup-readiness.patch` 让 `Player.Open(channelid)` 在 PVR 启动完成前返回 `FailedToExecute`，共享查询对未初始化的电视／电台组均返回安全结果，保留电视优先命中规则。测试工具也改为等待 `PVR.GetProperties.available` 和当前进程频道列表。补丁对固定源码零 fuzz，提取实际 C++ 函数验证未就绪、电视或电台单独缺失及正常查找，模拟验证轮询和超时，构建缓存回归通过且只使 Kodi 失效。待 ARM 编译和设备验证。已撤掉临时库，systemd 恢复全屏视频。[现场记录](VD1-VPP-CONVERGENCE.md#当前状态与下一项)。

- [ ] **北京 4K HDR 组播起播丢包**。构建 50504106642 的补丁已在 ARM Kodi 直开同源 RTP 验证。端口后保留 `/?buffer_size=8388608`，配合暂时允许 8 MiB 请求，实际 socket 16 MiB 两轮零内核丢包，仍各有约 3.25 秒的 8 帧平台。真实 PVR 基线确认频道缓存项缺少缓冲参数。新版同源直连增大缓冲后四轮零丢包。起播开关实际命中的一轮仍有约 2 秒平台，已核对实时联合同步选钟。已加入默认关闭的真实 PVR 缓冲请求，ARM FFmpeg 回环已验证字典路径，待以新构建验证真实频道及连续切台，继续核对实时同步时钟和实际呈现。 0006 加了默认关闭的首次联合选钟对照，仅移除固定预留 1 秒，需单独做音画同步验收。 单指令 ARM 对照已在本地 RTP 证实，首次解码时间近似相同，超过 8 帧提前 1.014 秒。还需验证源码守卫、真实 PVR 和接屏音画。 已有本机同片零丢包、有效音视频 PTS、无需流重开的首次联合同步基线，可先在新构建上重复，再回真实 PVR。 已实验证明从带齐 VPS/SPS/PPS 的 IDR 附近接入，队首等待从约 3.8 秒降至约 2.1 秒，联合时钟几乎相同。后续分别验证源端接入和固定预留的收益。 0007 增加了针对探测已取得配置的实时 RTP 对照，主机验证通过，ARM 与实机待验。[同窗证据](VD1-VPP-CONVERGENCE.md#当前状态与下一项)。

- [ ] **验证北京卫视 4K HLG 帧回收（0094）**。USB 50529545185 已实测 HPD=0 的首播与 Stop/replay 直接归还分别 408、414 次，均连续越过 8 帧并恢复原设置。默认路径也越过 8 帧，这次无 HDMI 时 VSYNC 仍在运行。仍待无 VSYNC 的对照和接原电视后的默认路径复测同片及 CCTV-2。[样片和判据](VD1-VPP-CONVERGENCE.md#当前状态与下一项)。
- [ ] **验证 BL33 → Linux HDMI 接管（0093）**。12-20 实机已武装候选，YUV444 8 位和 Linux 自动 12 位不匹配而重设 VIC 31。U 盘脚本已准备仅加 `hdmitx=444,8bit` 的单变量对照，待接同一电视启动并验信号连续。另测无 HDMI 晚接和普通热插拔。[交接日志与判据](BOOT-CHAIN-20261203.md#已接管的-bl-输出为何仍会重新配置)。

- [x] **U 盘存储扩容（2026-12-17）**：先备份原始 32 MiB `/storage` 与盘头 4 MiB，再让 SDA2 从原起点在线增长到盘尾，ext4 完成扩容。现有 `/storage` 可用约 26.7 GiB。分区一和存储 UUID 保留，boot ID 与 Kodi 会话未变化。
- [ ] **当前 U 盘启动验收（2026-12-16 23:46 CST）**：netconsole 同一 boot `2cb94f78-961d-4454-811c-2cc81c707800` 确认 `sda1` 启动、`sda2` 已挂载，initramfs 切根 4.21 秒、Kodi 显示能力等待约 12 毫秒、首个 GUI EGL 提交 17.65 秒（从 Linux 启动计时）。用户确认进入首页。SSH 已恢复，运行 `21.3-Omega_devel_20261213131728`。完整冷启动耗时待核对。
- [ ] **本次启动的蓝牙／节目指南延迟（2026-12-16）**：同 boot 蓝牙芯片约 8.8 秒上电，183.34／188.43 秒两次 LE 完成状态 `2`，191.77 秒状态 `0`，194.02 秒联通遥控器注册 HID，晚于首个 GUI 帧约 176 秒。用户确认会先等一会儿再首次按键，精确时间和连接请求起点未知。[同遥控器历史对照](BLUETOOTH-REMOTE-20261203.md#2026-12-16-开机后的自然重连)。用户随后看到 Kodi「从客户端导入指南」（`#19004`，EPG 导入进度）；事后 Mac 请求 M3U 返回 HTTP 200。用户报告直播随后自动播放，约 373.01 秒内核启动 H.264 解码，晚于 HID 约 179 秒。SSH 补证 BlueZ 10.09 秒已启动，当前遥控器连接，传输统计 RX/TX 异常与短交付均为 0。Kodi 23:46:18 已加载 167 频道，EPG 两次缺失并在 23:49:03 XML 解析失败，PVR 23:49:04 才启动完并申请自动播放。后续 EPG 仍失败。蓝牙接续按首次按键对齐 HCI 广播和建链重试。
- [ ] **E900 大字桌面 1.1.0**：在已安装 1.1.0 的盒子验收「完整模式 → 极简模式」双向遥控切换、Jellyfin 海报和点播、返回首页后 IPTV 入口。重启后复核模式记忆。已在运行中的 U 盘用户目录安装 1.1.0，Kodi 数据库标记为启用，当前皮肤仍为 Estuary。待目视切换和重启后模式记忆。
- [ ] **DI 默认修复验收**：E900V21C 上用原样启动脚本核对 mode 2，验证 1080i 彩条、CCTV-1 直播和 Stop/Replay、逐行回归。
- [ ] **IPTV 稳态单帧重影（2026-12-17）**：电视录像 `IMG_7431.MOV` 已确认稳态直播画面约 1.27、2.33、2.50、3.53、4.50、4.73 秒有短暂重影，部分帧连固定台标和二维码都左右复制。原 MOV 与压缩版同位置可见，录像窗口未观察到 HDMI 模式重置日志。区分同源输出和电视端后，再用固定格式和 DI 活动提交／像素回采做同场对照。与启停闪色块分别跟进。
- [ ] **IPTV 开播／停播闪色块（2026-12-16）**：同台同 DI 设置，桌面和直播固定 `1080p50`，与自动切换作对照，分别记录黑屏、开播绿闪和停播局部色块。若固定刷新率仍闪，对齐录像与 VD1 混合及读口的硬件读回、RDMA 提交、DI/CMA 释放和 Kodi OSD 首帧。若确认关层晚于回收或被旧提交覆盖，再测试关闭解码器前关 VD1，保持 HDMI 链路和菜单持续输出。新路径尚未实施。[停播白盒记录](DI-FACTORY-WHITEBOX-20261213.md#停播先关视频层的源码对照2026-12-16)。

- [ ] **IPTV 稳态 4K 闪屏与切回 CCTV-2 半屏（2026-12-20，USB 50529545185）**：用户报告 4K 偶闪，切台 CPU 显示 102%，回 CCTV-2 的节目提示出现时偶见只有画面上半部分有内容，随后闪一下恢复。未对齐具体异常帧。已存的真实切台窗口维持 1080p50，Kodi 明确复用 HDMI 窗口。10:19:44.590 请求 1080p50 SDR renderer 配置，约 1 秒后超时，随后还报等渲染超时。10:19:46.106、.116、.120 依次是提示窗口初始化、创建 AML renderer、顶部叠层初始化。10:19:47.593 最终视频矩形是校准后 1840×1035，恢复后视频窗口读回高度 1035、裁切为零。内核先后经历 HEVC 和 H.264 实例切换，回到 H.264 时 DI 重新分配缓冲。现有证据未覆盖异常帧的 VD1 实际窗口与 DI 输出尺寸，不能将半屏归给提示条或将 CPU 峰值归给软解。下轮在同一屏、同一刷新率、同一路径做同频道提示单独开关和 4K→CCTV-2 各一轮，按单调时间同步采 Kodi 主线程／视频线程 CPU、renderer 配置回报、VD1 窗口与 DI 场/帧尺寸，记录用户复现时刻。4K 稳态只留短时低频采样，单独对齐闪屏时的 HPD/模式和出帧。保持日志等级、源和校准不变，若未复现则只记基线。白盒已对齐：切回 10:19:44.590 由解码线程申请视频配置，`CRenderManager::Configure(picture)` 在 `STATE_CONFIGURING` 等主线程 `FrameMove → Configure()` 发 `m_stateEvent`。等待于 45.591 超时，早于节目提示初始化 46.106。主线程到 46.116 才构造 AML renderer。已装 Estuary 的底栏采用 190/200 像素高的叠层和滑入动画，两个相关对话框未见直接设置视频窗口的动作。盒子已准备 `/tmp/e900-50529545185-display-window.py`，只读基准实跑保持 `axis=36 23 1875 1057`、`crop=0 0 0 0`、1080p50、HPD/ready=1。脚本可记录持续窗口变化和 250 ms 的线程占用样本，sysfs 读回不能替代硬件像素或捕获每一帧。原始基准：`cloud-artifacts/50529545185/display-window-baseline.jsonl`。 **同屏对照：** 单独弹 CCTV-2 节目提示，用户确认画面正常，视频窗口及 VPP 尺寸一致。真实 4K→CCTV-2 回切期间 HDMI 依旧 1080p50、HPD/ready=1，axis/crop 各次采样均不变。先注销并重建了一次 HEVC，随后又注销 HEVC 并打开 H.264。视频层读到关再开，两次样本相隔约 186 ms。H.264 已报 1920×1080，而 VPP 软件报告仍为上一个 3840×2160，两次几何变化的采样间隔约 1.5 秒；这和保留旧帧相容，尚未锁定半屏像素。此轮 renderer 配置立即完成，后续出现视频输出缓冲等待超时。进程 CPU 样本峰值约 157%，播放控制/解复用 `VideoPlayer` 单线程峰值约 101%，主界面线程峰值约 49%。已回 CCTV-2。用户确认本轮回切正常、未见半屏，异常出现在离开 CCTV-2 时的最后一帧停留。正向切台请求在单调 1320.900 秒，1321.005 秒内核走 `keep exit is di post`，报告 `keep_ret:2, black_out:0`。1322.620 秒后续注销才走 `keep exit is skip current`、`black_out:1`，两次注销间隔约 1.61 秒。可用内核源码的 `vf_keep_current_locked()` 对普通 DI 帧返回 2，`video_vf_unreg_provider()` 在该情况下保留 VD1；用户所见停留与此对应，但电视端持续时间未测。正向旧帧保留会让起播等待表现为定格，应和反向半屏、4K 稳态偶闪分开。 **正向白盒确认：** `PLAYER_OPENFILE → FlushBuffers → GENERAL_FLUSH → CAMLCodec::Reset` 在探测新流前冲刷并重置旧 codec。该 Reset 临时把 `blackout_policy` 设为 0，以保留最后一帧，并调用 `codec_reset`，这对应内核解绑并重建 H.264。实机 10:34:59.032 进入 Reset，10:34:59.155 开始 FFmpeg 探测，10:35:00.640 打开已识别的新视频轨道，相隔 1.485 秒。10:35:00.641 关闭旧 codec，.707 按 HEVC 打开新硬解。H.264 重建只是旧 codec Reset，未见新节目被识别为 H.264。保留旧帧决定过渡外观，等待主体在探测新流。若优化这段，应分别验证 PVR 切台时是否可避免重建即将关闭的旧 codec，以及能否缩短 HEVC 探测同时保留必要音视频配置。独立 FFmpeg 零丢包对照显示，500 ms 两轮都缺视频配置，跳过帧率检测没有稳定收益，12 MB 探测两轮都读齐但本身更久。下一项比较总起播和流重开次数，不将探测返回作为成功判据。[探测记录](VD1-VPP-CONVERGENCE.md#当前状态与下一项)。保留 seek、流内重同步和切台失败恢复路径。已加默认关闭的旧硬解提前关闭试验，待 ARM 与实机按同源开关对照验收。[试验判据](VD1-VPP-CONVERGENCE.md#当前状态与下一项)。原始记录同目录 `display-window-info.jsonl` 与 `display-window-switch.jsonl`。

- [ ] **显式无 HDMI 时缩短 Kodi 显示等待**。时钟实验发现无屏服务重启在显示能力等待卡约 61 秒。加入默认关闭的 RAM 标记试验，仅在 HPD/ready 均明确断开时缩短等待。实机独立脚本测得 2.04 秒。待新镜像完整启动对照及晚接 HDMI 验收。[证据](soc-gxlx2/A5-04-KODI-HOTPLUG.md#显式无-hdmi-启动试验)

- [ ] **热插拔与首次 Kodi 重启（2026-12-11）**：decoder 镜像监控已改为等待 HPD、ready 和可用模式连续稳定，再排队恢复一次。主机通过，待实机晚接。归档第一次 EGL 窗口创建仍曾报 EGL_BAD_ALLOC，需继续核对窗口与 fb0 生命周期及实际错误返回。[A5-04](soc-gxlx2/A5-04-KODI-HOTPLUG.md)。
- [ ] **整合版 IPTV 实机复测**：48551440081 已从 eMMC 启动。当前家庭 LAN 上两网卡均未收到 CCTV-1 组播，demux 超时。接 IPTV 专口并确认有包后再验 0067。[两项现场记录](evidence/firmware-48551440081-20261211/README.md)。
- [ ] **A12 汇总与验收**：首轮 83 项主机回归与部分实机复核完成，HEVC 后端关停负计数再现。其余按 [分项证据与条件](soc-gxlx2/A12-VALIDATION-20261213.md) 推进。
- [ ] **审查修复整合构建**：`052d9b40de` 含前批修复及 VADJ 表保护、白平衡 bank、LUT 空参数、Canvas 碎片搜索、RDMA staged 丢弃。用同一 decoder/image 验收，各观察项留原始证据。[回归顺序](VD1-VPP-CONVERGENCE.md)。
- [ ] **AML 出处校验**：`8cff443aaa` 已拒绝同 run 不同 commit，主机回归通过，完整线刷仍待验。[A11-03](soc-gxlx2/A11-03-UPDATE-AML.md)。
- [ ] **IPTV 镜像验收**：`8cff443aaa` 已修最终 hook 的入口库校验；正式预装版的干净首启、插件加载和导入后自动播放待验。[A11-02](soc-gxlx2/A11-02-FIRST-BOOT.md)。
- [ ] **GPU 错误路径**：decoder 镜像的用户库选择器已按 E900 compatible 直接匹配，并在缺库或无匹配时报告失败，主机通过。完整 SYSTEM 首启及 Utgard probe 错误回收仍待验。[A11-01](soc-gxlx2/A11-01-KODI-GPU.md)。
- [ ] **PM 余项**：timer=0 无包对照、WoWLAN 配套固件实测、带电关机原因与旧电视恢复。[A10-06](soc-gxlx2/A10-06-PM-WAKE.md)。
- [ ] **红外待验**：正式 SYSTEM 无用户覆盖的选表、带电关机/深睡实机原因和 RC5/RC6 扩展寄存器恢复边界。[A10-05](soc-gxlx2/A10-05-IR-WAKE.md)。
- [ ] **蓝牙待验**：正式镜像的同 bond 自然重连和实际 HID；0008 对失败 LE completion 的 handle 覆盖已修；多句柄归属及板级 drvdata 解绑仍待处理。[A10-04](soc-gxlx2/A10-04-BLUETOOTH.md)。
- [ ] **有线 PHY 待验**：如重现 reg12 告警，区分 MDIO 读失败、字段清零、复位及 WOL bank 恢复；关机唤醒仍需固件原因和 guard 对照。[A10-03](soc-gxlx2/A10-03-ETHERNET-PHY.md)。
- [ ] **SDIO / Wi-Fi 待验**：归档自动绑卡为 49.8MHz 普通高速。0054 修正后的真实 SDR25、无线0009 的新模块生命周期及热点断言仍各自待验。[A10-02](soc-gxlx2/A10-02-SDIO-WIFI.md)。
- [ ] **PSCI/BL31 唤醒证据**：保留已验 0x10000，分开核查关机与休眠、唤醒原因和端到端恢复。写入 suspend_reason 的返回值缺陷仅归档。[A9-05](soc-gxlx2/A9-05-PSCI-BL31-ABI.md)。
- [ ] **Canvas 分配与释放**：0071/0075 已修槽 0、重复释放记账与碎片搜索，待 ARM/实机；非并行低段重叠和 DI 多组失败回滚仍待。[A9-04](soc-gxlx2/A9-04-CANVAS-OWNERSHIP.md)。
- [ ] **RDMA 共享队列生命周期**：0069/0076 已修冲突槽和 clear 后 staged 重提，正在执行的 DMA 与解绑排空仍待。[A9-03](soc-gxlx2/A9-03-RDMA-MANAGER.md)。
- [ ] **媒体供电生命周期**：media/0007 修复 VDEC 零引用下溢，media/0008 修复 amstream 所有权，media/0009 修复 V4L2 初始化回滚，linux/0092 修复 VD 关电到期后不再重查。主机通过，ARM 和实机待验。底层 PM 上电失败的返回值与引用提交仍待修。[A9-02](soc-gxlx2/A9-02-MEDIA-POWER-RESET.md)。
- [ ] **媒体时钟错误传播**：media/0006 修复调频失败的返回值和缓存，主机通过，ARM 和实机待验。开钟失败仍加引用、lookup defer 与 dummy ENCI gate 名称不一致继续独立处理。[A9-01](soc-gxlx2/A9-01-MEDIA-CLOCKS.md)。
- [ ] **动态 HDR 信令与回退**：0070 已修 CUVA 延迟路径的未初始化 DRM；另核 HDR10+/CUVA 信令能力门控及退出清理，需真实动态格式和接收端。[A8-03](soc-gxlx2/A8-03-DYNAMIC-HDR.md)。
- [ ] **HDR 实机颜色与恢复**：同一 SDR sink 对照模式 0/2，再单列 HDR sink 的透传和重播。[A8-01](soc-gxlx2/A8-01-HDR10-HLG-DISPATCH.md)。
- [x] **HEVC 后端时钟分发**：media/0005 已收口注册、启停和调频。USB 构建 49114068739 的 720p SDR 首播和重播均正常归零，无后端负引用。4K HLG 单列验证。[A7-02](soc-gxlx2/A7-02-HEVC-CLOCK-SAO.md#49114068739-实机复验)。
- [ ] **H.264 MMU probe 失败清理**：MMU/BMMU 分配结果、DMA 映射、已取固件与早退路径待独立修正。普通 IPTV 归档未启用 MMU。
- [ ] **A5-02 OSD 现场验收**：解绑排空缺口与 blank 实机对照待查。[A5-02](soc-gxlx2/A5-02-OSD-LIFECYCLE.md)。
- [ ] **A4-07 矩阵/LUT 缓存恢复**：已补审调用条件、TXLX 重载和 OSD shadow→reset RDMA。0074 已修反向 EOTF 空参数和蓝通道检查；DVLL 恢复候选继续归档，硬件完成和实际播放关联待证。[补审](soc-gxlx2/A4-07-CACHE-RESTORE-REVIEW.md)。
- [ ] **可选矩阵 WB selector 待实机**：vpp_set_rgb_ogo选择bank3只写2位、初态bit10=1时得到7；0073 已合入，4608 组对照通过。默认route0不触发，起始高位实际可达性未证。WB初始化/使能不完整装载所有offset，缓存覆盖直接写的真实交错仍待证。
- [ ] **legacy PQ 过滤待实机**：skip_pq_ctrl_load错误保护VADJ2_Y.bit0、漏CTRL.bit2；VADJ1提前返回还漏共同mask。0072 已合入，12288 组主机对照通过；待 ARM 及外部 PQ 表实测。直接COLOR和PQ/VADJ开关优先级另待合同确认。
- [ ] **VADJ条件性输入/编译合同**：越界合成对比度会消耗latch且不重试，尚未证明默认合法源可触发；色度有符号解包依赖内核-fno-strict-overflow，普通C诊断不能当ARM黑屏根因。修改基础参数与旧offset交错、非默认RGB路线切换及跨编译器行为待单独审。
- [ ] **背景位宽硬件合同待验**：同boot固定模式关联1a07、1d93/94/95、VD1 GEN3、blend路由、DATA1落地和新鲜颜色像素；未有完整证据，不改eight2ten或强加GXL位深profile。0067仍先独立验收。
- [ ] **A3剩余边界**：PPS bit24物理语义、完整phase/系数与索引边界、3D/压缩双写组合及PM恢复未全审；125/205最佳值待有效流参数/吞吐证据。不能因三批白盒完成宣称整个A3硬件验收通过。
- [ ] **SR手工接口能力保护**：amvecm显式sr调试命令、外部PQ表可绕过视频sr_support；需单独设计边界/拒绝语义，非当前默认播放已证故障，不临时强制禁写所有SR命名寄存器。详见A3-01。

- [ ] **按能力审查计划逐批推进（2026-12-09）**：[A0–A12总表](soc-gxlx2/CPU-CAPABILITY-AUDIT-PLAN.md)。当前A1/0067待新image实测；可先白盒推进A2输出尺寸/路径，暂不混入新行为补丁。后续覆盖SR/PPS、色彩、OSD/HDMI、解码、HDR、基础设施、板级与用户态；不能以三组候选代表剩余全部范围。

- [ ] **CPU分支第二阶段白盒（2026-12-09）**：已刷新完整盘点，新增VPP公共输出尺寸/路径、SR关层绕过能力掩码、两套背景色位宽候选；DI余4判断同值、di_multi DT不匹配和OSD GXL设备数据已分流。无行为修改，不因本轮文档重构建；先实测0067，再按证据改下一批。[逐项清单/出处](soc-gxlx2/LEGACY-BRANCH-FOLLOWUP-20261209.md)。

- [ ] **构建验证DI IRQ修复0067（2026-12-09）**：bit31单次实测IRQ25→26、ready0→1；初始化与ACK已同步独立mode2，主机检查通过。下一decoder/image构建后默认bypass0，验首帧IRQ在超时前到达、持续ready/seq、Stop/replay及隔行画质。当前无设备操作，不把单IRQ阳性当完整修复。[计划/原始证据](DI-IRQ-ONEPULSE-20261206.md)。

- [ ] **DI IRQ bit31单次对照待实机（2026-12-06）**：已找到同系手册中断汇总语义，固定寄存器/单次写/不误清W1C及恢复脚本已备好并通过主机测试；当前未执行，不断言GXLX2必须该模式。等用户可观察最终恢复后试一次，仍保持CCTV-1临时旁路。[计划](DI-IRQ-ONEPULSE-20261206.md)。

- [ ] **DI完成中断修复（2026-12-06当前卡点）**：新构建首帧完成位0→3后无对应IRQ，默认DI仍黑；同版临时bypass1/CCTV-1用户确认画面正常，暂保留供观看。重启默认0会恢复原DI路径，未持久化旁路；不将旁路阳性标记为DI修复。下一核对中断输出/投递，勿先改HDMI。[详情](evidence/firmware-47465732933-20261206/DI-BLACK.md)。

- [ ] **新DI默认实机验收（2026-12-06最新）**：run47465732933/1a68a65117已部署并启动，DI legacy=Y、actual2a/policy21、bypass0；开机已自动播CCTV-4欧洲高清。中文/字体/校准/181频道保留。用户已确认仍黑；DI首帧完成交接未恢复，固定8秒IRQ11不增/ready0/INTR012c0003。下一提前开诊断补首帧IRQ时序，当前日志已关，详见部署目录DI-BLACK.md；下方12-05“待部署”属此前状态。[部署](evidence/firmware-47465732933-20261206/README.md)。

- [ ] **固件中文/IPTV默认预装验收（2026-12-05）**：中文/Arial/上海/12h首启默认原已落地；现补入官方CoreELEC21.3 ARM32 IPTV Simple及三个必需依赖离线包，同一最终镜像入口登记并校验，保留已有配置/过扫描。实机已恢复中文并导入181频道；不内置个人频道/令牌。待新image构建及干净首启确认插件已安装/启用；现机手动安装不替代新固件验收。[来源与策略](../vendor/kodi/README.md)。

- [ ] **无 HDMI 启动后接线全黑：修复 Kodi 显示初始化/热插拔恢复（2026-12-05）**：本轮内核1080p60、HPD/ready正常，但Kodi报告1280×720@0Hz，日志分辨率探测失败及字体加载失败，应用截图全黑；退出屏保、重载皮肤均无效。保持HDMI插入，仅 `systemctl restart kodi` 后恢复1920×1080@60、截图菜单及电视画面正常，用户确认。**临时恢复可用，源码尚未修复**。A5-04 已恢复两次进程启动、EDID变化及模式探测时序，待验证稳定能力列表后的一次恢复或运行时重建；修复后验证接线开机、无HDMI启动后接入、正常拔插，不能用单次重启恢复代替验收。[完整证据](evidence/hdmi-late-connect-20261205/README.md)。

- [ ] **IPTV-Sniffer-Web原版迁移离线通过（2026-12-05）**：固定4e03739c，原生预检/归档/解析/store/导出直接取得181频道，与独立dpkt结果ID+地址完全一致；137时移标志/65回看字段不是回放验收。原版无本样本get_playurl.jsp专用resolver，UIOS session为空，回看/自动刷新保持关闭。已准备原生实例数据及Kodi静态产物，无联网/盒子操作，完整Web后台未启动。下一仅补lookback取链薄适配，ContentID取节目code、响应为数组/Result字符串0；[详细步骤](../tools/iptv-kodi-bridge/SNIFFER-WEB-MIGRATION.md)。

- [ ] **IPTV离线导出工具已交付（2026-12-05）**：复用dpkt解析原盒抓包，实际生成181频道M3U、206条/两个频道XMLTV；7项回归通过，附源码/离线依赖包及Kodi导入包。未部署Kodi/未网络刷新，回看/影视搜索未验，不导出过期catchup签名；本轮无盒子操作/固件改动。[产物及下一步](IPTV-KODI-EXPORT-20261205.md)。  后续：Kodi导入与实播、专网EPG补全、独立回看适配。

- [x] **构建期间只读白盒已归档（2026-12-05）**：建立[SoC兼容性档案](soc-gxlx2/README.md)与[VPP三项详解](soc-gxlx2/VPP-MIF-PPS-NOTES.md)。找回formatter bit29清除仍黑的历史阴性，不重做；PPS last_line_fix为bit24，默认GXLX2 dummy由延迟完成函数step4直接写，修改旧初始化分支不影响该默认路径。本轮只有文档/来源索引，无新行为补丁或设备操作；正在构建的cd41cd4757不需因文档重构建，先等默认DI验证。

- [ ] **CPU分发第一阶段收口（2026-12-05）**：0066集中55处现有VPP/CSC例外，DI内部及video侧两处post写者共享能力查询/回退；完整内核43,830及媒体203个C/头文件盘点完成，200个文件3116行关键词命中是待审清单，非缺陷计数。真实谓词/DI消费者及整套补丁检查通过，新增前置CPU分发门禁；ARM/实机待验。按用户要求分小阶段，下一只审VPP的格式器/PPS/dummy，不全局伪装CPU或扩改解码。[审计、边界与分阶段待办](CPU-DISPATCH-AUDIT-20261205.md)。

- [ ] IPTV业务接入：IPTV Simple及三个CoreELEC ARM依赖已离线装好/启用且PVR加载；普通Kodi仓库切阿里云、真实索引刷新成功，源码镜像配置已落地。Wi-Fi管理102/IPTV口DHCP1.5已通，三路组播收到；CCTV14首次绿闪黑屏，采样连续/电脑画面正常而DI pre持续超时，DI白盒已定位pre无完成/IRQ0，ARB/HOLD/MTN与G12/G12B误分支吻合，旁路单轮视频可见/持续解码已通过但中央细节和电流声未通过，已Stop并恢复旁路0；换台CCTV1同临时旁路下用户确认画面/声音正常，收尾Stop及恢复0已确认，默认DI未验；0065 DI策略源码/开关/三阶段快照和主机检查已完成，待decoder/image构建后默认DI首播/重播、IRQ/ready及音画验收；详见[修复方案](DI-LEGACY-REPAIR-20261205.md)；M3U/EPG未配。[播放证据](evidence/iptv-first-20261205/README.md)。[记录](evidence/addon-mirror-20261205/README.md)。

- [ ] **Wi-Fi W1 / 热点关闭残留AP**：ConnMan只撤网桥、未结束AP；源码connman/0001已补异步Disconnect/超时/取消/扫描隔离，host通过，待ARM镜像/真实AP→STA回归。
- [ ] **Wi-Fi W2 / SDIO卸载悬挂注册**：AML保卡早返回被exit复用；源码wireless/0009已分离最终注销与普通保卡，host复现旧缺陷并通过新清理顺序，待新模块实测。旧模块禁止热重载。
- [ ] **Wi-Fi W3/W4 / RF固件断言及故障转储DMA警告**：根因仍未完全确认，不能用W1/W2修复候选替代验收。家庭Wi-Fi关联/IP亦待用户连接后确认。[完整修复/验收计划](evidence/wifi-ap-recovery-20261205/SOURCE-FIXES.md)。

- [ ] 首次初始化向导中文：已定位固定列表漏项，源码0002/真实回调测试通过，首次默认中文/Arial字体/上海时区/12h已落地且保留既有偏好，待新镜像首启验收；现机Arial解决中文方块、用户已确认恢复，zh_cn与Shanghai已设置。[记录](evidence/wizard-chinese-20261205/README.md)。

- [ ] 关机WOL：本轮无包61.55秒+Magic后新boot已观察，但0064 PHY保留guard被拒绝；白盒已发现正常先close清PHY与晚guard要求冲突、legacy原关机未必关闭analog；新增拒绝字段待下一构建确认，补独立ETH原因和重复对照；供电轨/功耗未测、画面待确认。[证据](evidence/poweroff-control-20261205/README.md)。

- [ ] **关机WOL受控复验（12-05最新）**：用户遥控关机后，一轮Magic5包随后新boot24903584/服务上线，pstore前次Powerdown，实读BL与234935匹配。无发前基线/无包负对照/独立ETH原因，画面待回复，不能勾验收；启动后参数N不反推关机前值。下一需要用户方便时再采明确关机前状态/静默窗/发包与新boot关联。[证据](evidence/manual-power-wake-20261205/README.md)。

- [ ] **首次线刷env失败的修正版验收**：230237 实机 env 初始化失败，233610 DDR 后状态切换失败，均已停用。保留原 LZ4C 布局的 234935 摘要及离线回读通过，Windows/完整烧录/MPT/干净启动待验。[详情](evidence/aml-env-fix-20261204/README.md)。

- [ ] **新完整AML线刷验收**：47279070941/6d778配实验关机WOL BL已由原builder无参数入口整合，容器/组件往返通过；最新离线候选在 Downloads/E900V21C-CoreELEC-AML-47279070941-20261204-234935，恢复安卓原包同目录独立保留。用户自行Windows导入/全刷，核对干净启动/网络/MPT与BL，再开启内核参数验证关机WOL；尚未标正式通过。[详情](evidence/aml-poweroff-47279070941-20261204/README.md)。

**最新运行基准（12-04晚）**：已部署成功run47279070941/6d778b770a，版本20261204061256，新boot59132d27；eMMC内部系统。源码ATT策略1、0062默认Y已加载，0064关机WOL参数N，实验BL未部署；Kodi Home/RPC与服务正常，无HDMI。此条覆盖旧61df运行基准；遥控实物输入/新镜像PM仍待验。[部署记录](evidence/firmware-47279070941-20261204/README.md)。

- [ ] **关机WOL实验实现已完成，待ARM/实机**：0064默认off保留PHY，独立`--poweroff-wol-experimental`给BL关机mask加ETH9；实际C/Thumb与封装/缓存回归通过。未部署、未改DDR，不能作为已验证功能。先配套构建、普通回归、恢复就绪后验证静默关机不自启，再Magic→新boot和原因；关机服务先down网口导致guard拒绝也需实测。[顺序/产物/停止条件](POWEROFF-WOL-IMPLEMENTATION-20261204.md)。

- [ ] **真正关机 WOL / DDR 供电核对（12-04只读）**：借用BL原关机mask为`0xd4`，当前补丁仅给休眠增加Ethernet bit9；内核PHY shutdown亦无休眠保留分支。BL30/301使用SRAM，不依赖外部DDR运行，但本板关机是否切断DDR电源尚无证据。先核对BL31/板级供电，再决定是否适配；不以拔电试验判WOL失败。[核对结果](POWEROFF-WOL-20261204.md)。

更新：2026-12-03。执行入口仍为[当前结果台账](VD1-VPP-CONVERGENCE.md)。以下最新状态覆盖后面的历史待办；历史构建号、授权范围和未勾选项不代表当前实机状态。需要用户物理协助时先等回复。

## 当前基准（2026-12-03，休眠恢复测试后）

运行于 **eMMC**：云构建 `47076789435`，源码 `61df00bf99`，boot `ab350b4b-40ca-43ef-8585-be510dce41d7`。eMMC为V3、8-bit DDR52、1.8V、目标50MHz/实际49.8MHz。旧f718/临时25MHz、等待U盘、待构建0063均不再是当前状态。

用户授权直接内部升级并接受异常后回家救援。BL、MPT、ENV未改，USB救援优先不变；当前配套备份`/storage/e900-validation-47076789435/backup`，FAT回退组`.e900-prev470767-*`。盒子当前双网在线、服务active，HPD0；下一步不自动重启/休眠或盲调时序。

## 已完成

- [x] **原厂eMMC合同落地并实际部署**：原机旧备份DTB/内核反汇编证明V3；专用GXLX2 match、50MHz/8-bit DDR及内部/AML派生已统一。实际初始化controller3/chip2a，协商DDR52。寿命01/01、PRE_EOL01未预警，不因此宣称硬件完全健康。[来源](evidence/factory-mmc-20261203/README.md)、[实现](EMMC-FACTORY-ALIGNMENT-20261203.md)。
- [x] **新版本软启动和短读写**：2×32MiB O_DIRECT摘要匹配，约66MiB/s；1MiB文件fsync/direct回读一致，CRC/IO全0。Kodi/BT/ConnMan active，failed units0。[部署/回退/原始数据](evidence/firmware-47076789435-20261203/README.md)。
- [x] **真实休眠及有线唤醒一轮**：实际深睡18.965秒，原因10=ETH_PHY，早于timer；复位ret0，DDR/电压/频率/寄存器恢复一致，CRC/IO全0。恢复后2×32MiB约64MiB/s及1MiB fsync/direct回读通过。四CPU trace0丢失；timer0/tracernop已恢复。[实测](evidence/emmc-v3-resume-20261203/README.md)。
- [x] **Wi-Fi/蓝牙恢复本轮通过**：IRQ47 high类型重放ret0，BT ACK及Wi-Fi回调成功，BTfaultN；新启动和本次PM后双接口绑定网关各2/2。不能代替蓝牙遥控HID或无线唤醒验收。[本轮](evidence/emmc-v3-resume-20261203/README.md)。
- [x] **双网ARP和失链路由保护已落源码/镜像**：ARP代答A/B/A与失链路由抢回程已对照修复；当前双网普通通信/有线唤醒后通信通过。反向拔线接管仍未测。[ARP](evidence/todo-verification-20261203/README.md)、[路由](evidence/route-order-20261203/README.md)。
- [x] **WoWLAN失败阶段已分离**：旧版单轮无线Magic没有唤醒，原因7=timer；普通无线恢复成功，不能混算WoWLAN通过。[证据](evidence/wowlan-recheck-20261203/README.md)。
- [x] **WoWLAN两端候选及本地测试完成**：wireless0007默认off、板型/CPU限定；实验BL补GPIOX7/IRQ9/slot2/reason5，并修复触发/滤波清理。真实Thumb、非零初态9轮、事件竞态、有线回归、loader/receiver/task/封装通过。**run47465732933 已回读新模块能力，实验 BL 部署和 opt-in 实机验收待办。**[实现和验收](WOWLAN-ADAPTATION-20261203.md)。
- [x] **原生IR源文件清理已入新构建**：旧SYSTEM键表含转录/CR的缺陷已修，源/镜像测试通过；61df已部署。当前仍需验证用户覆盖撤掉后的默认选表和物理按键，不再要求为相同修复额外构建。[根因](evidence/network-ir-20261203/README.md)、[源文件清理](evidence/todo-verification-20261203/README.md)。
- [x] 中文包、hwdb预生成、NTP/上海时区此前已有运行验收；不代表当前无HDMI条件下已验证实际页面。[详细记录](evidence/todo-verification-20261203/README.md)。

## 剩余待办

- [x] **eMMC断电冷启动（单轮）**：12-04用户实际断电约10秒再上电、菜单正常；boot b5f8a45e，V3 DDR52/8bit/1.8V/49.8MHz，2×32MiB O_DIRECT约66MiB/s且与原基准匹配，1MiB文件fsync/direct回读通过、CRC/IO全0。保留原厂组合，不再盲调相位；长期使用观察另记。[实测](evidence/todo-onsite-20261204/emmc-cold-result.json)。
- [ ] **正常关机后自行启动**：用户未断电，poweroff后已出现新boot；pstore最终`reboot: Power down`，Linux关机分支已到达，下层返回运行的原因未定。独立于WOL/冷启验收；目前用正常halt后由用户断电，不能将前一次新boot算冷启通过。[现场记录](evidence/todo-onsite-20261204/README.md)。
- [ ] **WoWLAN配套构建/部署与实测**：新无线模块off基准→具备救援条件时配对实验BL和CP opt-in→过滤命令真实返回/CP输出→单次无线Magic/reason5→无包不自动醒及恢复通信。无人值守不写新的实验BL；当前只验证了有线WOL。
- [x] **当前eMMC冷启菜单与SDR播放/重播**：12-04用户确认H264/HEVC720p30首播和实际Stop/replay均正常流畅，最终停止菜单恢复；硬解设备已确认，已采样阶段drop/错误0。静音，未验自然EOF/音频/4K/HDR/长稳。[实测](evidence/todo-onsite-20261204/playback-result.json)。
- [ ] **屏保及旧电视休眠恢复**：默认0062=N真睡后旧TV黑屏；用户仅重启TV恢复参考，0062=Y/0061=N单变量真睡19.349秒、回调实际命中、eMMC/BT恢复、用户确认菜单正常，**单轮通过**。用户已明确要求启用，源码0062现默认true，原guard/运行时关闭保留；默认新镜像及连续复验待验，屏保另验。完整preoff原始日志下载被额度导致自动审批不可用拦住，尚在设备/run，先归档再重启。[结果](evidence/todo-onsite-20261204/wol-preoff/summary.json)。
- [ ] **原生IR默认路径**：核对新SYSTEM文件/加载规则，保留原兜底，撤掉字节一致的用户覆盖后验默认选表与实体按键。
- [ ] **蓝牙遥控最终适配**：首次组合临时策略真实四方向已通过；现已恢复GAP并撤54覆盖，默认GAP/8/99下加密/ReportMap/HID创建通过，用户确认操作正常，抓包64条HID通知/无断开。当前临时模块含MTU限制及0008生命周期修复，无其他隔离。ATT层源码已接入decoder，精确E900服务策略/构建前检查和缓存回归通过，ARM及替换实机未验；还需普通定向重连、持续稳定、移除改包的源实现和新镜像验证。[最新](evidence/bt-disconnect-binary-20261203/README.md)。
- [ ] **蓝牙已配对重连卡点**：原8/99软件断开后重连实测失败，type0/type1均收到，多数2秒Cancel，一次status0后即3e，未到加密/MTU。初连54/0保留bond时Features成功/Start Encryption接受，无完成事件，2.555秒后host主动断开；缓存分发字段正确，无提前MGMT Disconnect。补trace的同54/0新一轮却加密/ATT成功，remote8/99连接在，证明bond能复用；timeout回调早于成功连接，故障未重现、主动断开源未定。用户确认重连后菜单恢复，一次端到端通过；重复性与前轮加密等待中止根因仍待验，未持久化54/0初连策略。[现场证据](evidence/todo-onsite-20261204/README.md)。
- [x] **蓝牙返回键固化**：usageF3原映射STOP，已改BACK，用户确认有效；精确匹配型号的udev规则已加入decoder源码镜像覆盖及当前持久用户目录，实际触发规则128→158通过。新完整镜像启动仍待验。[修复全程](BLUETOOTH-REMOTE-FIX-20261204.md)。
- [ ] **蓝牙其他按键逐一验收**：**用户要求暂跳过，非当前卡点。** 已验证方向/菜单响应及返回；确认/OK、主页、菜单、播放暂停/快进退、音量/静音、数字/频道、彩色快捷、语音（以实物为准）尚未逐一确认。电源/唤醒单列，不能擅自关机测试；语音报告和语音采集识别分别验证。普通待机重连及新镜像持久化仍未通过。
- [x] **TF/SD当前内核识别与读写**：12-04实插2GB救援卡，4bit/49.8MHz，双分区自动挂载；2×16MiB直接读摘要一致，独立1MiB文件fsync/direct回读通过并删除。未改引导文件。[实测](evidence/todo-onsite-20261204/tf-validation.json)。
- [ ] **外置救援启动/优先级**：**用户本轮明确暂缓。** 本卡仍旧build295；本次读写不等于新BL下救援启动通过。单独验证外置优先及回到eMMC，冷启动前保存临时蓝牙基准；无线SDIO UHS另线验证。
- [x] **双网物理往返接管**：12-04拔有线后默认出口wlan0/.102、网关3/3/无线SSH和新TCP22通过；插回后恢复eth0/.11默认优先，双网各3/3、两地址新TCP22均通过，无配置修改。[实测](evidence/todo-onsite-20261204/network-handover.json)。
- [ ] **路由器列表核对（非卡点）**：按MAC核对IP显示；不能用列表未显示否定已测DHCP/双网通信。
- [ ] **启动分段与冷启动复测（录像已对齐，2026-12-17）**：本轮录像约 2.4 秒旧直播消失、8.4 秒 Android/720p60、30.8 秒转黑并切 1080p60、37.8 秒 CoreELEC、53.6 秒 Kodi 首页。同 boot Linux→GUI 为 23.905 秒，磁盘查找重试及日志恢复使检查为 6.33 秒。先核对干净启动，再单变量对齐引导 HDMI 分辨率。 [对照](BOOT-TIMING-20261203.md#2026-12-17-录像与内核对齐)
- [ ] **冷启动分段基线（2026-12-16）**：用户不在设备旁，实机采集待约。用户回家后，电视开机并接好 HDMI，从断电上电到 Kodi 菜单录像，记录全屏安卓、一排小安卓、CoreELEC 图和 Kodi 菜单各自出现的秒数。同一次启动取 boot ID、内核日志、启动计时 JSON 和 systemd 关键链。先核对显示能力等待和 initramfs 显示接管，再细分 BL33 外部介质扫描及 eMMC 读入。ROM、DDR、BL31 的独立计时待串口或固件标记。[流程与历史耗时](BOOT-TIMING-20261203.md#2026-12-16-冷启动耗时排查顺序)。
- [ ] **最终交付**：收敛对应源码、配套AML包和简短刷机说明，验证Windows完整线刷及同型号第二机；当前内部升级不是完整AML线刷验收。

外网DNS/刮削：按用户决定保留原配置，example.com UDP及TMDB HTTPS与Mac同现异常，不作为当前固件整体网络故障或主动修复项；有实际业务需要时再专项查。

下面保留上午及更早原始台账，**不作为当前版本/待构建状态**。

**12月3日10:24历史核对**：当前boot为`5d710320-4f74-47bc-80e5-2904df1b1b95`，实际eMMC685，Kodi/BT/ConnMan active，联通遥控paired但未连接；HDMI HPD=0。BT新RX修复/统计和中文源码尚未部署。完整功能状态、未验收项与文件保留位置统一见[当前状态与整理索引](../device-guides/E900V21C-GXLX2/00-当前状态与整理索引-20261203.md)。下面423及USB295/297条目是较早记录，不应再作为当前现场。

## 上午原始问题台账（历史，由下面新增的最新验证清单覆盖）

当前运行：eMMC上的68570169构建；冷启动boot `42370926-fbbc-4651-9785-0eb11f0e4551`。没有部署新无线0004/0005。本轮只记录状态，不新增测试、休眠、重启或刷写。

| 问题 | 已确定的事实 | 已做处理 | 下一步及验收边界 |
| --- | --- | --- | --- |
| **Wi-Fi / 蓝牙唤醒后失效** | BT fd09缺ACK→隔离，随后WiFi POWER_SAVE超时；恢复发送到SDIO写函数，其后缺IRQ/RX。正常GPIO IRQ触发位0、故障10001，同通道从高电平变下降沿 | wireless0004处理BT假成功/故障冻结；0005恢复IRQ原请求类型，已入decoder构建，提交 `d9594c36a6`；主机/补丁/缓存检查通过 | **待构建和部署**，先核对恢复触发位、物理SDIO返回/IRQ/RX/ACK，再验WiFi关联与实际通信、BT控制/配对；不能把候选当已修好。[证据](evidence/wcn-irq-polarity-20261203/README.md) |
| **eMMC读时序不稳定** | 冷启动有CMD18/-84 CRC重试、rx_phase0→1；唤醒后也有CRC，可恶化为大量读取失败并卡住Kodi停止/软重启 | 已归档日志，当前50MHz目标/实际49.8MHz、4bit；**未修改持久存储配置** | 当前O_DIRECT固定区域32MiB重复摘要一致、无新CRC；实际RXphase1（冷启0失败重试到1）。白盒发现卡resume忽略hw_reset返回，尚未证其为CRC根因。0060已入构建：检查复位错误并记录边界/首错配置，主机检查通过。稳定phase1下50/25MHz各32MiB无新错、已恢复50MHz，未证降频修复；下一新构建真实PM日志定位；对照冷启动及恢复后只读一致性/错误计数。尚未证明芯片物理损坏，不能限定为只在resume发生。[冷启动与失败现场](evidence/wcn-irq-polarity-20261203/README.md) |
| **旧电视恢复后锁黑** | 盒子仍运行，单独断电重启电视可恢复；用户12-03重新要求兼容，8bit对照仍失败 | 与WOL/射频问题分开；未新改HDMI寄存器 | 本地原生PHY预关闭后legacy恢复一次正常（用户确认），无预关闭8bit仍黑；当前菜单正常。预关闭早于整个handler/AVMUTE，非仅PLL因果；0061时点不同仍未验；0062已新增整个legacy组前的独立开关，默认off，主机实际调度检查通过、待decoder+image构建/连续恢复及真实WOL。[验收计划](HDMI-PHY-PREOFF-20261203.md)。manual sticky须重启盒子后才能完整PM。[当前现场](evidence/idle-black-20261202/README.md) |
| **失效无线路由拖累有线ping/SSH** | 同boot A/B/A：失链wlan0直连路由抢有线回包；开保护恢复、关保护再次失败；MAC不变，无MAC冲突证据 | eth0/wlan0 `ignore_routes_with_linkdown=1`，已持久化并入镜像；`ec7ef172b7` / `706d292450` | **一轮真实WOL已通过有线ping3/3+实际SSH**，无线失链但路由dead不再劫持回包。反向有线断线→无线接管仍未实测；不等于修了射频。[A/B/A](evidence/route-order-20261203/README.md) |
| **原厂红外映射未进入SYSTEM** | 源码早有备份提取B3键表，但独立云构建只带上游通用表；运行SYSTEM缺文件 | 原厂37键临时用户覆盖已由用户确认全部正常；`29db47cf41`补镜像overlay及加载规则，真实复制测试通过 | **新SYSTEM已核原生文件**：run47465732933 的键表、选表和 udev 规则已回读；无用户覆盖的实际默认路径待验。新机器无需手工导入。[根因及证据](evidence/network-ir-20261203/README.md) |

- [x] 一轮真实mem睡18.982秒，Magic提前唤醒，有线ping/SSH和用户反馈菜单/IR正常；证据提交 `564b2ce0e4`。[验收范围](evidence/wol-ram-retry-20261203/README.md)
- [ ] 新无线IRQ恢复补丁的ARM构建与真实PM验证。
- [ ] eMMC采样/时序问题定位并修复；在其稳定前不宣布完整内部系统可交付。
- [ ] WiFi/BT恢复、真实传输和BT配对/控制验收；普通冷启动工作不等于休眠恢复正常。
- [ ] 新SYSTEM原生键表、双接口保护的无手工覆盖验收。

- [ ] 新启动分段计时验收：decoder+image须包含新initrd和Kodi补丁，核对同boot JSON/同pid GUI交换并对齐电视录像；前Linux BL阶段尚缺安全计时导出，不把WOL钩子当冷启动覆盖。[实现说明](BOOT-TIMING-20261203.md)。
- [ ] 启动链：先验证U-Boot 1080p50→CE1080p60模式统一，计时冷启动检测/外部扫描；保留救援优先和OSD兜底，详见[最新只读检查](BOOT-CHAIN-20261203.md)。

## 历史任务记录（以下保留原日期，以上表为准）

## 1. 下一份完整镜像：构建与部署

- [ ] 使用包含Linux0053及本次AML探测修正的源码构建：**decoder + image，VDIN capture勾选，source_trace不勾**。已经开始的旧任务不含后续提交，不必为此取消。
- [ ] 云端确认hwdb实际生成/查询测试及ARM完整构建通过。主机检查通过不能替代这两项。
- [ ] 产物完成后，保留build294可回退入口，确认U盘空间，配套部署内核、initrd、SYSTEM及新DTB；不写eMMC。
- [ ] 需要观察启动时先等用户确认，再重启；本次未自动安排实机操作。

本轮相关源码已提交：

| 提交 | 内容 | 当前验证状态 |
|---|---|---|
| `6cfd9267ed` | SYSTEM内置OSD开机补偿 | build294运行时服务及build295内置版已运行；295首轮菜单用户确认正常 |
| `57e63a7f17` | 可恢复的跳过网络等待 | 现机同配置运行，新镜像待验 |
| `e83b70224c` | 打包时预生成hwdb | 主机保护检查、盒子/tmp原生生成/读取/条件通过；Ubuntu工具及新镜像待验 |
| `7ef5d316a3` | Linux0048早期OSD重放及超时日志 | 45项主机检查通过，ARM与实机待验 |
| `4e672cb09e` | WOL自动启用、Linux0049内置PHY休眠保电 | 294时wol=g/服务启用；新DT及实际唤醒待验，未在295复核当前开关 |
| `ce1a98a660` | Linux0050：已测50MHz普通SD高速＋主动加载UWE | 相同参数运行时已测通；新镜像自动加载/跨重启重连待验 |
| `ec43704cad` | Linux0051：限制调谐边界、失败恢复及日志 | 主机检查通过；被0052继续改进，ARM/实机待验 |
| `789e9fd5f8` | Linux0052：通过窗口选点＋40次真实调谐确认 | 46项主机检查通过，尚未ARM构建/实测UHS；正常默认不启UHS |

无线驱动接入、TF启用、全legacy显示、HEVC DMC bit8修复及关闭态诊断减负也已入源码；现机为build295（run46154210925/源码57e63a7f17），已部署无线；未包含后来hwdb、OSD0048、WOL0049、无线0050～0052。当前DT是295运行时派生的50MHz非UHS对照。

## 2. 新镜像首轮验收：先启动和显示

- [ ] **OSD**：核对同boot总线就绪后重放日志/status、OSD独立完成计数；SYSTEM补偿应already-completing且零写。确认菜单自行正常出现。[详细判据](OSD-EARLY-REARM-20261128.md)
- [ ] **超时与启动速度**：对比platform_init约1秒停顿是否减少、e900-osd-wait日志、systemd关键链；记录实际菜单可见时间，不以kodi.target代替画面。[基准](BOOT-CHAIN-20261128.md)
- [ ] **hwdb**：确认SYSTEM预生成库和manifest存在、无用户规则时重建服务跳过；用户*.hwdb仍触发重建，默认README不触发。[说明](HWDB-PREBUILD-20261128.md)
- [ ] **基础回归**：IR按键、TF识别/读写、有线网络、NTP/上海时区、屏保保留，确认没有新回归。
- [ ] **播放**：依次验SDR H.264/HEVC首播、EOF、Stop/replay、菜单返回；特别核对HEVC结束后DMC bit8及OSD完成持续推进。逐轮等待用户反馈，不连续盲播。
- [ ] 菜单和播放稳定后，再单独验断电启动、无HDMI启动/热插拔，不把一次软重启成功写成全部场景通过。

## 3. 无线与蓝牙遥控器

最新实机：build295、boot `b32af6c0-62cb-45d9-b4af-5b3e4b01595f`，临时50MHz非UHS DT。稳定默认已落地，新UHS算法和离线测试工具已提交；现机不再自动改动。[完整UHS状态](UHS-SDIO-20261129.md)。

- [x] 三个UWE模块、SDIO枚举、WCN固件ready、wlan0、ttyBT0和hci0已在295验证。[部署/原始记录](BUILD295-WIRELESS-20261129.md)
- [x] Wi-Fi扫描、5GHz关联、DHCP地址192.168.31.102、绑定wlan0的网关/外网通信；16MiB局域网下载约74.4Mbps，错误计数0。有线保留。
- [x] 可用参数和主动加载已入源码：0050及modules-load.d。现机仍是手动modprobe后连接，不能算新镜像自动加载通过。
- [x] UHS调谐本身已修源码：0052不再移动DAT1追求失败边界，保留原delay、选择通过窗口中点、最终40/40调谐数据匹配才接受；失败复用0051恢复配置。主机注入验证命令错误/数据损坏均拒绝。
- [ ] 构建含0050/0051/0052的完整镜像，先验普通模式自动加载、已存Wi-Fi重连、IR/菜单/TF基础回归。
- [ ] UHS实机：保持可回退基准，先SDR25@50隔离UHS协商，再SDR50、SDR104逐档时钟。使用`make-sdio-uhs-trial.py`生成独立DTB，核对实际模式/频率/窗口/最终40次确认和真实联网；不要用旧295内核重跑200MHz死循环。[试验矩阵](UHS-SDIO-20261129.md)
- [ ] 2.4GHz实际连接、上传/长期吞吐、断线重连、休眠恢复与Wi-Fi/BT共存；当前仅5GHz基本通信，不能扩大验收。
- [ ] **正式镜像蓝牙验收**：已有临时模块的配对/按键、返回键及一次同 bond 重连结果；正式镜像的自然重连和多盒子记忆仍待验。见本页顶部 [A10-04](soc-gxlx2/A10-04-BLUETOOTH.md)。
- [ ] 面向其它机器复用前确认Wi-Fi/BT地址唯一稳定、板级复位/时钟、校准与天线配置；现MAC读回不等于出厂唯一性证明。

## 4. 仍未解决的显示问题与性能

- [ ] **电视四周裁切/缩放**（2026-11-29）：用户观察四边遮挡。只读检查：HDMI=1080p60hz，fb0可见1920×1080（虚拟1920×3240为多缓冲高度），Kodi实时skinzoom=0，guisettings无resolutions校准，fb0 scale/free_scale均0。EDID为KOA/TV_MONITOR，不能据此确认具体电视型号。当前未发现Kodi主动放大配置；优先对照电视过扫描/点对点设置，再决定是否需Kodi视频校准。尚未对照电视菜单或实际输出像素，不能宣称已排除驱动；未修改显示设置。参考：[Kodi显示与校准说明](https://kodi.wiki/view/Settings/System/Display)。 2026-12-16 用户报告校准后 IPTV 频道列表和播放控件仍裁切。待对照播放时实际 HDMI 模式、50/60 Hz 各自的生效校准值、皮肤缩放；以频道列表和控件四边完整为验收。

- [ ] **HDR10/HLG偏灰**：全legacy路径已入源码，但颜色未验收；以固定片源、色彩配置和同会话证据继续查矩阵/LUT/范围/tone mapping，不恢复已被证伪的试法。[基准与边界](ALL-OUTPUT-LEGACY-BASELINE-20261128.md)
- [ ] 稳定播放后，在采集关闭时测CPU、帧丢失、内存和I/O；再决定是否关闭VDIN做精简镜像。编译启用采集能力不等于正在抓帧。
- [ ] U-Boot阶段尚无可靠耗时：确认当前环境及可用计时命令，再量USB扫描/内核读取；不按Android logo显示时长猜测、不直接更换bootloader。

## 5. SD救援与eMMC迁移前置（2026-11-29新增）

- [x] 用现机build295制作1536MiB独立UUID的SD救援镜像，原SD文件已备份到USB；随后经用户同意已写实体卡并全量读回通过。[方案及状态](SD-RESCUE-20261129.md)
- [x] 用户同意覆盖旧SD，1536MiB写入及刷新缓存后全量SHA256读回一致；分区UUID符合预期，未重启。
- [x] SD独立引导及两个分区来源已确认（boot d6222caf）；首次因制作时冗余Kodi依赖停logo，已持久移除并经用户同意启动Kodi，active，用户确认菜单正常。
- [ ] SD/USB同插验证优先级；当前SD扫描优先级未验。USB原始救援img仍含旧依赖，复用前需修正/重生成。
- [ ] SD独立引导通过后启用eMMC，先只读确认分区并备份；本次救援首版仍禁用eMMC。
- [ ] eMMC迁移独立实施；保留厂商bootloader和SD/USB救援入口，尚未写入。

## AML烧录包制作（已授权制作，未授权烧录）

- [x] 已知可启动安卓底包解包；实际AML打包/检查/再解包，10个组件一致；待整合CE build295 payload及工具已准备。[制作说明](AML-BURN-PACKAGE.md)
- [x] Linux0053只读原始eMMC探测入口和离线专用DTB；47项workflow主机检查通过，尚未ARM构建、未部署，默认eMMC仍关闭。
- [ ] 构建包含0053的decoder/image配套产物，再另经用户准备好后启用专用探测入口；命令行必须带e900_emmc_probe_ro=1，不能将探测DTB配旧内核。
- [ ] 只读备份现机MPT/env/bootloader、确定内部加载和设备密钥保留策略；然后生成/验收最终CE AML。当前没有可烧录CE成品，不使用Android往返镜像充当。

## 6. 暂缓，不自动恢复执行

- **WOL实测**：此前取消，2026-11-29用户已重新授权本轮验证；按[扩展回归计划](BUILD296-EXTENDED-REGRESSION-20261129.md)先测mem休眠，尚未开始。历史基准：wol=g且自动启用已安装；新DT带PHY保电后，用户在设备旁并确认可恢复时，先测休眠唤醒/USB根恢复，再另查关机PHY remove和BL301。不能承诺关机可唤醒。[记录](WOL-20261128.md)
- **IR慢半拍**：按用户要求暂停，无效dirty-region配置已撤销。[记录](REMOTE-LATENCY-20261128.md)
- **写eMMC、替换U-Boot**：尚未实施，当前继续USB启动；系统回归完成后再独立评估，不纳入本次部署。
- **IPTV默认播放**：尚未配置；如继续此项，先确认可用播放源和北京联通网络条件，再配置PVR/开机入口。

当前盒子：build295＋临时50MHz非UHS DT，手动加载后Wi-Fi已连接，eth0保留；镜像OSD补偿执行成功，屏保dim、上海时区及NTP曾在旧会话配置，未把未重查的项当作本次实时读回。WOL仍暂缓实测；新源码尚未部署。菜单/重启/实验的历史与当前区别见结果台账。

SD救援系统的制作、版本更新、私有归档和回退操作统一见[操作手册](SD-RESCUE-GUIDE.md)。

## 当前优先：用户已完成的旧版构建回归

run46177203143/1e236f28ce已部署USB为build296，SD保留；尚未启动新镜像，等用户方便后安全关机、取SD再上电。先验启动/OSD/hwdb/无线普通模式，再逐轮SDR播放，不混UHS、蓝牙配对或0053/eMMC探测。见[本轮计划](BUILD296-REGRESSION-20261129.md)。

### build296回归结果与下一项

- [x] USB新版本、HDMI接入后菜单确认；hwdb预生成跳过重建、Wi-Fi自动加载/5GHz重连/无线网关通信。HDMI开机实际断开，不能当作全程有HDMI冷启动验收。
- [ ] **视频回归失败，根因已确认**：wcnlog抢占amstream固定主设备号255。动态设备号源码修正已写、未编译部署；下轮先确认amstream节点/major255和无线共存，再首播/重播/HEVC SDR。[详细证据](WCNLOG-AMSTREAM-MAJOR-20261129.md)
- [ ] 其余TF热插、HDR颜色、BT配对、UHS、WOL唤醒及eMMC仍未因本轮扩大验收。

### 临时修复实机更新

- [x] 用户允许重启后先加载stream_input保住255，WCN动态498，节点和无线同时恢复。临时文件及回退清单见冲突文档。
- [x] 新boot680fd2d2 H.264首播实际硬解恢复（328帧/错误0），用户确认流畅。
- [x] 经允许EOF重播，第二次硬解393帧/错误0，用户确认流畅。
- [ ] 活跃Stop对照和HEVC未做；源码动态major补丁仍需构建验收，通过后撤销临时加载顺序覆盖。

当前执行HEVC/HDMI全程启动，随后UHS、WOL，eMMC等0053新构建后只读探测。见[扩展回归计划](BUILD296-EXTENDED-REGRESSION-20261129.md)。

### 最新休眠隔离（2026-11-29）

legacy-only足以复现电视接收端黑屏；CEC关闭仍黑、正常/黑35寄存器最终相同，单独AVMUTE及PHY均正常。新增默认关闭Linux0056仅隔离恢复末尾reset，尚未ARM构建/部署。下一轮配套decoder+image后先默认菜单，再按[配对计划](SUSPEND-ISOLATION-20261129.md)验证；不继续盲测WOL、无eMMC写。0054 UHS低档修正、0055 CPU休眠返回诊断也尚未实机。
