# E900V21C 待办

以 [当前状态与证据](VD1-VPP-CONVERGENCE.md) 为基准。新镜像先用 U 盘，画面观察或拔插等步骤在用户确认后进行。

当前实机为 USB `52045982509`。下一版合并验证 IPTV 三项取证、HDMI 晚接日志、Wi-Fi 扫描回退、暂停菜单校准和极简桌面 1.1.6。现机可验的项目继续执行。IPTV 排查顺序为半屏、接收缓存溢出、稳播闪屏。

## 构建预检

- [x] **VD1 主机测试修复。** `4778ff39e6` 补齐新增帧几何字段和记录器接口的测试桩。固定内核源码上的 VD1 测试与三项播放相关主机检查已通过，包含正常帧的编号和宽高，以及 VD2、空帧、假帧、关记录器分支。 [取证与测试](VD1-VPP-CONVERGENCE.md#北京-4k-hdr-往返-cctv-2)
- [x] **合并镜像的本地接入检查。** 固定 CoreELEC checkout 重复安装 decoder overlay 一致，已复核诊断、皮肤和补丁进入同一清单。 [合并预检](VD1-VPP-CONVERGENCE.md#下一版-decoder-的合并预检)
- [ ] **云端重跑与新 USB。** 核对 VD1 预检通过、ARM 构建成功以及产物版本；部署后验证三项取证、Wi-Fi 和皮肤。
  - `52131287351` 已成功并有产物，对应 `447ebe3622`。新版 MIF 输入取证和首次缓冲读回修复仍待包含这两项的构建。 [远端构建](https://github.com/QingLeiLi/CoreELEC/actions/runs/52131287351)

## 下一版优先验收

- [x] **USB 镜像扩容与首启。** 构建 `52045982509` 已从 U 盘启动，`/flash` 为只读 2 GiB 分区，`/storage` 首启已扩容，Kodi active。 [首启读回](VD1-VPP-CONVERGENCE.md#刷写-usb-构建-52045982509)

- [ ] **Jellyfin 点播与暂停。** 同片检查 Kodi 0008 命中、起播前十秒、30–40 秒闪帧、暂停 CPU、恢复、跳转和 IPTV 回归。日志看 E900 VOD queue，对照已排队秒数和字节比例。旧版暂停时解复用线程约 87% 单核，空包重试是否命中仍待确认。另有视频线程对同一无法容纳的包重复送入硬解。
  - USB `50646967931` 在影片起播前发生 GUI 主线程 SIGSEGV。已定位到 GUI 条件表元素首读，并核对 PVR 导入和 JellyCon 开始解析的时间。元素地址失效的原因仍待有界取证和复核。Kodi 自动重启，用户确认菜单及 CCTV-2 恢复。 [崩溃排查](VD1-VPP-CONVERGENCE.md#jellycon-起播前的-kodi-崩溃排查)
  - astra 判为 PARTIAL。待确认旧闪帧片源，在 PVR 导入空闲时先建立同片正常参考。若又在解析期崩溃，保留增强报告并停在第一项。 [验收复核](VD1-VPP-CONVERGENCE.md#todo-第一项复核与恢复条件)
  - 候选片已验 0008、跳回片头后两段画面、暂停 CPU 和恢复。旧片身份与直接从片头起播仍待验。用户反馈播放进度遮罩与校准不贴合。 [候选片验收](VD1-VPP-CONVERGENCE.md#todo-第一项候选片验收)
  - [x] **暂停菜单校准。** USB `52045982509` 的本地暂停测试片命中原裁边场景的 1080p50 条目 69。电视实拍可见标题、时钟和底栏可见部分无裁边，内部截图包含完整 OSD 及进度条两端，范围符合校准。 [本地测试片](VD1-VPP-CONVERGENCE.md#新-usb-本地片暂停菜单)
- [ ] **IPTV 北京 4K ↔ CCTV-2。** 三项日志已入源码，主机检查通过，待新 USB 确认。Kodi 0004–0007 等待对应证据后再选择试验。 [半屏与记录器](VD1-VPP-CONVERGENCE.md#北京-4k-hdr-往返-cctv-2)
  - **1. 半屏。** `315ddec5b4` 把帧编号、实际尺寸及 VD1 收到的帧加到 RDMA 时间线。保持静音、HDMI 1080p50 和缓存配置，先建立 CCTV-2 正常画面，再切北京 4K HDR，核对旧 1080p 帧、新 4K 帧及缩放提交顺序。
    - 离线对照工具已验，能用同一冻结窗口报告源帧尺寸变化、DCU/PPS、缩放写值及关联的 RDMA 完成或取消。旧 USB 的 4499 行校准记录没有源帧尺寸事件，待新 USB 采到实际切台与画面后检查时序。
  - **2. 接收缓存溢出。** `0df9db997f` 记录 socket 实收容量、inode、队列峰值及丢包增量。先用中央 4K→北京 4K HDR 无 ptrace 重测 16 MiB，若仍溢出，再同条件对照 32 MiB。
    - 已修复观察器首轮跳过缓冲读回的缺陷，主机覆盖首次打开和轮转。实机需确认首条记录与当前 PVR socket 的 inode 和端口一致。
  - **3. 稳播闪屏。** `0df9db997f` 在收到目视报告后保存最近 12 次解码、渲染提示和 HDMI 状态。秒级采样用于对齐上下文，单帧异常另用短窗 RDMA 记录。带后台北京 4K 的极简首页曾闪；停播后同一首页 30 秒无闪。服务或视频链路触发原因待同窗对照。 [空闲菜单对照](VD1-VPP-CONVERGENCE.md#新-usb-的首页与直播节目单)
    - 已补无 UDP socket 时的 HDMI 历史，主机验证可保留目视标记之前的状态变化，待新版实测。
  - 电视实拍 `IMG_7599.MOV` 约 0.12–0.15 秒节目画面与本地 Kodi 时钟、控件同步重复或错位。后续取证同时覆盖 OSD／视频合成、提交和 HDMI；与切台半屏的关系待确认。 [闪屏实拍](VD1-VPP-CONVERGENCE.md#电视实拍的北京-4k-闪屏)
  - USB `50646967931` 从点播切到 CCTV-2 后出现卡住及半屏，RTP 接收队列新增 1881 次溢出。该轮保留为异常参考。北京 4K 未打开，须先恢复有效 CCTV-2 正常参考，并准备真实 PVR socket 的缓冲读回。 [CCTV-2 回归](VD1-VPP-CONVERGENCE.md#todo-第二项-cctv-2-回归)
  - 同台重开后已读回 16 MiB，约 50 秒无新增溢出，用户确认画面正常。按用户要求将缓冲启动配置纳入 decoder 镜像，待新 USB 验证 CCTV-2 和北京 4K 新开、切台及稳态。 [CCTV-2 缓冲恢复](VD1-VPP-CONVERGENCE.md#cctv-2-缓冲恢复)
  - `995c40e910` 的 USB 构建 `51962361373` 成功，在线部署未完成。旧 USB 自动播放 CCTV-2 时仍读到接收溢出。待 2 GiB 分区版首启后续验。 [USB 扩容](VD1-VPP-CONVERGENCE.md#usb-系统分区扩容)
  - USB `52045982509` 中央 4K→北京 4K HDR 实读 16 MiB，起播前队列装满并产生 8623 次接收溢出，随后的稳态采样无新增。该轮附有短时 ptrace，同方向无 ptrace 对照待验。 [北京 4K 切台](VD1-VPP-CONVERGENCE.md#中央-4k-切北京-4k-hdr)
  - 同 boot 无 ptrace 往返，4K→CCTV-2 画面正常，CCTV-2→北京 4K HDR 出现整幅压缩到一半并自行恢复。两方向均无新接收溢出或解码错误。异常帧的缩放和提交状态待采。 [无 ptrace 往返](VD1-VPP-CONVERGENCE.md#北京-4k-hdr-往返-cctv-2)
- [ ] **HDMI 晚接与引导接管。** 新版复测同 boot 内无屏启动 Kodi 后再接 HDMI，确认自动恢复一次及画面。普通热插拔事件和画面已验证。BL33/Linux 1080p50 位深对齐、旧电视唤醒和全程画面连续性另验。 [热插拔](soc-gxlx2/A5-04-KODI-HOTPLUG.md) · [引导链](BOOT-CHAIN-20261203.md)
  - USB `52045982509` 电视开机后，第二次 HPD 上升至恢复请求约 3.05 秒，Kodi 退出约 18.22 秒，首次 EGL 建窗失败，重试进程在第二次 HPD 后约 39.43 秒提交首个 GUI 帧。退出阶段日志在重试时被轮转覆盖。已补按调用 ID 留存的停止与建窗记录，主机测试通过，待构建后同电视对照重测。 [电视开机证据](VD1-VPP-CONVERGENCE.md#电视开机后的短暂黑屏)
- [ ] **节目单、PVR 就绪与首启。** 后台发布和失败保留已通过现场日志核对。验证有缓存、无缓存、损坏或超时源、校时、直播期间刷新、PVR 未启动时远程开频道安全返回。干净配置核对默认中文、字体、上海时区、12 小时制及 IPTV 自动播放。 [首启](soc-gxlx2/A11-02-FIRST-BOOT.md)
  - 旧 USB 已验校时与联网后有缓存的后台发布，5 个匹配频道的 EPG API 有节目。CCTV-2 的频道表与 XMLTV 标识不同，API 返回 0 条，待核节目源映射。 [节目单实测](VD1-VPP-CONVERGENCE.md#旧-usb-节目单与校时验证)
  - 新 USB 联网后加载 167 个频道并自动播 CCTV4K。无缓存时导视更新失败，M3U 声明的 XMLTV 源独立请求返回 403，待核 Kodi 请求和节目源可用性。 [首启联网](VD1-VPP-CONVERGENCE.md#新-usb-的-iptv-验收前置)
  - 新 USB 后续一次 boot 读到已加载节目，重复刷新超时后仍有 2197 条、27 个导视 ID。节目单获取时间及损坏源用例仍待验。 [直播期间节目单](VD1-VPP-CONVERGENCE.md#新-usb-的首页与直播节目单)
- [ ] **极简桌面。** 旧版已配置的首页返回 3 部剧，用户确认入口能打开且左右移动只高亮一处。1.1.5 隐藏 IPTV 全屏缓冲百分比，待电视确认卡顿或起播时不弹出，手动播放菜单仍可用。重启记忆仍待验。 [剧集聚合](VD1-VPP-CONVERGENCE.md#极简桌面按剧集聚合)
  - 新 USB 双向切换的 Kodi 状态读回通过，用户确认极简首页的「看电视」和「Jellyfin 影视」。该 USB 未安装 JellyCon，剧集区为空，安装与配置后才具备目录实显条件。 [新 USB 首页](VD1-VPP-CONVERGENCE.md#新-usb-的首页与直播节目单)
  - `821a903935` 的 1.1.6 在剧集列表原位显示加载、空列表和缺插件提示，空态随状态变化结束。皮肤主机检查通过，待验证新镜像上的提示和实际目录。
  - [x] **有频道时的「看电视」入口与返回。** USB `52045982509` 从极简首页打开上次看的北京 4K HDR，用户确认画面正常。返回键退回极简首页，焦点回到「看电视」，该频道在后台静音播放。无频道时打开频道列表的分支待验。 [起播与返回证据](VD1-VPP-CONVERGENCE.md#极简首页的看电视入口与返回)
- [ ] **DI 和显示回归。** 按原启动配置验证 mode 2、1080i 彩条、CCTV-1、逐行播放和 Stop/replay。验证 0094 无 VSYNC 时的行为及接屏默认路径。单独对齐过扫描、闪色块、稳态重影和 HDR10/HLG 颜色。 [DI 白盒](DI-FACTORY-WHITEBOX-20261213.md) · [HDR 分支](soc-gxlx2/A8-01-HDR10-HLG-DISPATCH.md)

## 其他有效待办

- [ ] **点播错误处理。** Kodi 0010 已检查 `codec_get_vdec_info` 和 `codec_get_vbuf_state` 的失败返回。0011 将 Amlogic 解码的无帧超时、退出 DV 的等待及 poll 耗时改用单调时钟。media 0010 修复 VDECINFO 的不可用状态与 ioctl 输出初始化。Kodi 0012 同步日志配置的跨线程读写，主机并发对照通过。以上待 ARM 与实机验证；长卡顿继续追同步日志和线程调度。 [状态查询](VD1-VPP-CONVERGENCE.md#kodi-解码状态查询)
  - **长卡顿取证。** 两次旧点播记录按同线程和帧索引对齐，DQBUF 日志至 GetPicture 相差 2.085／2.840 秒，下一帧 `elf` 为 1／19 ms。优先核对 DQBUF 调试日志余段与线程调度，ARM32 现场须先校准 raw syscall 事件覆盖。 [时序及试验判据](VD1-VPP-CONVERGENCE.md#点播长卡顿的调度取证)
- [ ] **电源管理。** 有线 WOL 区分休眠和带电关机，核对静默窗、唤醒原因和物理画面；WoWLAN、自动唤醒、旧电视恢复分别验证。 [PM 原因](soc-gxlx2/A10-06-PM-WAKE.md) · [WoWLAN](WOWLAN-ADAPTATION-20261203.md)
- [ ] **开机 Wi-Fi 偶发空列表。** USB `52045982509` 抓到第三次普通扫描后进入计划扫描，驱动继续上报无线帧但未见计划扫描结果或停止通知。临时关闭卸载后四轮普通扫描通过。无线 0010 已把 E900 普通扫描回退纳入源码，待新镜像核对能力、首次向导网络列表、多轮刷新和关联。 [实机对照](VD1-VPP-CONVERGENCE.md#新-usb-的-iptv-验收前置)
- [ ] **网络和遥控。** 验 Wi-Fi 关联、热点退回 STA、SDIO UHS、Wi-Fi 与蓝牙共存；同 bond 自然重连、正式镜像默认键表和 HID。联通遥控器剩余按键按用户安排暂缓。 [Wi-Fi](soc-gxlx2/A10-02-SDIO-WIFI.md) · [蓝牙](soc-gxlx2/A10-04-BLUETOOTH.md) · [红外](soc-gxlx2/A10-05-IR-WAKE.md)
- [ ] **冷启动、SD 与 eMMC。** 按阶段计量 BL、U-Boot、内核、initramfs 和 Kodi，验证 USB/SD 救援优先级、TF 热插以及 eMMC 原厂时序对齐效果，关注 CRC 和退速。 [启动计时](BOOT-TIMING-20261203.md) · [SD 救援](SD-RESCUE-GUIDE.md) · [eMMC 时序](EMMC-FACTORY-ALIGNMENT-20261203.md)
- [ ] **GXLX2 驱动白盒。** 剩余 CPU 能力分支、Canvas/RDMA、媒体供电和时钟收尾、GPU 错误路径及 PQ/HDR 由分项表跟进。 [A0–A12](soc-gxlx2/CPU-CAPABILITY-AUDIT-PLAN.md) · [A12 验收](soc-gxlx2/A12-VALIDATION-20261213.md)
- [ ] **交付 AML。** 用同一提交和工作流产物出包，现场完成 Windows 完整线刷、纯 eMMC 冷启动、救援回退、第二台同板复验后再标正式可用。 [打包](../firmware/aml/README.md) · [同型号刷机](../device-guides/E900V21C-GXLX2/交付与构建/04-同型号刷机流程.md)

旧构建的执行清单、结束和跳过记录见 [Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md)。子系统的历次现场限制以各自证据文档为准。
