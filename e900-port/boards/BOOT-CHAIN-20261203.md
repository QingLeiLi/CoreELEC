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
