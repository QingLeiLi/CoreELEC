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
| CCTV-2 稳态与切台 | 已确认一次 RTP 序号缺口、时间戳约 3 秒跳变、音视频队列用尽。同次会话本地 socket 累积溢出 4189，缺少事件前后计数。 | 独立验证卡顿、切出残帧、半屏和闪色块，按同一会话采样。 |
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

729.989 秒确认静音、音量 35，729.994 秒 Kodi 接受停止直播，730.261 秒前内核已释放 H.264 解码器。首个包装在 1 秒检查未确认 idle 时退出，未发送 `Player.Open`。重新核对到 idle 后，于 747.032 秒只发送一次 JellyCon `Player.Open` 并获 `OK`。日志记录 JellyCon Python invoker 启动、`DialogBusy.xml` 打开，此后 RPC 未给出有效播放器状态，未见硬解实例或 `E900 VOD queue`。813.642 秒原 Kodi PID 3842 收到 SIGSEGV，systemd 自动重启，盒子 boot ID 不变。崩溃线程是 Kodi GUI 主线程，栈顶为 `CGUIInfoManager::GetMultiInfoBool`，调用途经图片控件可见性更新和 `CGUIDialogBusy::WaitOnEvent`，下层是等待插件解析。现有证据定位到起播前的 GUI 崩溃现场，具体条件与触发因素待独立审计。

用户看到短暂黑屏、Kodi 菜单恢复、右上角导入进度由约 96% 跳回 10% 以下，随后看到 CCTV-2 播放。886.056 秒同 boot 遥测确认 H.264 1920×1080 直播解码已恢复，音量 35、静音状态在进程重启后为 false，逐包日志关闭。HDMI 读回仍为 HPD=1、ready=1、1080p50。保留恢复现场，未重播、未切台。本轮 Jellyfin 无有效影片参考，0008 命中、首播画面、暂停、恢复、跳转和后续 IPTV 回归均未通过验收。CCTV-2 已恢复的观察只记录为现场状态。

证据在本地 `e900-port/local/cloud-artifacts/50646967931/todo-acceptance-20261226-jellyfin/`，含首次包装日志、打开与采样 JSONL、systemd 退出日志、崩溃主线程及恢复读回。盒子上的原始报告 `/storage/.kodi/temp/kodi_crashlog_20261226213649.log` 已复制到该目录并核对 37,688,310 字节。留待复核 GUI 栈与导入时间线，审计后再决定第一项如何恢复执行。

## 历史证据

最近实机原始材料按 run `50529545185` 保存在 `e900-port/local/cloud-artifacts/50529545185/`，包括 `live-ffmpeg-stage-timing-20261220.jsonl`、`hdmi-hpd-live-replug-20261220.log`、`jellyfin-dqbuf-getpicture-gap-20261220.log` 和 `jellyfin-demux-start-log-burst-20261220.txt`。完整轮次、不同镜像基准和已经撤销的试验见 [Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md)。

旧云端构建和本地实验采集的保存范围见 [本地构建产物保留说明](LOCAL-ARTIFACTS.md)。
