# A5-04 晚接 HDMI 的模式探测与 Kodi 窗口恢复

2026-12-10。重新检查 12 月 5 日故障当时归档的 Kodi 与内核日志。Kodi 日志的 Git revision 与项目 pin 一致，为 `acc0fc66bc6af69c31a93c5d17e36900343263b7`。[精简日志、归档哈希与主机脚本对照](../evidence/a5-04-kodi-hotplug-20261210/boot-and-wait.json)

| 同一 boot 的内核时间 | 观察 |
| --- | --- |
| 17.369–78.838 秒 | 启动等待约 61 秒。随后 Kodi 进程 4026 启动，探测失败，GUI 报 1280×720，Display 模式字符串为空。 |
| 799.125–799.459 秒 | 首次晚接触发 plug-in，EDID 全零，驱动填充默认 VIC 并配置 1080p60。 |
| 804.168–804.256 秒 | 第二次 Kodi 服务启动，能力等待约 10 毫秒就完成。旧归档没有该次等待实际读到的 bytes，也没有能确认是谁发起重启的 systemd journal。 |
| 805.136–806.935 秒 | 再次 plug-out，启动期间两次请求 `custombuilt` 均被 vout 拒绝。进程 5216 的 Kodi 日志再次出现探测失败与 1280×720 默认状态。接着 plug-in，重新读出实际 DTD，包括 VIC 16。 |
| 806.942 秒起 | 驱动开始重配 1080p60，同一进程 5216 记录首个 GUI EGL swap，随后 HDMI IP 配置结束。故障快照仍显示 Kodi 720p@0 和应用全黑。保持接线再手动重启才恢复正常窗口与电视菜单。 |

此前只知道手动重启能恢复。本次确认在故障现场之前**已经发生过一次 Kodi 重启**，且第二次探测落在接收端状态变化窗口。不能据进程重启把它归因给现有监控 unit，也不能从单次读到有效 EDID 推出 Kodi 已重建图形状态。[现场恢复对照](../evidence/hdmi-late-connect-20261205/README.md)

## 从 EDID 到 EGL 的条件

- 内核 `hdmitx_get_edid` 读取、有限重试并解析 EDID。空 EDID 可以填四个默认 VIC，`show_disp_cap` 根据 rxcap 生成文本，也可输出 `null edid`。plug-out 会清 rxcap，前一次非空读值可能在下次探测前失效。
- `aml-wait-for-dispcap.sh` 只检查用户或系统文件有无非空白内容。主机运行实际脚本的五组对照确认，`null edid`、默认 VIC 列表和有效模式均立即通过。空列表重复 61 次后超时并在无用户 `disp_add` 时生成 `/run/disp_add`。当前 Kodi pin 的 AML 探测读取用户目录的 `disp_add`。本仓库未找到把该临时文件接到实际探测输入的消费者，不能把它算作有效 fallback。[AML 探测及模式转换](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/utils/AMLUtils.cpp#L469-L586)
- `CWinSystemAmlogic::UpdateResolutions` 独立读取可选模式和内核当前模式。只有枚举列表中找到等价项才替换 `RES_DESKTOP`。空列表时记录失败，单独读到内核模式仍无法靠这段代码替换桌面条目。EGL 窗口重建另经 `CreateNewWindow` 检查模式/立体/分数刷新率，重建 surface 并绑定 context。内核发布 HPD 或完成一次 EGL swap 都不代表这些步骤重新执行。[分辨率表](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/windowing/amlogic/WinSystemAmlogic.cpp#L226-L288) · [EGL 窗口入口](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/windowing/amlogic/WinSystemAmlogicGLESContext.cpp#L67-L166)
- 该 pin 的 `aml_set_display_resolution` 把目标模式与当前 `custom_mode` 直接比较，命中就写 `custombuilt`，相等判断未排除两个空串。现场确有 `custombuilt` 被拒绝，但日志没记录当时两个字符串，保留为独立候选。字体文件存在，字体失败与空桌面模式同现，因果未测。[设置模式源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/utils/AMLUtils.cpp#L588-L648)

## 验收停点

沿用同一显示器、线和模式。先留接线启动正常参考，再分别对照无 HDMI 开机后接入和运行中重新拔插。采同次 HPD/EDID、可解析模式列表、内核 mode-set 结果、Kodi PID 与窗口状态、应用截图和电视画面。若列表稳定前重启，先把启动等待与一次性恢复时序修到能区分临时 EDID；若稳定后仍遗漏刷新，再追 Kodi AML 的运行时事件入口。若应用图像已正常而电视仍黑，另查 PHY/AVMUTE。当前没有完整运行时调用覆盖，不能断言 Kodi 在所有事件下均无重枚举入口。

本轮文档和证据提交，无设备复测。晚接 HDMI 修复仍在 TODO。下一阶段白盒从 A6-01 开始，审普通 H.264 的 Canvas、微码和提交路径。0067 实机验证仍独立安排。

## decoder 镜像晚接恢复时序

镜像监控在 Kodi 启动后检查 HPD、ready、当前输出模式及能力列表。初次已具备可用输出时直接退出。若初次未就绪，等当前模式出现在能力列表，且模式与列表保持一致。驱动报告 EDID 正常时连续采到三次才排队重启一次。EDID 未通过但有可用回退模式时，要求连续九次。状态丢失或模式、列表变化会重新计数。保留用户配置的 `disp_cap`，空列表和 `null edid` 不算可用模式。

主机从镜像 overlay 取实际脚本，覆盖 HPD 先于 EDID、中途拔插、模式变化、旧电视回退、用户覆盖和已接线启动。真实 HDMI 以及电视出图仍需实测。`EGL_BAD_ALLOC` 对应的窗口创建失败和 BL33 到 Linux 的首次接管仍单列验证。


## 显式无 HDMI 启动试验

USB 50529545185 的 Kodi 时钟对照两次进入 `start-pre`，`aml-wait-for-dispcap.sh` 在 HPD=0、ready=0、用户与系统能力列表均空时等待约 61 秒。decoder 的启动策略现支持在服务启动前放置 `/run/e900-fast-headless-kodi`，允许能力列表仍空且 HPD 与 ready 明确为 0 时结束两秒等待，沿用原脚本的回退步骤。两秒内 HPD 拉高、任一状态缺失、用户已提供能力列表或未放置标记时，继续原行为。标记只在当前 boot 有效，默认关闭。这样可在无显示器调试时加快软重启，并把机器是否能从晚接 HDMI 恢复留作独立验收。

使用实际安装版本 U 盘、实机节点和隔离的临时输出测试新脚本，耗时 2.04 秒，未重启 Kodi。实机 `ready` 带 CRLF，检查已接受空白而仍要求状态值为 0。主机测试覆盖默认 61 秒、HPD 在宽限期拉高时继续等 EDID、ready 已置位、节点缺失和用户覆盖。编译缓存只清 Kodi。下一版要测 Kodi 完整启动、晚接恢复以及正常接线启动，当前 USB 服务仍用原脚本。

## 同一 boot 内 Kodi 无屏重启后再插 HDMI（2026-12-20）

USB 50529545185，boot `883b5afa-2915-4421-bc72-058aa2579a09`。systemd 实读显示 HDMI 监控进程在该 boot 约 15.120 秒启动、15.206 秒成功退出。启动期 HDMI 在约 1.319 秒已有有效模式，满足监控脚本的立即退出条件。monitor 由 `kodi.target.wants` 拉起，unit 只有 `After=kodi.service`，因此 Kodi 在同一 boot 内单独重启时没有重新启动 monitor。

Kodi 20:06:55 开始等显示能力，超时后 20:06:57 无屏启动。PID 25523 的窗口创建日志记录请求为 1280×720、0 Hz，最后一条 `CreateNewWindow` 在 20:07:34。内核在 41538.521 秒识别插入，41544.503 秒断开，41546.233 秒再插入，随后取得有效 EDID 并配置 VIC 31、1080p50、YUV444 12 位。读到 HPD=1、ready=1、AVMUTE=0、vid_mute=0，VSYNC 每秒增加 50。Kodi 进程没有变化，热插拔后没有窗口重建日志。Kodi AML 窗口代码可枚举模式和重建 EGL surface，本轮没有看到运行中的 HDMI 插入触发这条路径。

用户按方向键后，Kodi RPC 仍可读到确认对话框，屏保已退出。截屏前后均为 `System.ScreenSaverActive=False`、`System.DPMSActive=False`，Kodi 应用截图仍是全黑，和此前截图逐字节一致，SHA-256 为 `5ce63c6f2b0bc3843f9401a15e0a51248a2e4b1ac96fbf60fc84fb2fd16fa7d5`。fb0 当前页也采到全黑。原图位于 `cloud-artifacts/50529545185/hdmi-black-kodi-awake-20261220.png`。

已确定现有一次性监控漏掉同一 boot 内后来出现的无屏 Kodi 进程。应用层已采到黑色，电视端是否另有问题仍待显示对照。最小因果验证是在同一线和当前 1080p50 下，仅在 EDID 已稳定时重启 Kodi 一次，同时核对新窗口日志、应用截图和屏幕。验证前未关对话框、未重启、未写 HDMI 参数。源码修复应关联每次 Kodi 进程启动时的显示状态，并只对已确认无屏启动、后来取得稳定显示的该进程执行一次恢复，避免正常热插拔循环重启。

22:20:54 用户授权后仅重启 `kodi.service`。boot ID 未变，前后内核模式均为 1080p50。Kodi 由 PID 25523 变为 29705，22:21:09 日志显示成功建立 1920×1080@50 窗口，随后自动进入 IPTV。应用截图已恢复有内容，用户确认电视画面恢复。原图 `cloud-artifacts/50529545185/hdmi-after-kodi-restart-20261220.png`。本轮验证了在稳定链路上重建 Kodi 可以恢复该原场景，监控生命周期修复仍待实施和晚接复验。

## 持续监控和恢复范围

decoder 的 Kodi unit 随每次启动记录 systemd Invocation ID 与显示状态，并拉起 HDMI 监控。Amlogic HDMI 驱动通过 `hdmitx_set_uevent(HDMITX_HPD_EVENT, 0/1)` 对 `amhdmitx0` 发布 `KOBJ_CHANGE`，环境字段为 `hdmitx_hpd=0/1`。监控订阅内核 uevent，空闲阻塞等事件。订阅后读一次 HPD，覆盖 Kodi 启动到监控订阅之间已经接入的情况。正常有屏启动后的拔插由原有驱动和 Kodi 处理。

无可用显示启动后接到插入事件，开启最长 30 秒的稳定检查。模式须出现在能力列表中并保持一致，EDID 正常连续采样三次，回退模式连续九次。收到拔出事件立即取消当前检查。确认原 Kodi 实例仍活动才排队一次重启。恢复引起的下一次 Kodi 启动如果正遇到接收端重新协商，仍不重启第二次。

主机使用安装脚本产出的实际 overlay 验证内核事件过滤、空闲阻塞、订阅竞态、正常拔插、同 boot 后续无屏重启、EDID 时序变化及恢复期间 HPD 抖动。仍需打包后实测无屏启动接回、正常拔插及恢复期间插头抖动。

在当前盒子上用隔离进程订阅内核事件并确认可读到真实 HPD 与模式，systemd 255 对新 unit 的离线检查通过。5 秒空闲试跑消耗 2.721 毫秒 CPU（单核口径约 0.054%），测试进程峰值 RSS 为 9332 KiB，其中包含 Python 与测量脚本。

用户在运行中的 USB 50529545185 拔插 HDMI。被动监听从内核 `amhdmitx0` 依次收到 `hdmitx_hpd=0`、`hdmitx_hpd=1`，间隔 5.420 秒。插入事件时 HPD/ready 已恢复为 1，模式保持 1080p50、Kodi PID 始终为 29705。驱动记录从 `plugin` 到 `rc=0` 约 178 ms，该时间是驱动配置耗时。用户确认电视画面恢复。原始记录 `cloud-artifacts/50529545185/hdmi-hpd-live-replug-20261220.log`。本轮验证了真实事件和正常会话拔插，事件驱动恢复尚待无屏启动复测。
