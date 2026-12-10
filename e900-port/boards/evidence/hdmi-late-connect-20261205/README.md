# HDMI 后接时 Kodi 全黑：单轮恢复对照

补审发现，在本页记录的手动恢复之前，故障现场已经出现一次 Kodi 服务重启，其探测窗口与 HDMI 再次掉线重合。[完整同 boot 时序](../../soc-gxlx2/A5-04-KODI-HOTPLUG.md)

日期：2026-12-05；boot `90c5eb80-56b7-412f-8152-e2af97d974a2`。
实机：CoreELEC 21.3-Omega_devel_20261204061256，Linux 4.9.269。
有线管理地址 192.168.1.5，Wi-Fi 192.168.31.102。

## 观察及唯一有效恢复动作

- 用户插入 HDMI 后全黑。Kodi active；HPD=1、ready=1、内核输出 1080p60hz、AVMUTE=0、vid_mute=0、OSD enable=1。这些配置不证明有效像素输出。
- RPC：Home/Estuary，无播放；最初屏保激活，Back 后屏保退出仍黑。
- Kodi 报告 1280×720 @ 0.00 Hz；日志 UpdateResolutions: ProbeResolutions failed，并有所有皮肤字体及 arial.ttf 加载失败。字体文件实际存在，尚未证明失败原因。
- 退出屏保及单独 ReloadSkin 都未恢复；三张应用截图 SHA256 同为 5ce63c6f2b0bc3843f9401a15e0a51248a2e4b1ac96fbf60fc84fb2fd16fa7d5，图像全黑。
- 经用户允许，保持 HDMI 接入，仅执行 systemctl restart kodi。RPC 恢复 1920×1080 @ 60.00 Hz，新启动日志未见上述分辨率探测/字体错误；实际查看截图已为完整菜单，用户随后明确确认“好了”。
- 未重启盒子、未切 HDMI 模式/色深，未改配置或寄存器。磁盘 /storage 仅用 1%，可用内存约716MiB。

## 结论与下一步

本轮支持 Kodi 启动时分辨率探测失败及后接 HDMI 后显示状态未正确恢复的方向；不是已经证明某个函数为根因。应用截图全黑与恢复对照使排查优先转向 Kodi 初始化/热插拔恢复，而非先改电视 PHY 或视频硬解。应用截图不是物理 HDMI 回采，不能独自排除并存的输出故障。

下一只读白盒：追分辨率探测失败后的默认 resolution 初始化、图形缩放/字体加载，以及热插拔通知是否重新枚举模式并更新当前 graphics context；核对已有 hdmimonitor 服务覆盖。后续修复需分别验证开机前已接 HDMI、无 HDMI 启动后接入、正常拔插；不得把本轮重启恢复当源码已修复。

原始日志/配置归档在仓库外 coreelec-audit/hdmi-late-connect-20261205/before.tgz，包含用户配置，不提交。before.png 为退出屏保后，after.png 为重启 Kodi 后。
