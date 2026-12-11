# eMMC 构建 48551440081 的 HDMI 热插拔和 IPTV 取流

2026-12-11。源码 `39434f743d`，系统版本 `20261210130407`，boot `b3368491-bcec-4388-8718-5669209baf10`。内核、initramfs、板 DTB 和 SYSTEM 成套更新并读回，旧组备份到 `/storage/e900-validation-48551440081/backup`。保留用户配置和 ENV。软重启后从 eMMC 启动，无 HDMI 时 Kodi 等待显示能力约 60 秒，随后启动且 JSON-RPC 返回 pong。

## HDMI 热插拔

| 内核启动后秒数 | 观测 |
| --- | --- |
| 635.228 | HDMI 插入事件 |
| 635.351–635.438 | EDID 解析、VIC16 配置、HDMI 接收端识别 |
| 637.203–645.766 | `kodi-aml-hdmimonitor.service` 触发的 Kodi 停止阶段 |
| 645.887–647.494 | Kodi 第一次重启，PID 4973。AML 窗口路径已初始化 EGL，检查分辨率 16 后 `eglCreateWindowSurface` 返回 `EGL_BAD_ALLOC`，进程退出。 |
| 649.642–652.654 | systemd 自动重试，PID 5029。检查同一分辨率 16，Mali-450 GLES 初始化成功，提交第一个 GUI 帧。 |

两个退出点均有 `osd_release open_count=1`，这一时段未看到同期内核 OOM/CMA 分配失败。首帧时间是软件提交点，电视物理亮屏时间未量测。后续白盒对照同模式下 Kodi stop/destroy 与 AML/fbdev/Mali 的 native window 所有权、fb0 引用、EGL surface 与缓冲区的创建/释放顺序。复现时按 PID 抓取第一次失败和紧随的成功，定位实际失败的 ioctl 或分配返回值。单条 `open_count` 或 EGL 返回码不足以区分资源生命周期和分配失败。

## IPTV 播放失败

同 boot，IPTV Simple 加载 181 个频道。开机后热插拔重启的 Kodi 在 08:18:36 自动打开 CCTV-1 高清 `rtp://239.3.1.129:8008`。建立 demux 等待约 30 秒后报 `OpenDemuxStream - Error creating demuxer`。后续在 eth0 和 wlan0 同时绑定各自地址加入上述组播，6 秒各收 0 个包。

当前 eth0 `192.168.31.11`、wlan0 `192.168.31.102`，两个接口都在普通家庭 LAN。此前接光猫 IPTV 专口的阳性对照，eth0 获得 `192.168.1.5` 并收到同频道数据。接回已验证的 IPTV 网络后先重复收包，再做隔行 DI 和画面验收。本次卡在输入阶段，未取得 0067 播放结果。

### 接回 IPTV 专口后的首播

用户接回 IPTV 专口，仍为同一个 boot。eth0 重新获得 `192.168.1.5`。固定 CCTV-1 从 eth0 实收 3258 个包、4,326,624 字节（4 秒）。静音从 PVR 打开 channelid 44，确认启动 H.264 硬解。保留 `bypass_all=0`，短时开启限流 DI trace 后恢复原值。

- uptime 1103.706828：首提交 seq1，ready0，`intr=812c0000`。
- uptime 1103.713272：约 6.44 ms 后收到首个完成 IRQ，完成位为 3，`intr=812c0003`，高位 mode2。
- 后续提交 seq2–4 的 ready 递增到 3，采样寄存器持续为 mode2，trace 内 timeout=0。两次 IRQ 计数读数由 1 到 126，CCTV-1 仍在播放。

这确认该频道默认 DI 路径首帧中断到达和连续交付。电视实见画面、另一隔行频道、Stop/Play 与退出回菜单仍待确认。

### 电视实看异常

用户报告 CCTV-1 持续蓝、灰、红闪烁，端到端画面验收失败。在同 boot、同频道原播放中只读采样，约 2 秒内 H.264 frame count 7010→7112，drop/frame/hw error 各保持 15，DI pre_irq 6756→6856。HDMI 启动播放时从 1080p60 切到 1080p50（VIC31），采样时 HPD/ready=1、12-bit YUV444 SDR。播放初期内核另有 H.264 帧序号丢失日志。计数和 HDMI 就绪只证明各阶段仍在推进，像素正确性待验证；本轮无同步下游像素快照。

下一对照先保持同一频道、默认 DI、色深和色彩格式，只比较 1080p60 与当前 1080p50。需用户在电视前确认并授权，记录实际模式、画面和解码/DI 计数。如果两个模式均闪，再按阶段取源节目和 SoC 输出证据。此次未重播、改模式或改寄存器。
