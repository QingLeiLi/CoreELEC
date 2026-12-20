# eMMC启动链与两次安卓标：当前只读检查

2026-12-03，boot42370926，运行68570169。未重启、未写ENV/BL/显示寄存器。当前[公开ENV](evidence/boot-chain-20261203/environment-public.json)直接只读/dev/env首64KiB且CRC通过；[启动日志](evidence/boot-chain-20261203/current-boot.txt)来自同boot。旧11-28 USB启动结论不可直接当当前eMMC耗时。

## 当前路径

ROM/DDR/厂商BL → preboot(init_display安卓图、升级检查、storeargs、switch_bootmode、IR更新检测) → bootdelay/bootcmd → SD探测/USB探测 → start_emmc_autoscript → raw boot分区分三次读取Image/initrd/DTB → booti → Linux/HDMI与OSD接管 → initramfs/platform_init → 挂载SYSTEM → load_splash/CoreELEC图 → systemd → OSD检查 → Kodi。

bootdelay具体在preboot前后时点未由本机串口证明，不据此拼精确时序。Android系统没有参与正常CE启动；同一张引导图可在HDMI断连重同步或OSD接管后再次可见。用户看见“安卓标→黑→安卓标→CE标”不能单独证明两次boot/reset，黑屏/第二次图的精确时间尚未采集。

## 本次明确发现

1. **模式交接不一致**：真实ENV hdmimode=1080p50hz、outputmode=576cvbs；CE命令行vout=1080p60hz,en。内核0.614s记录get vic31/1920x1080p50hz，1.350s实际config vic16。确有50→60配置变化；可以解释一次链路重同步，尚未与用户看到的每次黑屏逐帧对应。不能把ENV里的576cvbs直接称为HDMI实际576输出。
2. **引导图内存交接参数也不一致**：ENV fb_addr=0x3d800000，CE命令行logo=osd0,loaded,0x3dc00000，Linux预留FB区域从0x3dc00000开始。仅为参数事实，尚未证明U-Boot实际bmp目的地址/运行时重定位/保留内容，禁止直接改地址或认定第二次logo由此造成。ENV display_layer=osd1和命令行osd0也需先核对两端命名约定，不能凭名字相差1判错误。
3. **存在可测的引导前等待**：bootdelay=1；cold_boot分支执行try_auto_burn=`update 700 2000`；IR检测带200000参数；随后mmcinfo、usb start及usb0..3找s905_autoscript。具体单位/实际退出耗时尚未核实，不能将参数直接相加称节省秒数。用户要求外部介质救援优先，保留该顺序。
4. **当前Linux阶段已较旧基线快**：systemd-analyze为kernel7.092s+userspace6.462s=13.554s；所谓kernel时间包含initramfs，不包含ROM/BL，也不是菜单首帧。hwdb服务已因条件不满足跳过，不再重复优化旧3秒重建问题。
5. **早期OSD已有进展**：4.713s内核replay，4.961→4.977s platform_init启用fb0/停用fb1，没有旧版此处各约1秒等待。晚期OSD服务仍占901ms，但结果already-completing，IRQ514→521，仅检查未写恢复寄存器；其中有Python/多次文件与进程读取开销，不是全部固定sleep。保留故障兜底，若优化应先做轻量同等健康判断，不能直接删服务。
6. 当前boot出现一次eMMC CRC/-84并调rx0→1，另线待定位。不能为启动测速跳过fsck或以更高eMMC频率掩盖稳定性问题。

## 下一步按收益与可验证性排序

- 先做**输出格式交接**单变量：保持加载/救援顺序、BL与OSD恢复不变，对齐U-Boot HDMI模式和CE1080p60；需确认本BL init_display对hdmimode/outputmode两变量的取用，避免误改CVBS/无效变量。只改当前Linux模式会破坏对照，不能当已完成开机改动。新旧启动日志核对VIC转换是否消失，用户确认黑屏次数/显示正常。
- 记录从上电到菜单的视频时间边界，与同boot Linux日志对齐；U-Boot无日志就不虚构其单项读取耗时。确认本BL是否有timer/time/gettime或可用计时命令后，再安排一次性入口记录加载耗时。
- 对冷启动update检测、SD/USB探测分别计时再决定是否缩短；不因总等待长就砍救援。bootdelay1→0最多是这一项的收益，优先级低于查实际长等待。
- logo内容换成CE可统一外观，但本身不等于提速；保留HDMI/OSD初始化，不能把init_display整段删除作为“隐藏安卓标”。FB地址/层编号交接须先白盒确认，不盲改。
- 晚期OSD健康检查901ms为次级优化候选，必须保留独立完成计数判据与真正异常时原恢复路径；单独构建/对照，不与本轮PHY挂起补丁混成同一个因果试验。

当前只完成研究与记录，没有改变盒子的启动行为。需要新启动画面对照时先等用户方便，再执行。

## 2026-12-16 备份 BL33 与 ENV 离线复核

盒子关机。本轮以离线提取的 BL33 和 run 49114068739 的本地 AML 公开 ENV 为样本。两份 BL33 逐字节相同，SHA256 为 `70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66`。历史实机回读和本地生成包是两类证据，本轮未读关机盒子的当前分区。早期 BL 计时和电视实际画面时间仍待实测。

- **冷启动 USB 烧录等待。** 本 BL33 的 `update` 注册入口在 `0x104bba0`。第一个参数进入初始连接计时，第二个参数存为 `identifyWaitTime`。在 `0x104ba54` 按连接状态分别读取两项，并用 `0x10a1494` 取毫秒计时。普通 `cold_boot` 中的 `update 700 2000` 首先有 700 ms 初始连接阈值。2000 ms 是另一阶段的识别阈值，不能将二者相加作为每次固定等待。先用保留主动 `update` 分支的较短初始阈值做一次对照，并实测 Windows 枚举和烧录入口。
- **自动引导倒数。** `0x100a26c` 读 `bootdelay`，`0x100a2c8` 在每轮按大于 4 ms 的阈值结束输入轮询，轮询间隔约 1 ms。这个厂商版本的 `bootdelay=1` 对应约 5 ms 的轮询窗口。设成 0 会跳过该输入轮询，收益很小。
- **外部启动和回退。** 保留 SD、USB、内部 eMMC 的顺序与最后的 `storeboot`。`factory_reset_poweroff_protect`、`upgrade_check`、`switch_bootmode`、`irremote_update` 有恢复条件。内部启动成功时会构造自己的 bootargs，前置 `storeargs` 仍为前置分支和回退提供参数。四次 USB FAT 探测可在实测确认无 USB 存储时做条件跳过，保留已插介质的扫描能力。
- **10 秒级体验要分开测。** 本地 AML 的厂商默认 `hdmimode` 与 `outputmode` 为 `720p50hz`，内部 Linux 参数为 `1080p60hz`。早期实机 ENV 的 HDMI 默认值为 `1080p50hz`，不能直接当成本地包的值。对齐显示模式适合作为独立黑屏间隔对照，保留 `init_display` 的 OSD 初始化。eMMC 三次读取合计约 31.50 MiB，先计实读和命令开销，再判断是否值得合并读取。
- **电源固件。** 已有 BL30/BL301 改动走电源和唤醒链路，保留 BL2 DDR、BL31 PSCI 和 BL33 主引导。本轮没有改变它们或 ENV。

优先实测冷启动 USB 烧录等待和 SD/USB 扫描。每次只改一项，随后验收无外部介质启动、SD/USB 救援、Windows 烧录入口和 WOL。

## 2026-12-17 避免 USB 已枚举时再次重启控制器

当前 U 盘启动日志在 Linux 0.612 秒读到 720p50，约 1.28 秒配置 1080p60，与本轮电视记录一致。留存 BL33 的显示初始化命令在调用 `hdmitx hpd` 后执行 `vout output $outputmode`，内置默认 `outputmode` 和 `hdmimode` 均为 `720p50hz`。U 盘的旧脚本在后期才将内核参数设为 1080p60。当前这个 USB 镜像只暴露 SD 和 SDIO host，无法读取 `/dev/env`，因此本轮未确认实机持久 ENV 来源。修改 U 盘脚本时保持显示参数。

BL33 SHA256 `70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66` 的 usb 命令匹配 `start` 后从 `0x1018644` 进入，先调用 `0x1018e4c` 停掉已启动的控制器，再通过 `0x1019c80` 重新扫描与枚举。外层从 USB 读到脚本时已有可用 USB，旧 U 盘脚本无条件 `usb start` 会重复这些操作。新脚本先从已有枚举读齐三件套；设备未就绪或读取失败时，保留一次原来的重扫重读；仍失败即恢复原 bootargs 并返回。运行成功由内核命令行 `e900_usb_scan=reuse` 或 `rescan` 区分。主机测试覆盖已有设备、尚未枚举、首轮 DTB 读取失败以及两次失败，均未写入持久环境。

现场以同 U 盘、同电视、同软重启触发方式验证。读回原 USB 脚本并保存回退，再只替换 `s905_autoscript` 作为试验；若看不到期望的命令行标记，先确认入口实际来自哪个文件。保留原有 SD/USB 探测顺序、内部回退和烧录模式。耗时以重启请求、Linux 第一批设备日志和同 boot GUI 事件对齐，另记电视是否仍切换模式。

U 盘试验已更换 `s905_autoscript` 并回读，候选 SHA256 `23e808034fb3747a9cb33bb1fe2cade4c0aae6fd8a069e4bb82a2e4948f3618d`。原脚本保存在 U 盘 `e900-s905-before-usb-reuse` 和本机私有备份目录，SHA256 `64b513355fab88e6c654109e51b739027add63147dd9de1eb5a31f0ea6a9a7c3`。当前 U 盘已恢复只读挂载，Kodi 仍在运行。候选尚未软重启验证。

USB 复用实机通过一次。boot `fea7f133-3d6b-4033-87de-f7563b30613c`，SSH 经 192.168.1.5 恢复，`/flash` 和 `/storage` 仍为 SDA1/2，内核命令行 `e900_usb_scan=reuse`，用户确认进 Kodi。Linux 4.06 秒切根、12.03 秒启动 Kodi、22.51 秒提交首个 GUI 帧，较上轮 18.35 秒更晚；磁盘检查 1.80 秒。以旧系统 OSD 释放事件和新 Linux 时基粗对齐，间隔从约 26.5 秒降到约 22 秒，单次结果且没有 U-Boot 内部计时。此次关机尾段本身由约 10 秒增至约 31 秒，不能将此轮软重启总时间当成 USB 枚举收益。

### 早期 HDMI 模式缓存

USB 复用不改变 HDMI。用户仍见 720p50、黑屏、1080p60，随后 CoreELEC 标志、黑屏和 Kodi。新 boot 的电视能力表中 `1080p60hz*` 是首选，`720p50hz` 也支持。若固定使用当前电视，应保存桌面模式 `1080p60hz`，不要在 IPTV 以 50 Hz 播放时覆盖它。缓存要由 BL33 在 Android 图出现前读取并应用，且应保留显示器更换或 HPD/EDID 异常时的探测回退。U 盘脚本加载时第一次画面已经输出，Kodi 的分辨率保存更晚。现行 U 盘 DT 无 `/dev/env`，真实持久 ENV 来源和是否覆盖默认输出仍待核对。先验证同电视 preboot 使用 1080p60 的单变量方案，再决定是否增加动态缓存。

### 1080p50 开机与播放自动匹配

U 盘脚本将 Linux 启动参数设为 `vout=1080p50hz,en`。initramfs 的 Amlogic 平台接管使用该参数，Kodi 配置为 `DESKTOP` 时从当前 Amlogic 输出构建桌面模式。Kodi 的刷新率设置保留启动／停止时匹配（值 2），没有限制可选模式的白名单。源码在新用户配置中也显式选择值 2。预期 50 Hz IPTV 在首页与播放之间维持 1080p50，24 fps 影片可按电视和 Kodi 的可用模式切换，停止后回到 50 Hz。更换格式时仍可能发生 HDMI 重同步。

当前电视能力表包含 1080p50 和 1080p24。已将 50 Hz 候选写入当前 U 盘 `s905_autoscript`，回读 SHA256 `278bef2c70491d385b98da36674e9b5450483e03cb961ad71c18d328e01b0d1f`。旧 1080p60 脚本备份为 `/flash/e900-s905-before-1080p50`，当前播放未被中断。U 盘脚本晚于 BL33 第一次显示初始化，本次未改早期 Android 图的 720p 输出。实机验收依次确认同 boot 命令行和首页 1080p50、同台直播启停保持 50、已知 24 fps 影片可切换及退出恢复。

### 内部启动图和 1080p50 实机写入

用户切换到 eMMC，boot `1a35ceaf-fe0e-47b6-a46f-8b5217bfbb98` 确认内部 MPT 访问及 `/dev/bootfiles`、`/dev/data` 挂载。用户见到一排小 Android 图，留作下一次重启的画面对照。实盘原 logo 与 AML 基准 SHA256 相同，写入只替换三项正常开机图像素和容器 CRC 的 CoreELEC 资源。读回 11,039,328 字节，SHA256 `d672f5404a35ea7f564966dee161d6ef4762ddc0cfe592239dcd4c9d0f7b50de`。

在原环境 64 KiB CRC 校验通过后，将 `hdmimode` 与 `outputmode` 从 720p50 改成 1080p50，并将内部 Linux 启动脚本中唯一的 `vout=1080p60hz,en` 改为 1080p50，使早期与接管模式一致。环境读回 CRC 和字段比对通过，SHA256 `2f62a72ffed101fafd7035b777dd2abef39ffe3e35e5ed48d3e11ff66c61c531`。保留 U-Boot 二进制、其它 ENV 字段、救援顺序和 Kodi 自动匹配。用户已有整盘备份，未额外保存实盘副本。待同电视重启实测早期输出、图案是否重复和 Linux 接管。

重启验收 boot `499b0cd8-be4c-4b6c-b910-e73de6ef1a92`。内部启动参数为 1080p50，HDMI 在 Linux 0.599 秒识别到 1920×1080p50、1.283 秒配置 VIC 31，实际输出 1080p50，Kodi 正常运行并于 16.09 秒提交首个 GUI 帧。开机图内容、是否有重复小图和肉眼黑屏窗口等待用户目视反馈。

再次软重启 boot `7d000753-9e59-4469-9824-204594649905`。用户目视确认三次 CoreELEC 图均显示 1080p50，其间黑屏，最后 Kodi 可见；最长黑屏估算约 12 秒，尚无画面对齐时间戳。内核 0.526 秒请求清除 HDMI AVMute（驱动日志值 1），0.604 秒识别 1080p50，1.330 秒重新配置相同 VIC 31，3.913 秒 OSD RDMA replay，4.43–4.71 秒 initramfs 接管帧缓冲，5.37–5.54 秒加载 CoreELEC splash，11.86 秒启动 Kodi，15.951 秒提交首个 GUI 帧。Linux 日志未见此段有另一 VIC 输出，EDID 中列出的 VIC 16 是能力项。下一项对齐 TMDS/AVMute 解静音、OSD 当前显示面与电视黑屏边界，区分同模式 HDMI 重配和启动图页切换；不把启动图加载至 GUI 的间隔当成连续黑屏。

一次性只读采样 boot `29e7b541-a5e2-4efb-9f06-b7c43e762f5f`。启动图加载 5.35–5.52 秒，11.78 秒启动 Kodi，15.910 秒提交首个 GUI 帧。观察器从 10.645 秒开始，所有变化样本均为 1080p50、HPD=1、ready=1、AVMute=0；首次采到的 framebuffer 页切换是 15.967 秒，偏移从 0 切到 1080，之后继续翻页。该轮无法读回 fb0 blank，未检查页内像素，也未覆盖前 10.645 秒。已定位的可核对边界是 HDMI 稳定、OSD 未翻页到首个 GUI 提交附近；尚无电视目视时间对应，不能凭页偏移排除原页被清空或接收端重新锁定。一次性服务已消费触发文件，采样结束。

## 2026-12-17 BL33 公开源码初步比对

用 AML 构建输入中的解压 BL33 核对。930,168 字节，SHA-256 `70599849681cd299913482d60398ffcc8165aba71504d6c293080def95b56d66`，版本为 `2015.01 (Mar 29 2021 - 19:48:51)`。离线目录中另有 503,296 字节的 LZ4C 包裹样本，二者不能直接做二进制 diff。公开参照用 [BayLibre 的 Amlogic OpenLinux BSP](https://github.com/BayLibre/u-boot/tree/n-amlogic-openlinux-20170606) 与 [Khadas VIM 2015.01 源码](https://github.com/khadas/u-boot)。两个快照均有 GXL P212 的参考配置和 Optimus 烧录命令，未找到 GXLX2/P291/P295 板级实现。P212 可作为功能参照，精确的厂商提交仍未知。

| 路径 | 对比证据 | 工作量 |
| --- | --- | --- |
| Logo 与启动顺序 | P212 `board/amlogic/configs/gxl_p212_v1.h` 的 `init_display` 有 `osd open/clear`、`imgread pic logo bootup`、`bmp display/scale`。本机 BL33 字符串 `0xa5b25` 出现相同命令，但先读图并执行 `bmp pixel`，再打开和清理 OSD。P212 `board_late_init` 和本机 `0xaa19e/0xaa1b3` 都有 `cvbs init;hdmitx hpd`、`vout output $outputmode`。 | 中等。命令路径可沿用，帧缓冲像素格式和首次输出时序要按本机核对。 |
| HDMI TX／PHY | 930,168 字节的本机 BL33 以 `0x01000000` 为反汇编基址，在 `0x1002050` 与 `0x1002158` 构造 `0xda800000`，在 `0x1002064/0x1002068` 及 `0x1002174/0x1002178` 构造 `0xda808000`，附近确有寄存器读写。公开 BSP 的 GXL HDMI 路径有编码器、PHY 和正常访问器，但所查快照无这组直连基址。内核已用 GXL PHY／PLL 加 GXLX2 直连作参考。 | 中高。先独立移植寄存器访问和板级时钟，再用固定 1080p50 验证首图并检查 Linux 接管是否重配。 |
| 外置及内部启动 | 本机支持旧 vendor 命令集和 `booti`。当前 CoreELEC 的 `start_emmc_autoscript` 是 AML 构建时加入的 ENV 脚本，用 `store read boot` 的 vendor 分区接口读取 Image/initrd/DTB。P212 BSP 有旧 Amlogic MMC 和分区实现，但 E900V21C 的 eMMC 控制器、MPT/ENV、回退从板级验证。 | 外置只读启动中等；完整 eMMC 替换高。USB 原型可以先只保证读盘和交接，不为第一版实现持久 ENV。 |
| 烧录及电源回归 | 公开 BSP 有 Optimus 代码，本机也嵌有同模块源文件名。Windows 当前使用的 RAM 烧录载荷与持久启动 BL33 是两个验收对象。 | 高。测试真正替换时保留已知的 DDR、BL31、电源固件及烧录载荷，单独确认恢复入口和 WOL。 |

先验收由旧 BL33 从 USB 启动新 U-Boot，读回三个启动文件摘要并引导 CoreELEC。若要验证早期 Logo，第二阶段需由现有早期固件直接加载候选 BL33，才能隔离旧 BL33 的出图。没有上机编译结果或实机试图；本轮仅核对公开源码和本地构建输入，未改变盒子和固件产物。

## 2026-12-17 启动路径优化审查

离线回读 run 49114068739 的 AML 组装记录、公开 ENV 和解压 BL33。BL33 摘要与上节一致。这个旧产物的内部 Linux 参数仍为 1080p60，当前打包源码固定 1080p50，时间实验应以待测介质的实际 ENV 与内核命令行作证。

| 候选 | 已确认的边界 | 验收 |
| --- | --- | --- |
| 相同模式接管 | 本机 BL33 已有 DWC/TOP 直连。社区 GXLX2 RFC v2 用直连访问器加 GXL 系 PHY 表，Linux 初始化仍会重置控制器与 PHY。旧电视即使前后都为 VIC 31，也可能重新锁定。同模式、HPD 与 ready 均有效时才考虑复用已配置的链路。 | 先用同 boot 录像加 HDMI/OSD 时间线，找出实际无信号边界。保持原电视与 1080p50，再单独对照是否发生重配。首图、救援启动和 WOL 恢复各自验收。[GXLX2 RFC v2](https://lore-kernel.gnuweeb.org/dri-devel/20261205151317.4017910-1-zinan%40mieulab.com/T/) |
| eMMC 三读合一 | AML manifest 记录三次总读量 33,029,632 B。顺序读取到最后一段结束是 33,034,240 B，多读 4,608 B。但目的地址分别为 `0x11000000`、`0x15000000`、`0x18000000`。若保留现有 `booti` 地址，合并后要另搬约 3.77 MiB 的 initrd 和 DTB。 | 先记录三次读入分段耗时及最终 `booti`。只在两次少执行的读命令开销大于搬运成本时做候选。读回三件套摘要，验证缺件可回退。 |
| 无外部介质搜索 | 产物 ENV 的 `mmcinfo` 成功才跑 SD 脚本，`usb start` 成功才遍历 USB 0–3。当前 USB 脚本已经避免从找到脚本的 USB 设备再做一次无条件重枚举。 | 把初始枚举与后续 FAT 探测分开计时。只有确认 USB start 成功但没有存储时仍逐项运行 FAT 探测，才评估按实际存储枚举减少探测。保留有盘救援优先顺序。 |
| 冷启烧录窗口 | `update 700 2000` 的两项分别用于等待连接和连接后的识别。普通无主机路径的静态初始窗口是 700 ms。现有 `bootdelay=1` 的轮询仅约 5 ms。 | 保留显式烧录入口。仅在 Windows 烧录识别基线可复现时，测试缩短普通冷启的第一段等待，分别记录正常启动和主动烧录。 |

本轮只读，没有修改 BL、ENV 或打包参数。画面连续性优先按当前待办实测，性能侧先测已有启动路径的分段耗时，再决定是否改脚本或移植 BL33。

### 已接管的 BL 输出为何仍会重新配置

固定内核已有直接接管路径。`hdmi_hwp_init()` 检查 TX 时钟、PLL 使能及 ISA 格式。有有效 BL 输出时，它读回 VIC、色彩格式和位深，避免 reset 分支。`hdmitx_set_current_vmode()` 收到 `VMODE_INIT_BIT_MASK` 也只更新软件参数。随后 `hdmi_task_handle()` 看到 HPD 高会写 `MISC_TRIGGER_HPD`，主动触发一次 plug-in work。worker 读 EDID 后仍调用 `set_disp_mode_auto()`，经过 `hdmitx_pre_display_init()` 暂停 TMDS PHY，然后重写 HDMI 模式。即使 BL 已被接管且 VIC 一致，这条后续路径仍存在。

历史 `current-boot.txt` 的 Linux 时间是 0.536 秒确认 BL 正在输出、0.539 秒走 vout 初始化接管、1.142 秒进 plug-in worker、1.287 秒申请模式、1.350 秒进入 TX 配置。新增 `hdmi.hpd_plugin_worker` 与 `hdmi.hpd_plugout_worker` 报告标记可直接从原日志取出 worker 边界。这个历史样本发生过 50→60 Hz 变化，未测电视实际失锁时间。固定 1080p50 下如果最早失锁落在同一段，优先评估只对启动触发的同配置 worker 复用 TX，仍执行 EDID、通知及用户态状态初始化。真实热插拔、电视换接、模式或色彩参数不一致以及已失锁仍走完整设置。相关源码与历史日志确认了调用链，未改驱动行为。[历史启动日志](evidence/boot-chain-20261203/current-boot.txt)

**接管条件复核。** 固定 Linux 里的 `hdmitx_check_same_vmodeattr()` 比较软件备份的格式、分数频率策略和 PHY 索引。格式备份可由启动参数预先初始化，不能代表 BL 的实际输出。`hdmi_hwp_init()` 读取 AVI／VP 的真实输出参数，但 `hdmitx_set_current_vmode()` 的接管分支随后用 `update_current_para()` 重新选软件格式，候选实现应在这一覆盖前保留实际读回。旧 `is_tv_changed()` 只有收到有效 BL 校验串才有区分力。本机 BL33 的 `storeargs`、已生成 AML 的公开 ENV 和归档内部启动命令行都未见 `hdmichecksum=`。因此不能用该函数返回 false 认定是同一台电视。

日志解析补上了失败分支的 ISA 格式、时钟、PLL 三项。run296 的软启动记录在 Linux 0.522 秒读到 `0x0 / 0x100 / 0xc000027b`。时钟与 PLL 条件成立，格式为零，原驱动没有采纳 BL 输出。记录里随后进入 plug-out worker。采集只解析既有日志。GXL 的 RxSense helper 会写 PHY 寄存器，即使有恢复写入也不适合当作无扰动的接管判据。当前证据只支持现场区分「BL 输出可继承」与「必须重新初始化」，还不足以启用快速路径。[未接管启动日志](evidence/build296/boot738332e0/dmesg.txt)

**2026-12-17 已实现首次启动交接修复（0093）。** 本机 direct-HDMI 路径在安装 IRQ 前记住已初始化的 BL33 HDMI 1080p50 链路，HPD 下降沿撤销资格，首次 plug-in 消费一次。读取 EDID 后，只有 HPD 仍高、EDID 为 HDMI、PLL 及 PHY 有效、实际 VIC 与当前目标都是 31，且实际色彩格式和位深匹配时才接管。命中后保留软件视频参数、音频及通知，跳过会关闭 PHY 的 `hdmitx_pre_display_init()`、以及紧随其后的完整 modeset。真实热插拔、晚接、格式变化和未启用 BL 输出时继续走完整设置。

在 U 盘构建上验证时，保持电视、输入口与 1080p50。首次 worker 命中时日志为 `e900 BL33 HDMI handoff: keeping VIC 31 PHY`，启动报告标记为 `hdmi.bl33_link_kept`。检查同一 worker 没有紧随的 VIC 31 重配，并观察电视是否保持信号。另测无 HDMI 启动后晚接及普通拔插。主机已验证 VIC、HPD、EDID、PHY、色彩不符均回退；ARM 与实机待验。启动后续的 OSD/Kodi 图层切换仍按各自阶段验收。

一次冷启日志可判定接管去向。读取 `hdmi.bl33_candidate` 的 armed、HPD、ready、VIC 和已继承的 HDMI/DVI 状态。已武装后，`hdmi.bl33_cancel` 说明被 HPD 下沿或主动设模撤销。plug-in 仍尝试接管时，`hdmi.bl33_fallback` 与 `hdmi.bl33_format` 记录 EDID、GPIO、有效输出探测、PHY/VIC、色彩格式及位深匹配结果。原来的 `hdmi.output_probe_isa_format`、`hdmi.output_probe_clock`、`hdmi.output_probe_pll` 继续提供早期探测的实际读值。新事件每次启动只沿一次性接管路径出现，旧电视是否实际失锁仍需观察。

**2026-12-19 最新实机的一次启动记录。** boot `0ea0af6f-7fcb-441a-b71f-26cf34aeecf5` 中，0.543 秒读到 ISA 格式 `0x0`，0.625 秒候选状态为 `armed=0 hpd=1 ready=0 vic=0 hdmi=-1`。1.359 秒完整设模成功并启用 VIC 31 的 ENCP。3.966 秒发生 plug-out，5.681 秒 plug-in，5.887 秒再次设模成功。该轮验证了格式未知时回退至完整设模，仍待捕到 BL33 确实先建立有效输出且电视保持信号的一轮。启动资料归档为 `cloud-artifacts/50193322269/hdmi-boot-current-20261219.log`。

**2026-12-20 已武装的接管因色深不同回退。** 同一 U 盘镜像的 boot `7b92cd0d-962b-4e8c-b2cf-0f314e94c47f` 在 0.620 秒读到 `armed=1 hpd=1 ready=1 vic=31 hdmi=1 drm=0`。1.269 秒实际读到 YUV444 深度码 4（8 位），目标深度码为 6（12 位），所以匹配为 0。1.340 秒完整配置 VIC 31、YUV444 12 位，1.351 秒成功。固定驱动在格式属性里没有显式 `bit` 时依据 EDID 自动选择色深，这次日志与该逻辑一致。17.484 秒为同 boot 首个 Kodi GUI EGL 提交，电视实际信号连续性待观察。

**下一次单变量实测。** 只把已复核的 U 盘启动脚本 `s905_autoscript` 加上 `hdmitx=444,8bit`。保留 1080p50、BL、内核、选盘顺序和其余文件。当前活动脚本的 SHA-256 为 `278bef2c70491d385b98da36674e9b5450483e03cb961ad71c18d328e01b0d1f`，在现有归档中已找到字节一致的原件。新的 U-Boot 容器通过头和负载校验，提取固定内核的 `hdmitx_boot_para_setup` 主机执行得到 `444,8bit`。原件、对照件和摘要保存在 `cloud-artifacts/50504106642/bl33-8bit-trial/`，文件还未部署。接屏启动后先检查 `/proc/cmdline` 确实含该参数，再核对 `match=1`、`hdmi.bl33_link_kept`、首次 worker 有没有重设 VIC，以及电视能否保持信号。完成后恢复原脚本并单独验证实际晚接和普通热插拔。仅比较一次性启动输出，不能用本试验证明播放时可沿用固定 8 位色深。

**下一版同一 U 盘镜像的验收顺序。** HDMI 插入 worker 在实际 GPIO 为高时输出一次 `hdmi.plugin_result`，包括设模返回值、VIC、ENCP enable、到 TX 的路由、视频时钟和门控、PHY、PLL。与 `/proc/interrupts` 的 VSYNC 增量及旧电视信号状态对齐，寄存器状态不能替代后两项。先保持 HDMI 接通冷启，检查接管报告及原电视画面。再从同一镜像无 HDMI 启动，等 Kodi 起来后接回原电视，采启动日志、`e900-debug.py flow`、已有 `e900-hdmi-snapshot.py` 固定寄存器快照及 HDMI monitor journal。若再次出现 HPD=1 且 VSYNC=0，先保留这一窗口再恢复电视，不在无信号时重复播放。

### 红外恢复等待和内核跳转计时

用相同的 BL33 SHA-256 和 `0x01000000` 反汇编基址。命令表偏移 `0xd8268` 的 `irkey` 指向 `0x100c3cc`。第四个参数解析后保存在 `w20`，`0x100c4d8` 取起点，`0x100c4f4–0x100c500` 取当前计数并按无符号差值与阈值比较。同调用 `0x100600c` 直接读 `0xc1109988`，即 GXL 的 ISA Timer E。该 BL33 在内核跳转前的 `0x1006ed0–0x1006ef4` 用同一读函数打印 `uboot time: %u us`，随后跳转到内核入口。这个数是固件定时器的读值，定时器何时清零与 SoC 上电的差值仍待验证。

因此常规无按键的 `irkey ... 200000` 窗口约 **200 ms**，与冷启无烧录主机的 700 ms 初始等待分开。菜单或音量减先命中时，代码把等待末端重设为已用时间加两倍原阈值，留时间接收另一个键。第三个参数经过解析和打印，但此实现的轮询只比较保存在 `w24` 与 `w25` 的前两个值。它是恢复入口的一部分，缩短或删掉都需要先验证恢复，当前 ENV 保留原值。多秒黑屏继续按 HDMI 交接和 Linux 阶段定位。

### USB FAT 读取已有固件计时点

同一份 BL33 的命令表偏移 `0xd8028` 将 `fatload` 指向 `0x100e0dc`，随后跳到 `0x1092398`。在块设备及命令参数准备完成后，`0x10924c8` 调毫秒计时，`0x10924e4` 开始读文件，`0x10924f0` 读回差值。成功路径在 `0x1092514` 引用字符串 `%llu bytes read in %lu ms`。可用这个原生计时分开记录 U 盘启动脚本、Image、uInitrd 和 DTB。USB 控制器启动、设备枚举、文件命令开销以及失败扫描要单独计时。eMMC 的 `store read boot` 走另一套命令，不能用这些 FAT 耗时估算。

有 BL33 控制台时，同时保留四次 FAT 读的字节数及毫秒值、前后的控制器探测输出和最终 `uboot time`。本机目前无可用的串口记录，暂不把 Linux netconsole 的起点当作 USB 读取计时，也没有改写现有启动脚本。
