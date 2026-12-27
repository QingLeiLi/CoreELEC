# E900V21C 当前状态与验证证据

整理日期 2026-12-25。最近可核对的实机证据来自 12 月 20–21 日的 USB 构建 `50529545185`。源码、镜像和实机结果分开标记。下一轮顺序见 [TODO](TODO.md)。

## 2026-12-26 USB 构建更新

GitHub Actions `50646967931`（`712f491d4ae5989260ba9b40b751713fc93a9002`）已部署到本机 USB。导入前核对了远端产物 SHA-256 和 FAT 文件摘要，并在 Kodi 二进制中查到 `E900 VOD queue` 与 `/run/e900-video-packet-log`。U 盘上的十个启动文件已逐个读回校验，回退保存在盒子的 `/storage/e900-deploy-50646967931/rollback/`。软重启后 boot ID 为 `74d03347-9b51-4fb2-9c15-6b1eeeba2563`，运行 `21.3-Omega_devel_20261220170604`，`/flash` 为 `/dev/sda1` 只读，`/storage` 为 `/dev/sda2`，Kodi active、HDMI 1080p50 且 HPD／ready 均为 1。Kodi 第一次 GUI EGL 提交发生在 Linux boottime 19.851 秒；逐包日志开关默认关闭。当前首轮 30 次空闲采样合计约 7–19% 单核，播放与暂停需要实际打开影片后验收。

## 当前状态与下一项

| 项目 | 已验证 | 当前源码与待验 |
|---|---|---|
| USB 和基础使用 | 从 USB 启动 CoreELEC 21.3，Kodi、遥控、网络与硬解实际运行。另有本机纯 eMMC 启动和 SD 救援记录。 | 新镜像先从 USB 验证。AML 完整线刷和跨设备交付仍待验。 [交付入口](../device-guides/E900V21C-GXLX2/README.md) |
| HDMI 晚插与黑屏 | 普通拔插收到内核 HPD 0→1，模式回到 1080p50、Kodi PID 未变，电视出图。Kodi 无屏启动后再插的黑屏现场，应用截图也全黑。保持模式只重启 Kodi 后电视恢复。 | 事件驱动监控和无屏会话一次性恢复已进入镜像脚本，待新镜像验证。BL33 8 位与 Linux 12 位的接管对照单独验证。 [HDMI](soc-gxlx2/A5-04-KODI-HOTPLUG.md) · [引导链](BOOT-CHAIN-20261203.md) |
| IPTV 传输和起播 | 北京 4K 实测约 40 Mb/s。FFmpeg 直开实收 16 MiB，两次零 UDP 接收队列溢出，探测仍约 2.83／3.15 秒。另有零溢出的本机回环证据，关键帧对齐使探测结束到按时钟选帧提前约 0.9–1.0 秒。 | Kodi 0005–0007 需新版实际 PVR、CCTV-2 回归和电视音画验收。16 MiB 依赖 8 MiB 的内核请求上限及开关；50% 余量以峰值低于 8 MiB 验收。 |
| CCTV-2 稳态与切台 | USB `50646967931` 从 Jellyfin 切到 CCTV-2，跟踪到本地接收队列新增溢出 1881 次、RTP 缺口、解码计数停滞和后续重置。用户报告卡住和半屏。 | 先建立稳定播放正常参考，补齐同一时间基准的队列、解码及目视证据。北京 4K 未打开。 [CCTV-2 回归](#todo-第二项-cctv-2-回归) |
| Jellyfin | 1080p25 HEVC 硬解已出图。旧版两次在约 6 秒内提交一部 5 分钟影片的 7500 个视频包。两次长暂停缩到 DQ 成功后、GetPicture 更新计时前，具体锁或调度原因未定。暂停实机中 VideoPlayer 解复用线程约 87% 单核。 | Kodi 0008 把官方 Omega 的时长判满策略接到有限、可 seek 的 HTTP(S) 点播，保留字节上限。逐包日志默认关闭，可按需恢复。等待完整 ARM 构建及 USB 同片首播、跳转、暂停回归。 |
| 节目单 | 实机已见后台成功发布，失败保留旧缓存，随后成功重试。 | 校时后加载及无缓存首启待验。 |
| 极简桌面 | 1.1.1 已装到当时的 USB 用户插件目录。JellyCon 首页查询返回 12 个可点播条目。 | 待目视验首页图片、点播、IPTV 入口、双向模式切换与重启后记忆。 |

## 定位与回归约定

- 对同一 boot、同一播放会话、同一时间基准比较。标出 FFmpeg 探测、V4L2 取帧、Kodi 选帧、HDMI 模式和实际电视画面。
- 区分运营商 RTP 缺口、各 socket 接收溢出、解码错误与渲染候播。硬解计数和 Kodi 截图各只覆盖自己的阶段。
- 对 DI、VD1/VPP、OSD 和寄存器观测，保留正常对照后再走 [诊断基础](DEBUG-FOUNDATION.md)、[链路分析](DISPLAY-CHAIN-ANALYSIS.md) 和 [VDIN 回采](VDIN-CAPTURE.md)。
- Jellyfin 历史问题保留在 TODO。状态 ioctl 及视频缓冲返回值、内核 VDECINFO 初始化、墙钟超时和日志配置并发问题分别验证。现有长卡顿证据支持继续查共享同步日志和线程调度。

## U 盘构建 50646967931 实测

- 重启后 Wi‑Fi 已启用，ConnMan 未列出无线网络，Jellyfin 经有线访问超时。单独重启 `wpa_supplicant` 后，驱动扫描到 23 个网络，盒子自动连回原 Wi‑Fi，Jellyfin 返回 HTTP 200。同次启动中，ConnMan 在 8.96 秒发现 wlan0，supplicant 在 10.91 秒初始化完成，之后首次关联出现在只重启 supplicant 后约 25 秒。异常时一次 ConnMan 扫描 25 秒未返回，未保留重启前的 D-Bus Scanning/BSS 或内核扫描完成事件。与 12-02 复现路径一致，首次断点仍待按同一轮 D-Bus Scan/ScanDone → nl80211 请求/结果 → 驱动完成/超时核对。当前镜像已确认具备相关内核跟踪点。保持有线管理，在下次可中断播放时采集开机首扫。脱敏日志 `e900-port/local/cloud-artifacts/50646967931/wifi-boot-scan-20261226.txt`。
- JellyCon 首页选取测试片并确认默认媒体来源。Kodi 在确认后约 4 秒内进度已推进到 2.2 秒。日志确认可 seek HTTP 点播启用了 Omega 时长限制，音频和视频队列均在约 7 秒达到限制，字节占比约 0%／2%。暂停 12 秒期间 Kodi CPU 约为单核的 28%–43%，进度停在 14.934 秒，恢复后继续推进。未确认与历史问题为同片，画面流畅度和长暂停待验。采样见本地 `e900-port/local/cloud-artifacts/50646967931/jellyfin-play-pause-20261226.txt`。

### 开机无线扫描与启动对照

同一 U 盘构建进行一次软重启，启用一次性 supplicant 调试和独立 ftrace 实例，保留有线管理。新 boot `9839d477` 未复现空列表。15.864 秒 nl80211 触发扫描，15.973 秒驱动完成并发回结果，supplicant 收到 2 个 BSS，16.296 秒关联，16.952 秒取得无线地址。采集无丢失，结束后已清理启动钩子。随后手动刷新成功，ConnMan 列出 16 个 Wi-Fi 网络，Jellyfin HTTP 200。

HDMI HPD=1、ready=1、1080p50，Kodi 首次 GUI EGL swap 约 32.34 秒。上一轮约 19.85 秒，两轮启动条件不同，不能据此定性为性能回归。蓝牙 HCI 为 UP/RUNNING、收发错误均为 0，采集时无已连接设备，遥控器自然重连未验。软重启不覆盖 BL 冷启动或 HDMI 拔插。下次复现空列表时，在重启 supplicant 前先保存 D-Bus 与内核扫描状态；本轮是完整正常对照。原始记录位于本地 `e900-port/local/cloud-artifacts/50646967931/first-scan/capture.txt`。

### TODO 第一项验收准备

只读核对仍为 USB 构建 `50646967931`，boot `9839d477-d78c-4df3-ab43-47d159d15038`，`/flash` 为 `/dev/sda1` 只读，Kodi 正在播 1080p25 H.264 直播，音量 35、未静音，逐包日志关闭。采样未改变播放、音量或配置。Jellyfin 本轮尚未开始，等待用户确认可以切离直播并观察电视。只读采样脚本及开场记录在本地 `e900-port/local/cloud-artifacts/50646967931/todo-acceptance-20261226-jellyfin/`。

本轮以历史出现闪帧的 1080p25 HEVC 同一片源从头播放为前提，保持当前固件、1080p50、网络及默认诊断配置，先静音。按播放时钟分别观察前 10 秒及第 30–40 秒，过 40 秒后做暂停、恢复和跳转。采样记录同 boot 内的 Kodi 队列判满日志、位置、解码计数和每线程 CPU，电视画面由用户确认。有效正控要求识别到同一可 seek 的影片且位置和解码计数推进。暂停需看到位置停住、记录线程 CPU，再确认恢复位置推进与跳转目标生效。空包重试及重复送硬解的原因仍需对应观测，CPU 单项不能判定。片源不符、会话身份变化、采集失效或用户报告黑屏时停止本轮控制，保存证据。正常完成后记录最终状态和静音清理结果，IPTV 回归按 TODO 第二项衔接。

### TODO 第一项现场中断

用户确认可以切离直播并在电视前观察。同 boot 中，根据 Jellyfin 历史时间、300 秒片长和 1080p25 HEVC 规格选取候选 `31913360fc1fc998`。历史有多个同规格片段，候选与旧闪帧会话的精确身份未确认。

729.989 秒确认静音、音量 35，729.994 秒 Kodi 接受停止直播，730.261 秒前内核已释放 H.264 解码器。首个包装在 1 秒检查未确认 idle 时退出，未发送 `Player.Open`。重新核对到 idle 后，于 747.032 秒只发送一次 JellyCon `Player.Open` 并获 `OK`。日志记录 JellyCon Python invoker 启动、`DialogBusy.xml` 打开，此后 RPC 未给出有效播放器状态，未见硬解实例或 `E900 VOD queue`。core 时间字段为北京时间 21:35:42。813.642 秒是 Kodi 包装器报告 PID 3842 因 SIGSEGV 退出的时间，随后 systemd 自动重启 Kodi，盒子 boot ID 不变。崩溃线程是 Kodi GUI 主线程，栈顶为 `CGUIInfoManager::GetMultiInfoBool`，调用途经图片控件可见性更新和 `CGUIDialogBusy::WaitOnEvent`，下层是等待插件解析。详见[崩溃排查](#jellycon-起播前的-kodi-崩溃排查)。

用户看到短暂黑屏、Kodi 菜单恢复、右上角导入进度由约 96% 跳回 10% 以下，随后看到 CCTV-2 播放。886.056 秒同 boot 遥测确认 H.264 1920×1080 直播解码已恢复，音量 35、静音状态在进程重启后为 false，逐包日志关闭。HDMI 读回仍为 HPD=1、ready=1、1080p50。保留恢复现场，未重播、未切台。本轮 Jellyfin 无有效影片参考，0008 命中、首播画面、暂停、恢复、跳转和后续 IPTV 回归均未通过验收。CCTV-2 已恢复的观察只记录为现场状态。

证据在本地 `e900-port/local/cloud-artifacts/50646967931/todo-acceptance-20261226-jellyfin/`，含首次包装日志、打开与采样 JSONL、systemd 退出日志、崩溃主线程及恢复读回。盒子上的原始报告 `/storage/.kodi/temp/kodi_crashlog_20261226213649.log` 已复制到该目录并核对 37,688,310 字节。留待复核 GUI 栈与导入时间线，审计后再决定第一项如何恢复执行。

### JellyCon 起播前的 Kodi 崩溃排查

同一份 ARM32 `kodi.bin` 从 USB 构建 `50646967931` 的 `SYSTEM` 提取。故障指令 `0x00ac7a2c` 是 `ldr r7, [r1]`，对应 `GetMultiInfoBool` 第一次读取 `info.m_info`。调用点 `0x00ac8234` 前按 `m_multiInfo` 表基址与条件 ID 计算元素地址，每项 64 字节。固定源码和指令均显示 `GetBool` 只检查 ID 是否在保留区间，便用该下标取 `std::vector<CGUIInfo>` 元素，未对照实际元素数量。当前可定位到 GUI 条件表元素读取故障。缺少现场 `r1`、条件 ID、表基址与大小，尚不能分辨无效 ID、表重新分配期间的读写竞争或已有状态损坏。源码中 `AddMultiInfo` 可向同一张表追加，`GetBool` 与 `AddMultiInfo` 两处均无覆盖这次表访问的锁。Python 的 `getInfoLabel` 可直接翻译表达式，安装的 JellyCon 有此类调用，但崩溃报告未记录哪一线程此时执行了追加。JSON-RPC 的 `GetInfoLabels` 通过应用消息派发，未查到采样调用已进入故障前的界面求值。 [Kodi 固定源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/GUIInfoManager.cpp#L10918) · [条件表定义](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/GUIInfoManager.h#L216) · [Python 入口](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/interfaces/legacy/ModuleXbmc.cpp#L292)

当时的皮肤为 `skin.e900.simple` 1.1.1。盒子上的 `DialogBusy.xml` 和 `DialogExtendedProgressBar.xml` 与该镜像所带 Estuary 对应文件逐字节相同。21:35:30.783 导入进度对话框初始化，21:35:42.612 JellyCon 解释器线程开始，21:35:42.649 PVR 导入进度线程结束，21:35:42.833 忙碌对话框初始化，为原 Kodi 的最后一条日志。`core.%E.%t.%p` 中的 `%t` 把故障限定在同一秒，先前采样看到的一分钟 RPC 无响应包含 core 写入和退出等待时间。调用栈只定位到忙碌对话框驱动的渲染循环，无法确定出错的图片控件属于哪个对话框。PVR 线程结束与崩溃相邻，尚无因果证据。 [PVR 进度线程](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/pvr/guilib/PVRGUIProgressHandler.cpp#L55)

可区分候选的证据是崩溃瞬间的 `r0`、`r1`、`r8`、`si_addr` 与条件表的 `begin/end`，再配合同代有界记录的追加线程、条件 ID 和表地址变化。若 ID 超过表长且读取前表地址稳定，优先追 ID 的来源。若 ID 合法而元素地址落在刚被替换的表上，并能关联到重分配，才支持并发失效。准备这组观测后再由审计确认复测条件，先建立导入空闲时同一片源的正常参考。本次仅做离线分析和只读核对，保留当前播放，观测证据在本地 `todo-acceptance-20261226-jellyfin/offline-audit/`。

### TODO 第一项复核与恢复条件

astra 复核原始时间线、调用栈和镜像脚本后判为 PARTIAL。解析阶段崩溃成立，影片播放阶段没有有效样本，PVR 导入线程结束仅与崩溃时间相邻。候选片源 `31913360fc1fc998` 的 Jellyfin 历史播放时间比旧闪帧回放日志早约 32 秒，时长 300.053 秒，规格吻合。旧日志缺少媒体 ID，仍需确认片名或匹配旧播放标识。

现场只读回查为同一 boot `9839d477-d78c-4df3-ab43-47d159d15038`，Kodi 服务 active，服务主进程 PID 4703，输出 1080p50，USB `/storage` 剩余约 24 GiB。core 目录为空，`/storage/.config/debug.enhanced` 关闭。这个构建的 Kodi 包装器在生成报告后删除 core。现成增强开关可在下次报告里补 ARM 寄存器，`si_addr`、条件表边界和追加时序仍缺。该回查未改变设备。

恢复第一项前核对片源、导入已空闲、当前播放和静音状态。征得电视前确认后，保持当前固件、输出模式及逐包日志关闭，采集同 boot 的播放位置、解码计数、队列秒数和字节占比。增强报告可在本轮临时启用并恢复初值，供解析再次失败时保全寄存器。正常参考要求影片从头开始、播放时钟和解码计数推进、用户确认前十秒及 30–40 秒的画面。参考有效后才做暂停、恢复和跳转。片源或会话不符、采样失效、用户报告异常或 Kodi 再次崩溃时停止控制并归档。导入空闲下正常出图只通过该条件下的播放检查，先前 GUI 崩溃仍单独待查。当前未进入 IPTV 回归。

### TODO 第一项候选片验收

用户记不起旧片名，确认改用时间最接近的候选片 `31913360fc1fc998`。USB `50646967931` 同 boot `9839d477`、Kodi PID 4709，本轮仅一次 `Player.Open`，在 2159.989 秒获 `OK`。开始前保留 1080p50、逐包日志关闭，确认静音（音量 35）。首播窗口附近的采集日志未出现 PVR 导入活动，完整导入状态未取得。增强崩溃报告在实际点播时关闭。此前包装分别在本机 Tcl、盒子无 `base64` 和静音确认处停止，没有发起点播。

可 seek HTTP 点播触发 0008，音频与视频队列均约 7 秒判满，字节占比 0%／1%。插件从片中续播，用户确认出图。随后同会话跳到片头，读回 0.966 秒。用户确认跳转后的前 10 秒和第 30–40 秒正常，两段解码帧分别推进 31→241 和 763→999，采样无丢帧、帧错误和硬件错误。暂停约 13 秒，12 个样本均停在 70.227 秒，Kodi CPU 为单核的 16.56%–37%，打印队列日志的线程约 0%–1%。恢复后位置与解码计数持续前进。末次读回为 75.346 秒、继续静音播放，逐包日志仍关闭。

astra 判本轮候选片验收有效，TODO 第一项整体 PARTIAL。旧闪帧同片、真正从片头起播、长暂停机制和先前 GUI 崩溃仍待验。原始采样为本地同一目录的 `capture-candidate-v5.jsonl`、`candidate-seek-zero.jsonl` 和 `candidate-pause.jsonl`。用户指出暂停时的播放进度遮罩未贴合校准，转查该界面，IPTV 回归尚未开始。

### 暂停进度菜单校准

同一 USB 构建内，`skin.e900.simple` 的渐变背景宽 120%、左偏 −40、高 200，超出底部对齐的 190 高父控件。提交 `66613b0f46` 将渐变限制在父控件内。经用户确认后只替换 USB 用户皮肤 XML 并重载皮肤，原文件在 `/storage/e900-todo-acceptance-50646967931/rollback/DialogSeekBar.xml`。Kodi PID 仍为 4709，日志确认加载 `DialogSeekBar.xml`。同候选片在 78.461 秒暂停，用户反馈左上标题、右上时间和底部文字仍裁切，因此皮肤试验未通过整体 OSD 验收。电视实拍 `IMG_7592.HEIC` 与当前用户反馈均确认视频本身正常。Kodi 内部 `pause-osd.png` 仅用于测控件坐标，底层截图的颜色条纹不能用于评价电视视频。

暂停时 HDMI 仍为 1080p50，EDID 与预设匹配，皮肤缩放为 0。存盘四边为 `(33, 23)–(1878, 1058)`。合成截图仍见进度条从 x=0 开始，底部暂停文字画到 y=1073，超过校准下边界。启动日志记录把原 50 Hz 模式 32 复制到桌面条目 16，直播使用 16。两次点播均选择同名 1080p50 模式 69。固定 Kodi 源码按模式名称应用校准，匹配首项后退出，而 GUI 缩放读取当前分辨率条目的 Overscan。这条路径能解释校准已经存盘、点播 OSD 仍按未校准的边缘绘制。 [分辨率枚举](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/windowing/amlogic/WinSystemAmlogic.cpp#L247) · [加载校准](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/settings/DisplaySettings.cpp#L599) · [GUI 缩放](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/windowing/GraphicContext.cpp#L687)

Kodi 0009 在 decoder 构建中把同一保存值应用到所有同名分辨率条目。主机执行原版与改后的实际函数，原版只更新 16，改后更新 16、32、69，50i 和独立 60 Hz 条目保留各自的行为。已检查补丁适用于固定源码，ARM 构建和部署待验。现场未直接读取条目 69 的内存校准值，手工校准后的即时同步也未验证。新 USB 验收沿用同电视、1080p50、默认诊断，先记录桌面和直播，再由同候选片建立正常出图参考，核对点播选中同名的播放条目。暂停时对照内部截图与电视画面的标题、时钟、进度和底排按钮。用户看到裁边、视频异常或分辨率不符时停止本轮。恢复后核对画面和播放推进，再处理 IPTV 回归。旧镜像最后已知状态为同 boot 静音暂停，测试皮肤 XML 留在 USB 用户目录。

### TODO 第二项 CCTV-2 回归

用户确认保留本地提交、待本批验收后统一构建，允许切到 CCTV-2 并看电视。USB `50646967931`、boot `9839d477`、Kodi PID 4709、1080p50、静音 35。开场为 Jellyfin 候选片暂停 78.461 秒。所有 RTP 实验开关关闭，`rmem_max=212992`。3566.275 秒唯一一次 `Player.Open` 已获 `OK`，频道 86 为 CCTV-2 高清。首个同频道样本在 3568.201 秒出现 H.264 1920×1080 25 fps 解码。FFmpeg 探测日志约 1.053 秒，未取得首包或电视首帧时点。声音因静音未验。

在 3578.788 秒的样本中，解码帧数已达 506，接收溢出和错误未增长。下一样本在 3582.215 秒返回，采样间隔约 3.43 秒。全局 `Udp:RcvbufErrors` 由 22291 升至 24172，RTP socket inode 62117 的读取见排队 147840 字节，该次 socket 与全局计数分属 RPC 前后。3583.292 秒同 inode 的丢包累计增至 1881，与全局增量及 Kodi 日志 `RTP: missed 1881 packets` 一致。随后解码丢帧、帧错误和硬件错误各升至 29，3586.448→3590.650 秒帧数停在 795，同段全局 UDP 入包仍在增加。22:23:00.129 日志显示卡住并重新缓冲，音视频队列各为 0。

用户先报告卡住，再报告刚才出现半屏。报告未绑定盒子的内核时点，现有证据无法确定接收溢出与半屏的先后关系或因果。Kodi 在 22:23:41.889 记录 `CAMLCodec::Reset`，后续只读样本 3632.719 秒解码计数回到 259、错误为 0，仍为 CCTV-2、同 RTP socket 丢包累计 1881。电视恢复状态未得到确认。22:24:00.400 日志又见 RTP 缺 497 包，该段未采到对齐的 socket 差分。回归判 PARTIAL，保留当时播放，未切北京 4K，未调缓冲、重播或重启。

同一镜像的 UDP socket 诊断查询返回 ENOENT，且无 `udp_diag` 模块。现有 `/proc/net/udp` 采样可关联 Kodi socket inode、队列占用和丢包，无法读回容量。下轮先取得用户目视确认的 CCTV-2 正常参考。准备了独立于 RPC 的 `iptv-flow-only.py`，记录 socket、UDP 与解码读数各自的 boottime；仅做过语法检查，待获准复测时从开台前启动，覆盖用户反馈及短尾。真实 PVR 会话的缓冲容量可复用 FFmpeg 6.0.1 的 `getsockopt(SO_RCVBUF)` 日志，先验证该条可见；8 MiB 动态上限和开关命中只代表配置请求。有效 4K 参考要求实收 16 MiB、队列峰值低于 8 MiB、同会话无队列溢出、解码计数推进及电视画面完整，然后才验其余切台变量。归档在本地 `e900-port/local/cloud-artifacts/50646967931/todo-acceptance-20261226-iptv/`。 [FFmpeg 缓冲读回](https://github.com/FFmpeg/FFmpeg/blob/n6.0.1/libavformat/udp.c#L893)

### CCTV-2 缓冲恢复

用户确认可重开同台并目视验收。USB `50646967931`、boot `9839d477`、Kodi PID 4709、1080p50、静音 35。重开前原 RTP socket inode 62117 的累计丢包已到 7445。3986.985 秒仅发一次 Stop，确认旧接收 socket 关闭后，临时设 `rmem_max=8388608` 并启用 `e900-pvr-rtp-buffer`。3988.071 秒仅发一次 CCTV-2 Open。短时系统调用跟踪看到 `setsockopt(SO_RCVBUF)` 请求 8388608 字节、`getsockopt` 返回 16777216 字节。重开后 FD 34 和 38 分别读回为 RTP inode 66614 和 RTCP inode 64333，同一对 socket 持续到采样结束。FD 40 已被重用，其早期读数未用于关联。

3988.301 秒已退出跟踪、移除临时开关，并读回全局上限 212992。现有播放 socket 保留分配时的缓冲配置。随后 167 个独立于 RPC 的样本覆盖 49.85 秒，两个 socket 均无新增丢包，系统 `RcvbufErrors` 不增长。RTP 队列最高采样值 2900800 字节（约 2.77 MiB），H.264 解码计数推进至 2299，丢帧、帧错误、硬件错误均为 0。用户目视确认正常。收尾仍为同 boot、CCTV-2 静音播放。原始记录在本地 IPTV 验收目录的 `cctv2-buffer-recovery.jsonl`，含系统调用读回和采样。

astra 判本次恢复有效，末次解码读数 2307。重开同时重置了播放和解码状态，两轮网络压力窗口未匹配，半屏原因仍待对照。现有镜像下一次换台会新建 socket，临时配置已经清理。

按用户要求将本轮配置纳入 E900 decoder 镜像。系统启动时设置 `net.core.rmem_max=8388608`，由 tmpfiles 建立现有缓冲开关。Kodi 0005 继续只在 PVR RTP 输入请求 8 MiB。新镜像待复验 CCTV-2 和北京 4K 的新开、切台、实际 `SO_RCVBUF`、队列峰值与丢包、内存及电视音画。

### 2026-12-27 续验前置核对

用户构建的 `995c40e910` 对应 GitHub Actions `51962361373`，01:49 核对仍在编译，尚无镜像产物。盒子有线可达，boot `c7241306-2667-4dcb-a261-983b1e6cbbd8`，仍从旧 USB `/dev/sda1` 与 `/dev/sda2` 运行。HDMI 1080p50、HPD 和 ready 为 1。该 boot 未装缓冲启动配置，`rmem_max=212992` 且缓冲开关关闭，因此不能用作新镜像验收。 [构建](https://github.com/QingLeiLi/CoreELEC/actions/runs/51962361373)

旧镜像开机后 Kodi 空闲，IPTV Simple 已启用但无可用频道，播放列表下载约每 30 秒失败一次。播放列表位于家中 Wi-Fi 网段，管理有线处在另一个网段。ConnMan 无线列表在同 boot 由 19 条降为 0 条，拟连接原保存网络的操作在状态复验处停止，未发送 Connect。444.429→474.557 秒观察到无线已开启，supplicant 持续 `Scanning=true`、`BSSs=0`。一次 ConnMan 扫描 24 秒未返回，449.452 秒开始的独立 ftrace 窗口没有选定的请求、驱动完成或结果事件，采集实例已清理。扫描在取证前已挂起，原始阻塞阶段未观测到。原始 `resume-*.jsonl` 保存在本地 IPTV 验收目录。

保持有线管理并确认静音后，539.948 秒只重启一次 `wpa_supplicant`，PID 3587→4324。随后发现 26 个 BSS，ConnMan 列出 20 个网络，52 秒采样内未自动关联。本轮仅向原保存网络发一次 Connect，612.353 秒读回 `ready`，622.376 秒取得 167 个频道。639.55 秒只读确认 Kodi 已自动播放静音 CCTV-2 高清，H.264 计数 768，接收 socket 累计溢出 605 次，解码三项错误累计 91。未发频道 Open，电视画面未确认。复核确认旧镜像的无线列表、关联及频道目录可手动恢复，扫描卡点与自动关联仍待定位。新版默认缓冲、北京 4K 和 OSD 检查等待完整镜像。

### 旧 USB 节目单与校时验证

在同一 USB `50646967931`、boot `c7241306`、Kodi PID 3828，只读抽查节目单，期间 CCTV-2 保持静音播放。ConnMan 同 boot 日志记录 55.056 秒发生 NTP 时钟校正。无线连接恢复后，01:51 Kodi 载入 2238 条节目，后台刷新失败时保留旧导视，01:54 加载并发布 2607 条。验证缓存含 34611 条节目、其中 112 条覆盖采样时刻，Kodi 的 EPG 库当时有 1907 条。三沙、云南、内蒙古、厦门和四川卫视通过 API 各返回 56–114 条节目。同版保留配置读回中文、Asia/Shanghai、Beijing (12h) 和原生 IPTV 自动播放选项 1。

CCTV-2 的频道表 `tvg-id` 和 `tvg-name` 都是 `CCTV-2高清`，XMLTV 对应标识和显示名是 `CCTV2`。缓存有覆盖当前时刻的央视财经节目，Kodi 对该频道返回 0 条。相同采样条件下，频道标识匹配的五个频道均能返回节目。这一轮验证了校时并恢复网络后有缓存的背景发布和入库，CCTV-2 的频道映射仍需在节目源侧核对。未检验无缓存、故意损坏／超时、即时校时重载或干净首启。蓝牙控制器可读且 Powered=yes，自然重连待验。原始记录在本地 IPTV 验收目录的 `todo-epg-readonly.jsonl`、`todo-epg-cache-audit-v3.jsonl` 和 `todo-epg-map.jsonl`。

### IPTV 恢复在线后的旧版只读基线

设备仍运行 USB `50646967931`，新 boot `0ba6e2b4`、Kodi PID 3828、`/flash` 已正常为只读，`rmem_max=212992`。在同一 boot 的 12 秒内，H.264 解码计数从 49298 到 49889，Kodi RTP socket 队列峰值 38080 字节，累计丢包 5485 和三项解码错误各 189 均未增加。随后 Kodi API 确认为 CCTV-2 高清，HDMI 1080p50。该窗口可用作旧版短时遥测参考，电视画面未确认，也未切台或测新配置。

同次抽查 167 个频道。CCTV-2 仍为 0 条，频道表写 `CCTV-2高清`，XMLTV 对应 `CCTV2`。三沙、云南、内蒙古、厦门、四川卫视标识匹配，各有 43–98 条节目。原始记录存于本地 IPTV 验收目录的 `reopened-*.jsonl`。未更改设备配置或播放。

### CCTV-2 音视频短停与异常日志

用户确认画面平时完整，报告声音和画面同时卡约两秒。取消本轮北京 4K 切换，保留原频道。旧 USB `50646967931` 同 boot `0ba6e2b4`、Kodi PID 3828，事后 20 秒内解码计数 323210→324198，UDP 接收溢出、对应 socket 丢包及解码错误均未增长。Kodi 截取的日志尾部未找到对应事件，采样未覆盖用户报告的卡顿本身。较先前同 boot 采样，RTP socket 的累计丢包由 5485 增至 27297，发生时点未对齐，不能用于归因这两秒。

decoder overlay 加入 `e900-iptv-events.service`。按 boot、Kodi PID 和单调时间汇总 Kodi UDP socket 新增丢包和采样队列峰值、解码丢帧/帧错误/硬件错误、两秒无进展及恢复，以及 Kodi 已输出的 RTP 缺包、TS 连续性、缓冲、输出停滞和解码重置。Kodi 报缓冲并附带音视频队列值时同时保存两值。异常每五秒最多一条 journal 汇总，不记录播放 URL。无进展是软件计数信号，未代表电视画面或独立的音频硬件证据。主机验证增量、切代、限频、日志轮转和镜像接入。旧镜像只做内存试跑，首次发现日志写入超过 32 KiB/s，预算调为 128 KiB 后重复 20 秒无新增事件或截断告警。新镜像服务启动和卡顿同窗取证待验。原始采样在本地 IPTV 验收目录的 `cctv2-current-stall-*.jsonl` 和 `cctv2-events-trial-*.jsonl`。

### 极简桌面按剧集聚合

旧首页向 Jellyfin 请求 `Movie,Episode` 并过滤文件夹，导致同一部剧的多集成为独立卡片。1.1.3 将首页改为 `Movie,Series`，通过 JellyCon 的 mixed 目录类型保留剧集文件夹，沿用 12 项上限与 Kodi 的默认目录导航。 [Kodi 动态列表](https://kodi.wiki/view/Dynamic_List_Content)

旧 USB `50646967931`、boot `c7241306` 的 Kodi 以只读目录 API 调用新查询，得到 3 部剧和 3 个进入季列表的入口。抽查一部剧列出 6 季，打开第一季列出 24 个播放入口。现有查询没有电影样本，三部剧均未返回海报，皮肤在此情况下使用默认封面。查询前后均为同一路直播。已通过主机镜像打包相关检查。实机首页布局、点击播放、返回、遥控焦点与模式记忆待目视验证，运行中的 `51962361373` 对应更早提交 `995c40e910`。原始记录在本地 IPTV 验收目录的 `todo-grouped-jellycon-home-mixed.jsonl` 和 `todo-grouped-jellycon-art.jsonl`。

经用户确认，在同 boot 临时替换 `/storage` 中皮肤的首页 XML 并重载，原文件备份为 `/storage/e900-todo-acceptance-50646967931/rollback/Includes_E900Home.xml`。Kodi PID 3828，主界面原为完整模式，切至极简模式后 `Container(20).NumItems` 实读 3，播放器仍报告直播会话。该临时替换覆盖首页内容，后续镜像才包含皮肤 1.1.3 版本标记。

用户确认剧集入口能正常打开。随后读回全屏 HEVC 点播，25.535→27.230 秒、硬解帧计数 647→691，三项错误均为 0。用户同时报告「看电视」和 Jellyfin 卡片会一起高亮。皮肤 1.1.4 给两处非焦点项使用同一底色，并让列表高亮层只在 `Control.HasFocus(20)` 时显示。在 USB 上备份第二次修改前的首页 XML 并重载，用户确认左右移动时只有一处高亮。现机 JellyCon 的 `forceAutoResume=true`、`jump_back_amount=15` 已读回。选中单集后，插件按已存进度续播并回退 15 秒，零进度走从头播放。多版本影片的媒体来源弹窗是独立流程。

### 隐藏 IPTV 全屏缓冲百分比

从 USB `50646967931` 的 SYSTEM 核对，`VideoFullScreen.xml` 的居中控件直接显示 `Player.CacheLevel`。按用户要求，E900 皮肤 1.1.5 对该控件追加 IPTV 直播排除条件。点播提示、手动播放菜单和实际缓冲策略沿用原行为。源码与主机检查完成后，电视目视结果仍待验。

### USB 系统分区扩容

构建 `51962361373`（`995c40e910`）已下载并校验。旧 USB 在线替换期间，正在运行的 loop0 仍占用已删除的旧 SYSTEM，空间不足。腾出空间后新版十个启动文件读回通过，但 `/flash` 重挂只读返回 busy，安装未重启。最后确认旧启动文件已恢复并校验通过，仍是旧 boot，`/flash` 最后读回为 rw。用户要求停止在线更新，设备当前离线。原始安装记录在本地 `e900-port/local/cloud-artifacts/51962361373/`。

`8fba51c379` 把 E900 decoder 的新 USB 镜像系统分区从 512 MiB 调至 2 GiB。镜像打包的新增检查读取实际 FAT 分区长度，记录 `system_partition_bytes`，容量不是 2 GiB 时停止打包。旧 U 盘未改分区。待取得新构建后核对产物和首启，确认 `/flash` 只读及两分区余量，再按 TODO 验证真实 PVR 缓冲、北京 4K 往返 CCTV-2、暂停 OSD 校准与皮肤 1.1.5。

主机分区检查已覆盖接受 2 GiB 布局、拒绝旧容量和拒绝第二分区重叠。打包还会检查 Linux 数据分区存在且未超出镜像，并记录其起点和初始容量。首次启动后 `/storage` 的实际扩容和可用空间仍以实机读回为准。

复验旧产物 `51962361373` 的实际分区表及 ext4 超级块。FAT 为 512 MiB，后续 `STORAGE` 初始分区和文件系统均为 32 MiB，当前打包保护明确拒绝该 FAT 容量。固定镜像构建脚本先创建第二分区，再写入带 `.please_resize_me` 的 ext4，首次启动由 `fs-resize` 扩展第二分区。因此新 2 GiB 镜像中的初始容量和首启后的实际可用容量分别验收。核对 `bc46211aba` 和 `58c578e9a1` 的 GitHub Actions 手动运行时均无结果，2 GiB 实际产物仍待构建。原始读回在本地 `51962361373/offline-layout-acceptance.json`。

### 刷写 USB 构建 52045982509

用户确认当前由 eMMC 启动并授权覆盖 U 盘及重启。实际读回 `/flash=/dev/bootfiles`、`/storage=/dev/data`、boot `eeef3148`。唯一可移动盘 `/dev/sda` 为 OnlyDisk，60825600 个扇区。下载 `52045982509` 的 decoder/image 产物（`b3cb345edc`，版本 `20261227034421`），校验 GitHub ZIP SHA-256、压缩镜像 SHA-256 和实际分区表。FAT 为 2 GiB，第二分区初始 32 MiB。旧 `51962361373` 的 512 MiB 镜像未用于本轮。

镜像暂存于盒子 `/tmp`，卸载 U 盘分区并确认无挂载后写入，仅打开经过身份检查的 `/dev/sda`。同步后完整读回 2185232384 字节，SHA-256 为 `b95165b2d3b8b6436dde200cd847a4e14ce0e80743a98ee2812d298c49406208`，与原镜像一致，任务退出码 0。盒子随后接受重启。首启版本、USB 挂载与 `/storage` 扩容仍待重连读回。该构建早于 `041deb3682` 的 IPTV 异常汇总服务。原始材料在本地 `e900-port/local/cloud-artifacts/52045982509/`。

重启后用户反馈黑屏。对原有线和无线管理地址的 15 轮重连未取得远端状态，尚不能确认已进入 Linux 或从 USB 启动。保留现场，本轮未再重启或拔盘。离线读镜像 FAT BPB 和根目录，旧 512 MiB 产物为 FAT16，新 2 GiB 产物为 FAT32，二者均使用 MBR 类型 0x0c。新版根目录包含预期引导文件，构建的 FAT 文件读回亦通过。FAT 类型变化只记为一项可对照差异，尚无电视启动阶段或 U-Boot 证据归因。原始对照见本地 `52045982509/fat-boot-comparison.json`。

用户随后确认开机，原有线地址返回新 SSH 主机密钥。将新指纹仅固定到本次验收会话后只读核对，boot `9ce3d01b`，运行版本 `21.3-Omega_devel_20261227034421`。USB `/dev/sda1` 为只读 `/flash`，分区 2 GiB，文件系统剩余约 1.78 GiB。`/dev/sda2` 为 `/storage`，已扩大至 56623104 扇区，文件系统剩余约 26.39 GiB，首启扩容标记已清除。Kodi active、HDMI 1080p50，`rmem_max=8388608` 且 PVR 缓冲开关存在。真实 RTP socket 容量及播放待验。先前黑屏持续时间及阶段无现场读回。原始记录为本地 `52045982509/postboot-new-key.jsonl`。

### 新 USB 的 IPTV 验收前置

同 boot `9ce3d01b`、Kodi PID 3842，首启配置读回为中文、Asia/Shanghai 和 `skin.e900.simple`，时间格式设置读回 `regional`，实显待验。PVR 缓冲上限 8388608，开关存在。PVR 数据库有 0 个频道，节目表缓存尚未生成，读取现有配置确认节目源 TCP 超时。路由走 eth0，无线未关联，Kodi 空闲且无活动硬解。已请用户保持有线管理并恢复原 IPTV 所用 Wi-Fi。恢复后先核频道列表和可靠画面参考，再测实际接收缓冲；本轮未切台或改变设备配置。原始记录为 `52045982509/firstboot-*.jsonl`。

同 boot 的首次向导连接页未列 Wi-Fi。只读确认 `wlan0` 存在、Wi-Fi 已开启，supplicant 在发起扫描前已为 `Scanning=true`、BSS 和 ConnMan 无线服务均为 0。802→814 秒的一次 ConnMan 扫描未返回，终止等待的客户端后状态相同。保持有线且确认无活动硬解，837.76 秒后只重启一次 `wpa_supplicant`，PID 3646→4525。842.16 秒扫描结束，D-Bus 返回 23 个 BSS，ConnMan 列出 17 个网络。用户需在向导选原 IPTV 网络完成首次关联。原始记录为 `52045982509/wifi-*.jsonl`，复现的首扫卡点仍未捕获。

用户再次报告向导没有 Wi-Fi 列表。同 boot 到 1816.76 秒，无线仍开启且未关联，D-Bus 回到 `State=scanning`、`Scanning=true`、BSS 0，ConnMan 无线服务也回到 0。此前的 17 个网络只是短暂恢复。首扫驱动为普通扫描设置 10 秒超时，supplicant 的普通 nl80211 扫描另有 10/30 秒兜底，ConnMan 等待 supplicant 的 ScanDone 后更新列表。现有轮次无卡住那次扫描的请求和完成轨迹，不能确定卡在固件完成、netlink 通知还是 supplicant 状态。保留本次故障，不重复重启服务。读回在 `52045982509/wifi-list-*.jsonl`。 [驱动扫描](https://github.com/CoreELEC/uwe5631-aml/blob/c9621e32c743ed37bdb54a60f8aa8b329b4bb56f/WIFI/cfg80211.c#L1610)

持续 TODO 验收启动后，原 boot `9ce3d01b` 的 2565.80 秒仍复现空列表。取样前后 supplicant 都是 `Scanning=true`、BSS 0，ConnMan 无线服务 0。同窗只读执行 `iw dev wlan0 scan dump` 成功返回内核缓存 25 个 BSS，最近一条距取样约 2.7 秒。说明内核当时仍保存新鲜的无线观测，但缓存不证明挂起扫描已完成、已发 netlink 通知或被 supplicant 消费。本轮没有发起扫描或重启。下一轮需同窗核对驱动完成或超时、nl80211 结果和 supplicant ScanDone；原始记录见 `52045982509/wifi-stuck-layers-*.jsonl`。

同 boot 再做两段隔离 ftrace 被动观察。第一段 2630.87→2667.24 秒未命中所选普通扫描请求、完成或超时函数，内核缓存仍得到新结果。第二段加入驱动实际的 `sprdwl_report_scan_result` 和 `cfg80211_inform_bss_data`，2700.17→2724.42 秒两处各命中 78 次，内核缓存读数为 23→0→26→0→23；supplicant 始终 scanning、BSS 0。普通与计划扫描完成、驱动超时及 netlink 结果发送函数均未命中。两段 trace 无丢失并已清理实例，未发起扫描、重启服务或切台。证实故障窗仍有无线结果帧送进内核，所观察的完成链没有推进。采集开始前已在故障态，尚不知挂起的原请求是否曾完成或为何未退出。下一轮先从正常参考开始，观察首次重新变空的边沿，关联扫描请求、驱动完成/超时和用户态回调。原始记录为 `52045982509/wifi-passive-{trace,report}-*.jsonl`。

下一轮在同 boot 先启用隔离 ftrace 和 D-Bus 消息头采集，再单独重启未关联的 supplicant，PID 4525→4715，保留网线并确认无活动硬解。三轮均有 ConnMan 的 Scan 调用、nl80211 请求、固件完成、`cfg80211_scan_done(aborted=false)`、nl80211 结果发送和 supplicant 的 ScanDone 消息。内核请求到完成依次约 3.43 秒，前两轮结束后 D-Bus 恢复 inactive，BSS 达 26、29。第三轮内核于 2835.44 秒发出结果且同序出现 ScanDone，但到 2862.25 秒 D-Bus 仍为 scanning，保留 28 个 BSS，期间未见第四个所选内核扫描请求。该轮已抓住「收到完成后仍显示扫描中」的边沿，尚未看到 BSS 再降到零。下一步核对 ScanDone 的布尔结果、supplicant 的 Scanning 属性通知及二者的发布顺序。D-Bus 仅记录消息头，未读消息正文，ftrace 无丢失并已清理。证据在 `52045982509/wifi-recovery-trace-*.jsonl`。

加采 D-Bus 布尔值和计划扫描函数，复现于同 boot、supplicant PID 4827。前两轮普通扫描均 `ScanDone=true` 后 `Scanning=false`。第三轮也收到了 `ScanDone=true`，随后约 4 毫秒发布的 `Scanning` 已是 true。独立的重叠 trace 在同一时点（内核 3001.454 秒）捕获 `nl80211_start_sched_scan → sprdwl_sched_scan_start`。至该实例收尾未见 `sprdwl_sched_scan_done`、`cfg80211_sched_scan_results` 或停止通知；窗口内驱动上报扫描帧与内核写入 BSS 各 149 次，supplicant 保留 27 条结果并持续 scanning。两实例均无丢失并清理。纠正上一轮的候选解释：普通扫描已正确收尾，状态立即再次变成 true 与转入计划扫描相吻合。尚需确认计划扫描为何没有结果/停止通知，以及最终列表清空的时点。下一步优先对照只禁用 supplicant 扫描卸载、保持普通扫描和其它配置不变。证据为 `52045982509/wifi-dbus-transition-*.jsonl` 与 `wifi-scheduled-observer-*.jsonl`。 [计划扫描状态设置](https://w1.fi/releases/wpa_supplicant-2.10.tar.gz)

同 boot 对照只临时禁用 wlan0 的扫描卸载。有线、固件及播放状态保持，先确认空闲和故障态；仅重启一次 supplicant 至 PID 5057，通过受限本地控制套接字读回 `disable_scan_offload` 从 0→1。3184→3253 秒普通扫描完整执行四次，均收到 `ScanDone=true` 且随后转为 `Scanning=false`。上一轮在第三轮之后进入计划扫描，本轮计划扫描入口零命中，最终保留 25 个 BSS，无 trace 丢失。临时 systemd 覆盖及 trace 实例已清除，当前进程内选项 1 保留供用户联网，重启服务会恢复原默认。对照支持绕开计划扫描可以恢复列表，尚不解释固件为何缺少完成通知。本轮未关联 Wi-Fi 或开始播放。原始记录为 `52045982509/wifi-offload-compare-*.jsonl`。

无线 0010 纳入 decoder profile，将 `skyworth,e900v21c` 的驱动能力限制为已在本机验证可用的普通扫描。E900 不发布固件计划扫描的能力，其它板型走原分支。已验证补丁适用于固定驱动加无线 0001–0009，并在主机用实际能力代码核对 4.9/5.x 分支、板型和固件能力矩阵。它将已验证的回退持久化，固件缺少计划扫描完成通知的原因仍未确定。ARM 编译、出厂向导、反复普通扫描及关联待新构建验收。旧 USB 的临时对照同 boot 后续仍读到 17 个 ConnMan Wi-Fi 服务，但无线未关联、PVR 频道为 0，节目源路由仍走 eth0。等待用户选原 IPTV 网络。原始记录为 `52045982509/wifi-after-fallback-*.jsonl`。

同一临时回退进程运行期间，后续读回 18 个无线服务，仍未关联，PVR 0 个频道，节目源路由走 eth0。为绿闪和半屏验收准备并在新版空闲态试跑同窗采样，绑定 boot、Kodi PID、版本及 boottime，独立记录 UDP 队列、解码器和 HDMI 的读取时点。3468.39→3472.39 秒 Kodi 无活动硬解和直播 socket，HDMI 1080p50、HPD/ready 均为 1，可用作首播前状态。待关联及建立目视正常参考才执行切台。原始读回为 `52045982509/iptv-visual-idle-*.jsonl`。

用户确认已关联 Wi-Fi。同 boot `9ce3d01b`、Kodi PID 3842，节目源路由切到 wlan0，仍保留有线管理。首次采样从无直播硬解进入 3840×2160 HEVC 50 fps，Kodi 新 UDP socket 端口 2000/2001。后续 3548.01→3562.78 秒读回 167 个频道，60 个样本中硬解决码帧 1090→1830，三项错误和 UDP 接收溢出均无新增，队列峰值 20160 字节，HDMI 保持 1080p50、HPD/ready 均为 1。自动开台的频道名与电视画面待用户确认，实际 socket 容量未读回。未发送播放或切台命令。原始记录为 `52045982509/iptv-after-association-*.jsonl` 和 `iptv-auto-4k-*.jsonl`。

继续只读核对同 boot 自动播放。当前多播组在现有 M3U 中唯一匹配 `CCTV4K超高清`，用于标识当前自动开台参考，北京 4K 两个频道尚未试播。导视数据库中央视财经、北京 4K 两频道和旧版 5 个匹配对照频道均无节目，未生成已验证缓存。独立 XMLTV 地址未设置，但 M3U 头部有 `x-tvg-url`。Kodi 记录 XMLTV 更新失败并保留旧导视，主机读回确认此次空缓存无内容可留。随后在盒子上向 M3U 指定的 HTTPS 源做独立读取，得到 HTTP 403。该响应只对应本次独立请求，尚未取得 Kodi 请求的 HTTP 状态。当前无切台和配置变更。证据在 `52045982509/iptv-current-channel-*.jsonl`、`iptv-epg-*.jsonl`、`iptv-guide-http-*.jsonl`。

用户确认电视显示中央 4K。3773.85 秒经现有 Kodi 本机事件入口执行一次只读 JSON-RPC，确认同 boot 当前频道 13 `CCTV4K超高清`、HEVC 3840×2160、speed 1、音量 0。未启用 Kodi Web 服务。下一轮切台已准备条件检查、切换前 UDP/解码/HDMI 取样及有界 `SO_RCVBUF` 读回。先等用户明确确认当前画面完整且无绿闪/卡顿，再执行中央 4K→CCTV-2，一次开台命令后等目视结果；北京 4K 另轮。切台脚本仅通过语法检查，未执行。证据在 `52045982509/iptv-kodi-readonly-*.jsonl`。

同一中央 4K 会话补录 45 秒稳态（boot `9ce3d01b`、Kodi 3842、原 RTP inode 102214）。3859.70→3904.47 秒的 180 个样本中，HEVC 帧计数 16736→18982，UDP 接收溢出与三项解码错误均为 0，主 RTP 队列峰值 20160 字节，HDMI 1080p50、HPD/ready=1。无线仍关联、节目源走 wlan0、频道数 167。该轮通过软件稳态观察，电视画面和实际 socket 容量仍待验，未执行切台。原始记录为 `52045982509/iptv-cctv4k-steady-1798365419.jsonl`。

### 中央 4K 切北京 4K HDR

HDMI 恢复后的 boot `2cd0b637`，同一 USB `52045982509` 的 Kodi 进程 4572 再次自动播放中央 4K。用户确认画面正常并同意切台，先切北京 4K HDR 以建立 TODO 往返试验的 4K 端参考。保留原有隔离开关关闭，现场音量为 0，脚本确认静音后只发一次频道 13→79 的 Open。1433.072 秒发出请求，1433.993 秒返回 OK，结束时只读确认北京 4K HDR 与静音。此轮使用短时 `strace` 校验 socket 的实际接收容量，可能影响进入稳态的时间。

新 RTP 数据 socket inode 24020，端口 8001，实读 `SO_RCVBUF=16777216`。队列从 1434.244 秒的 8960 字节增至 1435.744 秒约 9.47 MB，1437.244 秒首次采到队列装满和丢包。到 1439.744 秒累积溢出 8623 次，随后出现新会话首批解码帧，1444.494 秒首次采到该解码会话错误增长。Kodi 的 `Creating Demuxer` 与 `Creating video codec` 相隔约 5.54 秒，期间记录硬解约 5.02 秒无帧并进入刷新分支。内核在有效新帧前也记录了多次 HEVC 实例重建。此轮先观测到收包队列积压和溢出，晚于溢出的解码错误不足以归因为硬解先故障。停在北京 4K 的 12 秒稳态采样中新增约 590 帧，无新增接收溢出或解码错误，HDMI 1080p50、HPD/ready=1；还需电视侧确认。

若要区分真实起播积压与 ptrace 开销，下一轮优先在同一对频道和相同配置下，建立同 boot 中央 4K 正常参考，再去掉 ptrace 重复一次相同方向；读取新 RTP inode 队列、系统 UDP、解码与现有阶段日志，比较队列首次抬升、满载和首帧。当前内核未启用 `CONFIG_INET_DIAG`，本轮的 16 MiB 读回只适用于已识别的 socket。若无正常参考、频道不符、遥测缺失或画面异常，停止并保留现状；换台恢复需要用户确认。若不再复现，保留这两轮作为取证扰动的对照。原始记录为 `52045982509/iptv-beijing-cut-*.jsonl`、`iptv-beijing-steady-*.jsonl` 和 `iptv-cut-readonly-preflight-*.jsonl`。

### 北京 4K HDR 往返 CCTV-2

用户确认中央 4K 切北京 4K HDR 时画面正常，并要求用分辨率有变化的频道验证。沿用 boot `2cd0b637`、版本 `52045982509`、Kodi 4572、静音、1080p50 HDMI 和隔离开关关闭。两轮均不挂 ptrace。北京 4K→CCTV-2 只发一次 Open，1642.248 秒发出、1642.925 秒返回 OK；H.264 1920×1080 首批帧出现在 1644 秒后的采样，RTP 队列峰值 598080 字节，UDP 溢出和解码错误均无新增。Kodi 起播中记录一次 `OutputPicture - failed to configure renderer`，用户确认画面无半屏、绿闪或明显卡顿。

按用户要求从此正常参考一次切回北京 4K HDR。1672.557 秒发出、1673.078 秒返回 OK，Kodi 从创建 demux 到创建 HEVC codec 约 1.06 秒。出画前内核先重建 H.264，再建立 HEVC，1674.36 秒首次采到新 HEVC 帧计数。新 RTP 队列峰值 4733120 字节、无接收溢出，HEVC 3840×2160 帧计数 7→632，三项解码错误均为 0，HDMI 模式与连接状态在采样窗口稳定。这次用户目视整幅画面被压缩到一半、闪了一下自行恢复。半屏能在此轮零接收溢出及零解码错误计数下出现。两方向都看到旧 codec 类型先被重建一次，因此仅凭重建事件无法归因。

没有再次切台或重启。1704 秒读取恢复后的静态状态，视频源 3840×2160、crop 四边为 0、axis 为 `36 23 1875 1057`；1761 秒软件缩放参数显示完整 3840×2160 源窗。它们晚于用户确认的瞬态，无法说明异常帧的几何状态。随后用户在同一静音 4K 会话报告又闪两次，颜色未确认。事后 12 秒无新增 UDP 溢出或解码错误；日志近窗有数次 DI tasklet 20 ms 提示，未对齐用户目视时点。之后 1819.41→1854.41 秒的 280 个样本中，软件缩放参数、源尺寸、轴、裁剪和输出模式均一致，PTS 持续更新。125 ms 的采样间隔可能漏掉单帧变化，且该窗口没有对齐的用户闪动报告。

保留当前频道。下一轮需用户确认，以同样 1080→4K 过渡建立画面正常对照，提前采集软件源窗、缩放目标和当前帧，并核对现有 RDMA 提交记录器的有效容量和批次，再用同一观测法覆盖一次异常。若异常帧附近的提交几何改变，优先追第一个错误参数的来源；若软件快照相同且记录完整，仍需核对所选写入与实际显示的对应。若未复现、窗口溢出或无有效对照，保留结果后停止。原始记录为 `52045982509/iptv-cctv2-*.jsonl`、`iptv-beijing-return-*.jsonl`、`iptv-half-screen-*.jsonl` 和 `iptv-beijing-flash-*.jsonl`。

用户指定先补日志，排查顺序为半屏、缓存溢出、闪屏。同 boot 再次报告闪动后，2233.30→2261.30 秒的 224 个只读样本几何、裁剪和 HDMI 模式均无变化，PTS 持续更新。这段采样晚于目视报告。随后短开现有 playback 记录器 3 秒，4499 行无溢出，可解码普通 RDMA、OSD 批次和两端的 jiffies 标记，随后已冻结。该次稳态没有命中活动帧读回，不能以此证明 MIF/PPS 的实际寄存器值。原始记录为 `52045982509/iptv-geometry-on-flash-*.jsonl` 与 `iptv-display-window-calibrate-*.jsonl`。

已在 0038/0041/0043 的现有有界记录器中加入源帧几何。在非 fake 帧切换及调用 VD1 DCU 两处记录 provider session、帧编号和宽高，沿用记录器内的 jiffies 与行顺序，同时间线对照已有 PPS 调用以及源窗、比例、输出尺寸的 RDMA 表项和完成记录。帧编号并非跨 provider 唯一，RDMA 完成记录也不证明每个写值已生效。主机测试覆盖 1080→2160、记录器关闭及 fake 帧。新日志待 ARM 构建再上机。半屏试验维持 HDMI 1080p50、静音和当前缓存配置，先建立 CCTV-2 正常画面，切回北京 4K 时记录一轮并确认画面。重点比对旧帧还在时是否已准备新几何、或新帧已交接而旧几何仍在。如果几何直到冻结仍不能对应有效画面，保留证据并停止归因。

云端主机预检的 VD1 调用测试曾因旧桩缺新增帧字段和记录器接口而编译失败。测试已跟进固定内核源码及实际补丁链，覆盖 VD1 几何载荷、调用顺序和 VD2、空帧、fake 帧、记录器关闭分支。该项及三项关联播放检查本地主机通过，云端重跑待验。

下一次 decoder 构建一起带上缓存和闪屏取证。FFmpeg 0002 在大缓冲 UDP 接收 socket 打开时复用已有 `getsockopt(SO_RCVBUF)`，记请求值、实收值、本地端口与 Linux inode，用 inode 和端口关联 Kodi 的队列峰值、首次看到的累计丢包和后续增量。首见已丢包单独记，时间戳表示采样时点。这样无需给播放器挂 ptrace。当前缓冲配置沿用 16 MiB 实收目标。

IPTV 观察器每秒保留一组最近 12 次采样，覆盖当前 Kodi 进程的 UDP、解码尺寸/计数、renderer 配置失败和无帧超时提示、HDMI mode/HPD/ready。用户报告稳播闪动时执行 `systemctl kill --kill-who=main --signal=SIGUSR1 e900-iptv-events.service`，把这段历史和收到标记的 boottime 写入 journal，另与内核已有 HPD 和视频事件对齐。用户报告时刻可能晚于实际闪动；秒级观察只能给出上下文，单帧显示仍需已有短窗 RDMA 记录及目视确认。缓冲补丁已在原版 FFmpeg 6.0.1 检查应用，观察器主机对照覆盖 inode 匹配、首见丢包、增量、HDMI 状态变化和 12 个样本上限。Kodi 的日志留存和设备取证待新 USB 验证。

已用本地验收汇总脚本 `52045982509/check-iptv-cut.py` 复跑旧实测和新 USB 稳态记录。旧版 `getsockopt` 的 16 MiB 读回能关联两个 socket inode，新版稳态的 20160 字节只标为采样队列峰值，未取得容量的 socket 保留未知。缺采集结束标记或缺明确开台应答的样例均拒绝。等待中央 4K 目视确认，未执行切台。

同 boot 空缓存的导视线程 5236 在 17:52:48、17:56:02 和 17:59:43 连续报告更新失败，之前同线程可见多次传输超时；导视库仍为 0 条。现行后台代码在失败后按单调时钟等待两分钟再重试，这不含单次下载内部的传输重试时间。Kodi 日志未读到 HTTP 403，早先 403 仅属于独立请求。本轮未修改节目源或中断播放。证据见 `52045982509/iptv-epg-retry-*.jsonl` 与 `iptv-guide-kodi-errors-*.jsonl`。

### 电视开机后的短暂黑屏

用户报告电视刚打开时短暂黑屏。当前仍为 USB `52045982509`，但 boot 已变为 `2cd0b637`，与此前 IPTV 参考不同。该 boot 的晚接记录在 421.25 秒首次看到 HPD=1，但 EDID 全零；426.91 秒 HPD=0，428.84 秒重新 HPD=1，EDID 已读出。监控在 431.89 秒请求 Kodi 恢复，距第二次 HPD 上升约 3.05 秒。Kodi 停止耗时约 18.22 秒，第一次重启报 `Unable to create GUI`，systemd 重试后于 459.55 秒启动成功，新 PID 为 4566。按日志从第二次 HPD 上升到该次服务启动约 30.72 秒，用户的开机和电视实际出图时点未对齐。734 秒只读回 HDMI 1080p50、HPD/ready=1、EDID ok。已确认检测本身只占数秒，后续退出和 GUI 重试占更长时间。保留当前播放状态。原始读回为 `52045982509/hdmi-tv-on-*.jsonl` 和 `hdmi-recovery-service-events-*.jsonl`。

### 绿闪的历史参考

将用户报告绿闪后采集的 boot `eeef3148` 与刷写前设备读回对齐，确认当时运行 eMMC 旧版 `20261211070055`，并非新 USB。画面已恢复的 15 秒内，H.264 解码计数 289583→290314，UDP 接收溢出维持 165，解码三项错误维持 11，HDMI 1080p50。Kodi 尾部唯一匹配的 HDMI 事件早于此次采样约 95 分钟。这段采样只作为恢复态参考，未覆盖绿闪或半屏发生时刻。原始读回为旧 IPTV 验收目录的 `green-flash-1798360793.jsonl`。

同 boot 的 `kodi.old.log` 确认 4504 进程已成功初始化 Mali EGL 1.4 并选中 AML windowing，随后 `eglCreateWindowSurface` 失败，报 `EGL_BAD_ALLOC`。下次启动使用同一 EGL 版本并成功创建 1920×1080@50 的 GUI。420–465 秒内核片段有帧缓冲释放日志，未见对应的 Mali/CMA 分配失败或 OOM，不能将 EGL 返回值直接归因为内存不足。首个 Kodi 的退出耗时仍缺按阶段记录。保留这一对失败/成功参考，下轮需对齐 HDMI 稳定、fbdev 状态、原 Kodi 关闭阶段及恢复进程 surface 创建，避免仅缩短检测等待。原始记录为 `52045982509/hdmi-gui-failure-*.jsonl` 与 `hdmi-egl-resources-*.jsonl`。

现机补读同 boot 的内核 journal，成功进程 4572 在 journal monotonic 468.271 秒提交首次 GUI EGL swap，距第二次 HPD 上升约 39.43 秒。可见画面时点仍待电视侧对齐。启动报告里的 100.103 秒对应该 boot 原进程的首次提交。原始读回为 `52045982509/hdmi-recovery-swap-*.jsonl`。

同轮的 Kodi 日志发生了两次轮转，最初进程的退出阶段已被覆盖。decoder 镜像新增 Kodi `ExecStopPost` 取证，在下次启动前从当前日志末尾读取最多 128 KiB，只把退出和 EGL 建窗相关的固定消息、服务调用 ID、退出结果及 hook 的 boottime 写入该 boot 的 journal。仅在 HDMI 监控请求结束原进程、或首个替代进程退出失败时采集。Kodi 日志行自带墙钟时间和线程号，hook 的 boottime 单独解释。主机验证了常规退出不采集、原调用证据、替代调用失败、过期日志和有界过滤。待新 USB 验证 hook、原进程退出阶段和失败调用。下轮先取得连接电视后的正常 GUI 对照，再做一次同电视的无屏启动与晚接，核对调用 ID、HPD/EDID、退出阶段及成功调用的 GUI swap，等用户确认可见画面后判定恢复。如果没有复现延迟或 EGL 错误，保留对照并停止该轮。

### Kodi 解码状态查询

固定 Kodi `acc0fc66bc` 的 `CAMLCodec::GetBufferLevel()` 与 `GetPicture()` 会忽略状态查询结果，直接使用结构体里的填充量或比例。Kodi 0010 区分缓冲未知并暂停继续投喂，已预缓冲的解码器仍允许非阻塞出帧；仅在成功读回且比例非零时更新显示宽高比。主机执行实际缓冲函数和比例分支，验证查询成功和失败但写入看似合法结果两种情况，补丁可应用于固定源码。完整 AddData / 非阻塞出帧回归、ARM 构建和设备待验。此缺陷独立于电视开机黑屏，也没有同会话证据将它归因为绿闪或切台半屏。 [固定源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDCodecs/Video/AMLCodec.cpp#L2607)

### 离线白盒审查 A11-01

沿 gpu-aml 固定源码审查 Mali Utgard probe。主机原函数确认 `gpu_mux` 启用失败会被时钟函数返回为成功，源码另确定 DT 映射、节点引用及后续失败清理存在缺口。旧 scaling 和 GPU 数据故障注入只证明调用方行为。修复前还需核对 PM、thermal 与模块级 sysfs 回调寿命。本轮未改驱动，设备离线，USB 验证顺序见 TODO。 [A11-01](soc-gxlx2/A11-01-KODI-GPU.md#2026-12-27-utgard-probe-资源审查)

温控失败路径独立修复进入 decoder 的 Linux 0095 和 gpu-aml 0001。主机通过冷却设备注册成功、错误指针、NULL、ID 分配失败和单项注册失败的对照，ARM 和开机验证待做。绑定后的温控句柄、全局回调、`dev.type` 与 `mpgpu` 仍需按生命周期分别收敛。 [温控注册失败处理](soc-gxlx2/A11-01-KODI-GPU.md#温控注册失败处理)

gpu-aml 0002 将 `mpgpu` sysfs 限定到 DT 设备的成功绑定期间，主机验证了 class 和属性注册失败回收。另从 USB `50646967931` 与 `51962361373` 实际模块确认 runtime PM 启用调用及回调已编入，不能按 IKCONFIG 缺少 `CONFIG_PM_RUNTIME` 来排除。继续核 runtime 引用、时钟、DT 资源和温控回调的清理顺序。 [SYSFS 与 PM 复核](soc-gxlx2/A11-01-KODI-GPU.md#模块级-sysfs-与成品电源管理复核)

gpu-aml 0003 已保留早期 DT 和时钟 probe 错误及重试语义。主机对照覆盖资源分配失败、`-EPROBE_DEFER`、`-EIO` 和成功重试，早期失败未新增寄存器映射或启用 PM。后段仍需核对 PM 域引用、内部失败清理和温控回调撤销。 [早期 probe](soc-gxlx2/A11-01-KODI-GPU.md#早期-probe-错误传播)

gpu-aml 0004 修复广播单元初始化失败时遗漏的 PM 引用释放，主机对照覆盖正常和 18 个失败阶段。成品 DT 两个 GPU cooling 节点均启用，完整解绑还需撤销厂商温控缓存和全局回调，待具备运行验证条件后单独处理。HEVC DMC 候选已按 media 0001–0009 重跑，补测证实移除 bit8 也会收紧无超时的 idle 等待条件。先补正常 reset/drain 的 bit4 idle 同轮证据，候选暂不进默认构建。后续离线继续 reverse EOTF 合同。 [Mali 清理](soc-gxlx2/A11-01-KODI-GPU.md#后段资源清理复核) · [HEVC DMC 复核](soc-gxlx2/A7-01-HEVC-DMC.md#2026-12-27-当前补丁链复核)

反向 EOTF 已有 Linux 0074，现行补丁链主机测试确认 NULL 重放现有曲线，显式 HLG 更新缓存并消费命令，关闭不改缓存。该白盒项已完成，色彩与实际提交待上机，未引入重复补丁。 [反向 EOTF 复核](soc-gxlx2/A4-07-CACHE-RESTORE-REVIEW.md#2026-12-27-现行-decoder-复核)

### 新 USB 的首页与直播节目单

USB `52045982509`、boot `2cd0b637`、Kodi 4572，内置 `skin.e900.simple` 1.1.5，无用户皮肤覆盖。实际镜像的首页内容按电影和剧集查询，已核对直播缓存百分比的排除条件和两个字体集的 Arial。Kodi 时钟标签显示「下午 11:14」。经用户同意，从静音北京 4K 打开完整首页，通过其「极简模式」入口切换；API 确认主窗口、极简设置及电视入口焦点，用户看到「看电视」和「Jellyfin 影视」，后者列表为空。23:16:26 的 Kodi 日志显示 `Unable to find plugin plugin.video.jellycon`，用户插件目录未见 JellyCon 或其配置。该轮未验联网目录、剧集聚合实显或点播。

用户同时报告首页闪动。当时 Kodi 仍在后台播放北京 4K，事后读取 HDMI 1080p50、HPD/ready=1，截取的内核日志有未对齐目视时点的 DI 调度提示，未定位到服务原因。用户随后同意停播。3384.72 秒 Kodi 接受一次 Stop，3400.22 秒确认已无活动播放器，仍在同一极简首页并静音。原始记录为 `52045982509/todo-ui-*.jsonl`、`todo-home-empty-flash-*.jsonl`。

3424.10→3454.13 秒空闲观察期间，120 个样本均无活动解码器、HDMI 1080p50、HPD/ready=1，Kodi 服务主 PID 4566，用户确认该窗口没有闪动。确认有后台播放和停播的两种条件；一次空闲窗口无法判定闪动来自系统服务或具体视频模块。原始记录为 `52045982509/todo-idle-menu-flash-*.jsonl`。

3511.73 秒通过未聚焦控件发送点击，未切换首页；改走上、右、确认后，3530.80 秒确认完整首页设置生效。切回极简时脚本等待结果超时，3578.01 秒独立只读确认极简首页、电视入口焦点、播放器空闲且静音。双向状态读回通过，未重启测试。

皮肤 1.1.6 在 Jellyfin 列表原位内联显示加载、空列表或缺少插件的提示。加载状态沿用 `Container(20).IsUpdating`，空态持续到列表或插件状态改变。生成镜像的首页 XML、提示位置、显示条件和插件入口通过主机检查；测试后段缺 settings 固定源码。新提示实显待构建验证。

同 boot 直播期间，22:29:22 与 22:29:50 的 Kodi 日志两次显示已加载 2263 个节目条目；后续 XMLTV 刷新多次超时。只读回查仍有 480453 字节 XMLTV 缓存，数据库有 2197 条、覆盖 27 个导视 ID，采样当时 27 条节目在播。确认此轮已有节目数据在重复超时后继续可用；未确认新缓存的最初取得时刻或每次发布的网络响应。原始记录为 `52045982509/todo-live-epg-*.jsonl`。

### 极简首页的看电视入口与返回

仍为 USB `52045982509`、boot `2cd0b637`、皮肤 1.1.5。从静音、无活动播放器且「看电视」获焦的极简首页开始。经用户确认后执行一次确认键，4029.67 秒 Kodi 已选择上次观看的北京 4K HDR，4045.44 秒确认 3840×2160 HEVC 播放及全屏视频窗口；用户确认画面正常。再执行一次返回键，4073.82 秒确认回到极简首页，焦点回到「看电视」，同频道在后台静音播放。入口起播和返回路径通过，重启记忆、无频道分支和实际缓存提示仍待验。原始记录为 `52045982509/todo-next-preflight-*.jsonl` 与 `todo-ui-tv-*.jsonl`。

## 历史证据

最近实机原始材料按 run `50529545185` 保存在 `e900-port/local/cloud-artifacts/50529545185/`，包括 `live-ffmpeg-stage-timing-20261220.jsonl`、`hdmi-hpd-live-replug-20261220.log`、`jellyfin-dqbuf-getpicture-gap-20261220.log` 和 `jellyfin-demux-start-log-burst-20261220.txt`。完整轮次、不同镜像基准和已经撤销的试验见 [Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md)。

旧云端构建和本地实验采集的保存范围见 [本地构建产物保留说明](LOCAL-ARTIFACTS.md)。
