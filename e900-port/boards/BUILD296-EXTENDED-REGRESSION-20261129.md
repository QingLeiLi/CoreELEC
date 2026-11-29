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

## UHS SDR25实际未协商：恢复基准

试验boot80366427-cf7d-4e89-b0ee-86b6e132e576，cmdline含sdr25_50且DT改变生效，但debugfs为400000Hz、timing0 legacy、4bit、signal_voltage软件显示1.80V；不能记作SDR25。WCN firmware ready、Wi-Fi关联/IP及无线网关3包通过，延迟约31ms；只有通信不等于高速模式通过。

白盒`sdio_read_cccr`只设置SDR50/104/DDR50能力，没有推导它们包含的SDR12/25；`sdio_set_bus_speed_mode`找不到host25/card104的共同模式后保留默认SDR12编码0，`if(bus_speed)`又跳过host时钟/时序更新，于是保持400kHz。与主线v6.18能力闭包对照相符。新增0054仅GXLX2补低档能力并在有效SDR12时提交host timing/clock，不改变普通非UHS DT；真实选择函数主机测试复现旧400kHz、修正后SDR25=50MHz/SDR12=25MHz，1024个其它CPU组合逐项不变，硬件仍待新构建。

已恢复原三个USB入口并软重启，新boot7e39ccda-0ee3-4f7e-aaef-d676a1f6ddb3，无试验标记，SD high-speed/actual49.8MHz，Kodi/OSD active、amstream255/WCN498恢复。停止更高UHS档，不在异常协商基准上测SDR50/104。

## WOL试验无效：休眠立即返回且显示恢复失败

用户明确同意后在普通基准执行一次systemctl suspend。日志显示完整设备suspend/noirq阶段进入gx_pm，但`Suspended for 0.000 seconds`，systemd07:58:28已返回；Mac第一份Magic Packet为07:58:47.843（北京时间），明显晚于返回，20包不能作为本次唤醒成功证明。仍为同boot7e39ccda，网络/Kodi进程恢复；用户反馈黑屏，屏保/DPMS均false、无播放。OSD完成数仍增长（417.66s 24921→417.86s 24933），不能把此归成此前“RDMA完成停滞”，也不把中断当像素正常。

源码`meson_gx_suspend`丢弃arm_cpuidle_suspend(max_idle_lvl)返回值，外层enter无条件返回0。本机PSCIv0.2、idle level1、DT state0x20000；未取得实际固件返回码，不断言具体失败原因。0055只在GXLX2记录/向上返回该结果，保持其它CPU语义、PSCI参数和SMC调用方式，不盲换休眠状态或bootloader。

用户允许恢复软重启：boot58625079-a81a-4f50-8863-122fd28ca221，Kodi Home/屏保false/DPMSfalse/无视频，约87s OSD完成5134，用户仍黑。再允许安全关机并真实断电至少10秒上电，boota24076f3-3398-4ad7-aa63-df24d3cc38af仍黑；用户确认电视自身菜单可见、盒子指示灯完全熄灭、没有电脑双公USB供电。不是仅凭“断了适配器”假定完整断电。

冷黑状态HDMI1080p60/HPD1、OSD/Kodiactive，约15.55s补偿already-completing；正常colde00f与两个黑屏boot的HDMI12bit/YUV444/VIC16初始化日志相同，因此没有据此随意切色深/分辨率。只读fb0当前yoffset1080得到非黑RGB、alpha255，但未经正常态同方法校准，线性解图呈条纹，不能当作正常GUI或HDMI截图。原始数据留本地trial-build296，PNG/metadata入证据，明确适用边界。

用户允许后仅systemctl restart kodi尝试恢复，尚等画面反馈。此后不再休眠/播放或改输出寄存器。eMMC仍disabled、没有写内部盘；0053新构建仍是只读验证前置。

Kodi重启完成且用户反馈仍全黑；后续只读白盒核查见[SUSPEND-KODI-WHITEBOX](SUSPEND-KODI-WHITEBOX-20261129.md)。50项workflow主机检查通过，0054/0055未编译部署。

## 当前黑屏寄存器与旧正常参考对照

当前a24076f3 uptime1033.08～1033.39秒通过fb0/debug固定r命令只读10寄存器，原包[registers-current.json](evidence/build296/extended-regression/coldblacka24076f3/registers-current.json)。无寄存器值写入，非原子快照。

| 项目 | 当前黑屏 | 历史正常可比项/边界 |
| --- | --- | --- |
| RDMA_ACCESS_AUTO 1110 | 014001e0 | 旧294 boot787ad4a9菜单恢复后同值；缺CH3触发的旧故障为120，当前不符合 |
| CH3 START/END | 34e10000/34e1006f | 旧正常同page，END随队列长度变化，不能要求完全相等 |
| VIU_OSD1_CTRL_STAT 1a10 | 05300001 | enable bit0=1；本版正常菜单无完整同方法参考，不代表像素通过 |
| VPP_MISC 1d26 | 100010b0 | osd.h定义OSD1_POSTBLEND bit12、POSTBLEND_EN bit7均1；不证明混合后的有效像素 |
| 其它 | CTRL1114=0、STATUS1115=1b00、1a2d=f10000、1d27=fff00fff、1df1=0 | 保留原值，未定异常；不能把G12字段解释套legacy |

当前osd_vpp_misc=0x1030、alpha=0x100，scale/free_scale均0。旧build290/293视频快照不当作本版无播放菜单的完整正常参考。正常build296软/冷启动只留启动日志/服务/计数，没有全套寄存器，因此无法诚实声称完整正常/异常寄存器已对照。

DMC直接devmem只读请求被自动审批拒绝，未执行，当前DMC未知；审批要求使用已审计受控接口，未换方式绕过。此前293H的DMC bit8故障不能据当前黑屏自动认定复发。后续要取得当前DMC需单独批准或采用已审计的受控读取接口。

用户随后明确授权固定DMC只读：运行DT再次确认为c8838000/400，同boota24076f3，REQ_CTRL=ffff、CHAN_STS=fffff。bit8为1，不符合旧293H的deef→dfef清bit8故障；其它掩码差异为跨构建/场景，不当作异常。没有写值、没有重启。见[dmc-readonly.json](evidence/build296/extended-regression/coldblacka24076f3/dmc-readonly.json)。

## OSD几何与输出静音只读检查

同a24076f3，OSD W0=00408504选择canvas40；W1=077f0000即X0..1919，W2=086f0438即Y1080..2159，与fb0 yoffset1080对应；显示W3=077f0000、W4=04370000即1920x1080。POSTBLEND_H_SIZE=780(1920)，ENCP_VIDEO_EN=1、VENC_VIDEO_TST_EN=0；这些只是配置与索引吻合，不宣称内存像素已正确读出。原值见[osd-geometry.json](evidence/build296/extended-regression/coldblacka24076f3/osd-geometry.json)。

HDMI config通过驱动读取包/输入寄存器显示1080p60/YUV444/12bit/SDR/BT709/limited；ready1、AVMUTE0、vid_mute0、RXSENSE1、HDCP off。phy属性show直接返回空，并非PHY已关闭。普通HDMI config读取含寄存器值，但仍不能证明线上的有效像素。

下一项只做外部HDMI重握手：保持电源/USB/Kodi/内核不变，仅请用户断开HDMI10秒再接；比较同boot HPD事件与配置/菜单反馈。用户操作前采样标为before_requested（异步回复条件下不保证必在物理拔线前，需核对HPD及日志）。等待明确回复，不自动重启、播放或改模式。若恢复，只收敛为握手/输出重配相关，不直接归因电视或驱动；若仍黑则保存差异后停止此项。

用户反馈“未恢复”。同boota24076f3采样monotonic1427.065→1442.580，config/ready/AVMUTE/vid_mute/HPD/RXSENSE/HDCP全部不变。但完整dmesg最后HPD边沿仍为686.041 plugout/691.820 plugin，早于本轮请求数百秒；本轮没有新HPD证据。因此不得写作“本次重握手已完成但无效”，目前只有画面仍黑。已向用户核对拔线位置/是否操作，不自动再改状态。远端保留hdmi-before-hotplug.json、hdmi-after-hotplug.json及完整dmesg。

用户澄清“就是那次测试的”：其未恢复反馈对应已记录的686～692秒热插拔，而非1427秒后再次操作。因此这次物理热插拔/EDID/PLL/encoder/HDMI IP重配确已完成且未恢复；1427/1442只能作为重配后稳定状态，不构成插拔前后配对快照。无需再要求重复插拔。

## 编码器BIST受控测试失败（内核异常，非画面判据）

用户允许后，display/bist读0、当前1080p60；写1触发python3进程Segmentation fault，内核1537秒Oops堆栈hd_write_reg+80→hdmitx_debug_bist+2dc→hdmitx_set_bist→vout_func_set_test_bist→vout_bist_store。后续按预案写0清理阻塞，尚未确认关闭成功，不再执行其它输出试验。

白盒新发现：hdmitx_debug_bist的progressive分支向hd_write_reg传VENC_VIDEO_TST_Y/CB/CR裸word编号，mach_reg.h同时定义应供该API使用的P_VENC_VIDEO_TST_Y/CB/CR（VCBUS_REG_ADDR编码）。异常寄存器现场含0x1b72，与首个裸Y写吻合。测试未到TST_EN写入，不能把此次无画面判为下游故障。进入callback前vout_func_set_test_bist持vout_mutex，外层vout_bist_store另持vout_serve_mutex；Oops可能使mutex无法释放，解释清理阻塞，需新会话读取任务stack确认。当前Oops后状态已被污染，不用于原始黑屏对照。

执行前只审核了接口与off分支，漏查该地址参数错误；不再把“原驱动接口”视为已安全校准。未写eMMC/env。先保存日志，再请求重启恢复，不能在锁未恢复的状态继续猜寄存器。

用户允许后通过独立SSH执行sync; systemctl reboot --no-block，命令返回0。等待后有线SSH连接超时，尚未获得新boot ID；不能记录为已完成重启，也未用强制reboot或再次写显示接口。

## 新启动与有效执行的编码器BIST

用户实际断电后，新bootdd6686d9，Wi-Fi102可访问，有线仍配置11但主机22端口超时；Kodi active、bist0、OSD rearm状态2、完成增长、无新Oops。用户确认全黑。经再次明确同意观察，使用已逐行核对的hdmitx debug bist1920（不是display/bist回调），无裸Y/CB/CR地址写，命令成功。TST_EN0→1、MDSEL1、MODE_ADV18→10、条宽168→f0；用户仍全黑。随后debug bistoff，TST_EN回0、MODE_ADV回18，无新异常。WIDTH仍f0而非原168，是禁用测试器中的参数，不能说所有寄存器逐值回滚。

只读路由271a=a、271b=8e选择ENCP，2727=0无数据覆盖、ENCP_EN1；这提高了测试点在活动输出链上的可信度，但没有校准下游像素，不能把使能1直接写成彩条像素已产生。排查优先级转向编码器/HDMI/接收端，不能因此绝对排除上游或宣称HDMI损坏。证据见[encoder-bist-result.json](evidence/build296/extended-regression/coldblackdd6686d9/encoder-bist-result.json)，完整原始数据留盒子同名实验目录。

白盒纠正AVMUTE语义：read_avmute读FC_GCP低2位；返回0表示SET和CLEAR都未发送，不是接收端已解除静音的证明。-1才表示CLR请求。config_avmute区别CLR（bit0=1）与OFF（两位0）。本次休眠会发送SET，理论上接收端可能保持静音；但新启动初始化也调用CLR，所以仍只是需要用一次显式CLR试验区分的候选，不断言已找到根因。下一项如获用户同意，只通过既有avmute sysfs发送-1，读回并看画面，不改分辨率/色深/PLL或播放。失败不再重复。
