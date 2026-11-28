# build296 HEVC / 启动 / UHS / WOL / eMMC 验证

2026-11-29，用户明确要求执行HEVC SDR与全程接HDMI启动，并重新纳入UHS、WOL、eMMC验证；随后确认人在设备旁、能按提示断电恢复。这取代此前对本轮WOL实测的暂缓，但不授权任意eMMC覆盖或自动连续进行需观察的实验。

基准为USB build296，boot680fd2d2、临时media-before-WCN配置仍保留。eMMC禁用，内核含0051/0052、不含0053。SD取出备用。

## 顺序和判据

1. HEVC SDR：同已验H.264彩条内容转HEVC Main、8bit yuv420p、BT709 limited、720p30、60秒；码流VUI与容器标记一致。先首播，用户确认后活跃Stop再重播。每次取实际vdec及画面反馈，下一阶段前回到菜单。
2. HDMI全程接好的软重启：明确HDMI不拔，记录新boot、开机HPD、OSD rearm/完成计数、OSD service是否already-completing、Kodi和用户菜单。随后另一次安全关机、用户断电再上电；不得把软件重启写成冷启动。
3. UHS：包含0051/0052的新内核已具备条件。先保持50MHz只开放SDR12/25（不运行CMD19），记录debugfs `/sys/kernel/debug/sdio/ios`真实timing/clock/voltage意图及无线通信。成功后才考虑SDR50/104调谐，失败保存日志、恢复普通SD高速；不叠加WOL测试。原DT/三个入口先备份，试验结束恢复默认入口，SD救援仍保留。
4. WOL：先回普通50MHz默认DT和稳定菜单。确认有线link、wol=g、wakeup=enabled、MAC02:c9:28:d4:bc:8f。先保持供电的mem休眠，主机定时发送UDP Magic Packet，核对同boot resume日志/SSH/菜单与USB根恢复；若不醒，停止发送、请用户按提示断电恢复。真正poweroff唤醒另立试验，不把在线发包/ethtool返回当作唤醒通过。
5. eMMC：本构建没有0053；正常DT保持disabled。厂商初始化可能写调谐/key，不能只启用DT就称只读。需要包含0053的配套新构建，再用独立探测入口和e900_emmc_probe_ro=1先只读备份；当前不修改或安装eMMC，不能为赶进度绕过该前置。

## 已准备与当前结果

- 软件基准SDIO debugfs：clock50MHz、actual49.8MHz、timing2 SD high-speed、4bit、signal_voltage软件显示3.30V。
- WOL Supports=ug、Wake-on=g、wakeup=enabled、有线link up；sys/power/state支持freeze/mem。实际唤醒未验。
- HEVC片源元数据见[media-provenance.json](evidence/build296/extended-regression/media-provenance.json)，文件放/storage/videos/Test-HEVC-SDR-720p-60s.mp4。新文件第一次Player.Open因目录缓存未识别返回Invalid params，刷新Files.GetDirectory后返回OK，第一次失败请求没有实际播放。
- HEVC首播amvdec_h265，720p30，235帧、drop/frame/hw错误0，用户确认“正常”。经授权矩阵继续活跃Stop/replay，RPC记录Player.GetActivePlayers含video、Stop OK、Open OK；第二次168帧/错误0，画面待反馈。
- UHS SDR25@50 DTB已由完整当前board DT离线派生并逐属性核对，仅暂存在/storage/e900-build296/hevc-boot-uhs-wol/，尚未激活。

后续结果逐项补记，不把准备完成写成实机通过。

## HEVC画面确认与软重启开始

活跃Stop/replay硬解168帧/错误0的那次用户没注意画面，未记目视通过。用户明确要求再播后，第三次HEVC播放返回OK，用户确认“正常”；结合首播反馈，HEVC首播及再次播放画面正常，活跃Stop那一轮仅有软件/硬解证据。随后保存状态、停止播放、读回HDMI HPD=1，执行用户已授权的全程接HDMI软重启，等待新boot/菜单。没有切换UHS或休眠。

## 全程HDMI软重启日志

新boot0e9bd81b-174d-4693-afa5-5b32fec16647，HDMI1.107s plugin，OSD1.397s replay status2，约18.99s SYSTEM补偿already-completing（1089→1096），Kodi自动active。仅初始swapper约8ms提示，未出现前次无HDMI时的fbset/platform_init约1秒连串超时。等待用户菜单确认后再冷启动，不以软件日志替代画面。

用户确认全程HDMI软重启菜单“正常，但是有点慢”。已保存systemd/单元monotonic耗时，不将主观慢直接归因缓存或U-Boot。按已授权冷启动步骤sync/poweroff，请用户断电约10秒、保持HDMI/USB/有线再上电；尚未收到冷启动结果。

## 冷启动及SDR25对照开始

用户完成真实断电上电，新boote00faaa2-651f-4d53-8077-87fee3f685b5，随后确认菜单正常。HDMI1.104s plugin，OSD1.402s重放status2，约10.85s SYSTEM补偿already-completing（570→577），amstream255/WCN498和Wi-Fi重连保持。systemd计时：软重启Linux起算至target20.120s，冷启动11.309s；二者不含U-Boot且target不等于菜单首帧，不能从此承诺整机启动耗时。

用户确认可继续UHS后，准备/激活SDR25@50MHz独立DTB，原三入口备份于`/storage/e900-build296/hevc-boot-uhs-wol/uhs-sdr25-50m/previous`。控制脚本prepare/activate/restore均不自己重启；本次activate成功后才执行已授权reboot。频率、内核/SYSTEM、无线电源引脚及major临时修复不变，下一步检查新boot标记、真实ios与无线通信。若协商失败即停本矩阵，先恢复普通高速基准，不叠加WOL。
