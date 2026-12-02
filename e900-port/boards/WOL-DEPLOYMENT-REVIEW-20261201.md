# WOL候选：现场基线、写入范围与回退审阅

当前状态：用户随后明确授权本次范围写入，已完成写入、完整读回及首次软件重启。Kodi/BT/firmware均active；未休眠，IRQ23和WOL尚未验证。以下审阅项保留写入前历史，执行结果在文末。

## 本轮已完成

用户明确允许临时回安卓读取。CoreELEC297的3个USB脚本内容一致，SHA256 18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53；临时将USB的e900-Image297改名，保留脚本的已知Android fallback，不改bootcmd/env。Android4.4.2 root ADB上线后先恢复该内核文件名，摘要b540ac7f…与原一致；未用新固件替换任何东西。

新脚本collect-android-bootloader.py只读user/boot0/boot1/bootloader别名各前4MiB，通过base64避免旧ADB PTY换行损坏，逐项与第二次远端读取得到的SHA256比对。四个视图均22f4993a47130712613441bf9fd153aea5f589c4b37cc50f1a499210e7de9a28，与早期备份相同。它们相同不证明是独立硬件区域，也不足以认定驱动别名或真实ROM启动路径。私有raw文件保留在trial-build297/android-audit-20261201，不入git。

从user偏移512处取原容器实际2096640字节（2MiB总占位减512前缀），与离线原件e983a555…逐字节相同。此处纠正之前用“2MiB容器”作近似描述：不是从偏移512再取完整2097152字节，否则会多取下一512字节。精确长度守卫已落实到写入计划器。

只读debugfs emmc/emmc:0001/ext_csd：PARTITION_CONFIG179=0、BOOT_ACK=0、BOOT_PARTITION_ENABLE=0、PARTITION_ACCESS=0；boot0/boot1大小各4MiB（BOOT_SIZE_MULT=32）。说明eMMC硬件boot分区功能未启用、当前访问user，不独立证明SoC ROM选择路径。没有切换partition_access、改force_ro或EXT_CSD。没有可直接确认SoC secure-boot状态的sysfs属性，本轮未读取密钥/eFuse原始内容；root ADB/Android ro.secure不能当SoC认证状态。

最后USB内核及三脚本摘要均读回与原一致，临时提示文件删除，adb reboot恢复CoreELEC。新boot137a836c-a3d6-4cad-a451-15e9b36cc30a，Kodi/BT/firmware服务均active，flash只读，无hold文件；未观察屏幕。原始摘要/配置/恢复记录见[evidence](evidence/build297/wol-live-audit/)。

## 已准备的离线候选与字节范围

候选：trial-build297/wol-offline-v4-packed/bootloader.research-not-for-flash.bin，733184字节，SHA256 74e8dc2787922709180aa6867562a382f8379a4efaed4461e7936d1fad70f708。它是原BL2/BL31/BL33不变的FIPv2研究容器，**不是AML烧录工具镜像**。未复制到盒子，不包含自动写入器。

make-wol-write-plan.py只在本机生成JSON和预览，不提供任何设备写入动作；要求新采集完整记录和精确原摘要。拟议范围为user区域[512,733696)，长度733184字节；前512、BL2原字节以及范围后所有内容保留。不改boot0/boot1、启动配置、env、key、DT/分区表。执行前仍必须重读当前状态，不能拿本轮快照代替未来现场。

预览整个前4MiB的预期SHA256：5f1b73251f722d218f95588c9425fcd49682e2ee34e9a68561fbe9f76a9b98bf。独立检查确认预览范围外/BL2全部原样，损坏基线被拒绝且不创建输出。该hash用于未来精确读回审阅，不等于已写入。

## 部署前必须明确授权和现场恢复

AGENTS.md原约束“保持静音；不写eMMC”。用户本轮只授权临时回安卓只读核对，**不包含刷BL或撤销此约束**。候选仍NOT_FOR_FLASH，不能把“继续”或先前SD卡可覆盖授权替代eMMC启动区授权。下一项若是实机候选试验，需要明确批准上述具体范围，并确认用户在设备旁可做USB ROM恢复。

原成功Android包及配套license在device-guides/E900V21C-GXLX2/本地刷机材料/01-Android/；Windows工具归档在02-工具/USB_Burning_Tool_v2.1.2.zip，历史实际使用工具版本需以用户现机为准。不能只把raw研究FIP交给USB Burning Tool导入。若ROM拒绝候选或不能启动：用既有HDMI/HEDI短接、Windows工具和成功Android包恢复；这会是单独的救援动作，不能把“有备份”当作自动可恢复。

未来试验顺序：确认身份/备份/工具与授权→按核定范围写后全4MiB读回匹配预览→先验重新开机和SSH/ADB，不立即休眠→准备有线netconsole、BT关闭隔离及PM采集→单次mem真实深睡与静默窗→定时Magic→核对退出/PM POST/SSH；失败只遥控恢复取证，停止重复发包。启动认证、IRQ路由和Linux WCN恢复分别验收。

## IRQ23结论仍有限

社区GXL源码定义IRQ_ETH_PHY_NUM23，本机原BL30该向量为default，PHY驱动确实配置WOL与PHY interrupt mask。尚无GXLX2专用公开路由定义或本机已观测IRQ23事件；本轮未通过任意MMIO读取或盲开其它IRQ去“证明”它。当前无法纯靠这些源码将GXL编号升级为本机硬件事实，需要受控实机验证，或独立芯片路由资料。

## 本次具体写入已获授权并完成，首次软件重启恢复

用户在救砖步骤确认之后明确指示“那你开始写入emmc吧”，授权本次核定范围，覆盖此前不写eMMC约束；不是后续任意启动区写入授权。先从CE进入Android c1d4be27，核对root/DT与新的完整4MiB基线、EXT_CSD179=0。恢复USB内核原名，暂存候选与原范围rollback，两者远端摘要均核对。

仅执行user节点/dev/block/mmcblk0，512-byte blocks，seek1/count1432，写733184字节，sync后立即再读完整4MiB。读回逐字节等于预览（SHA5f1b73251f722d218f95588c9425fcd49682e2ee34e9a68561fbe9f76a9b98bf），范围外保持原字节，EXT_CSD179仍0；没有写boot0/boot1、force_ro、env、key或配置。BusyBox dd的records显示有明显计数格式异常，但reported bytes733184，不能仅凭records推断写了巨大范围；完整读回已独立证明结果。原始before/after与rollback留trial-build297/wol-live-write-20261201；USB上e900-wol-bl-trial保留payload/rollback，无自动执行脚本。

随后adb reboot（软件重启，非冷断电）。新CE boot800238ea-f7d7-4637-b621-a2beaa57ce96，SSH11恢复、Wi-Fi102在线，BT/firmware服务active，flash只读。此时Kodi仍在已有启动等待阶段，继续等待核对，不写成菜单验收。未看屏幕、未休眠，WOL/IRQ路由仍未验；成功启动只证明本次启动链能工作，不把它当成深睡通过。

首次软件重启后等待完成，Kodi也已active（23:21:02），tracer nop；仍未观察HDMI画面。用户授权的启动区写入任务完成，下一独立深睡试验需用户方便提供失败恢复协助后执行，不能自动进入休眠。

## 2026-12-02：用户离开设备，保持在线，未进入新休眠

用户此前回复方便后只完成了boot800238ea的BT隔离和窄trace准备，尚未发出mem命令；现在新boot1acc3769-3afb-4cb6-a96e-fd1b09a8a306，运行15801秒（约4小时23分）。旧wol-v2-800238ea目录仅有settings和before.trace，无after；不得将它算已执行WOL试验，也不能跨boot收集/还原旧trace配置。当前trace=nop/无events，BT与固件服务active/rfkill unblocked/runtime masks不存在，无需额外重启或修复。

在线读取结果：Kodi active，有线Wake-on g、link yes、device wakeup enabled，RX/TX errors均0，双网在线。当前dmesg无PM suspend entry，无新WCN assert。用户不在旁，这一轮明确不请求freeze/mem、重启、发包或写eMMC；只保存只读记录到storage并取回本机，屏幕未观察。

新观测缺口：root读取/sys/devices/platform/aml_pm/suspend_reason返回errno1/EPERM。固定版本gx_pm.c的show调用scpi_get_wakeup_reason；实际mailbox/scpi_protocol.c的get函数把execute_cmd非零结果也转EPERM。命令号0x30。故不能按文件权限问题处理，也不能仅凭此断言是unsupported、超时、mailbox路由或新BL回归；实际底层状态尚未观测。源码出处/摘要见evidence/build297/wol-unattended-20261202。没有盲改CPU分支或新增一次内核构建来掩盖它。

同时确认/sys/devices/platform/aml_pm/time_out存在且当前0；kernel store/syscore_suspend写debug_reg，vendor BL301有timerA轮询返回AUTO7。该参数与gx_pm.e900_pm_timeout=30诊断转储不是同一件事。源码可支持准备定时退出对照，但本机新固件上未实测，不能声称它提供了无人值守兜底。未写该属性。

下一在有人能恢复时，先验证定时唤醒对照/取回PM记录，再做单次深睡Magic时间线。SCPI reason接口的errno缺口单列，不先要求重编内核；可以结合已存在的PM exit/返回码和legacy get_resume_reason日志，但仍需验证实际有记录，不把接口存在当读回成功。当前保持正常在线，不借“用户同意继续”忽略缺失的物理恢复条件。

## 2026-12-02实际单轮mem：进入深睡且紧随Magic恢复，WCN/回程另失败

用户在离场风险已说明后明确“现在就验证吧”，本轮只一次mem，不重复挂起。boot1acc3769，BT runtime mask/stop/rfkill blocked，动态WCN+PM trace及有线IRQ26，配置固件time_out45（不是内核diagnostic30）。建立独立UDP6667接收器，level7 READY标记实收；使用有线MAC02:c9:28:d4:bc:8f发送5包。

实际PM entry UTC05:32:14.044431，进入平台16092.205119，returned0，Suspended for1.596 seconds。首Magic UTC05:32:15.984091；以同轮PM UTC/monotonic锚点及挂起时长估算，实际深睡退出约05:32:16.111，即晚于首包约127ms，远早于45秒。因此已确认真深睡/固件ret0，时间证据支持网络唤醒。**不报最终验收通过**：legacy reason仍0、SCPI reason此前失败；无无包对照；主机预先25s调度而长here-doc提交较晚，静默窗实际不足计划10s。下一应预先部署runner，以盒子专属READY标记触发主机计时，不能复用这个有调度偏差的方法。

恢复首个已观察故障仍为WIFI_CMD_POWER_SAVE ACK timeout（16095.561698），驱动主动WCN assert/dump；不能把下游dump/CMD53当首因。PM resume设备耗6342.397ms，POST完整，suspend exit05:32:22.873832，未卡全局PM。Python已返回0并将time_out清0、保存after、collect恢复tracer nop和printk1；BT保持blocked直到恢复，不在故障CP上强行启动。

首次有线/无线SSH均超时，但外部netconsole已见PM exit，不能称CPU仍睡。已有SSH会话排入一个有条件修复：先存route get，只有回程dev wlan0时才add192.168.31.36/32 dev eth0 src192.168.31.11。恢复后取证确实原回程选wlan0/src102、wlan0 NO-CARRIER但旧IP102仍留；改为eth0/src11后SSH恢复，同boot未靠遥控/重启。这确认双网路由造成了恢复后的管理通道失联，不等于无线驱动恢复成功。临时host route只影响本Mac，恢复重启后不持久化。

trace CPU0 overrun66874（WCN转储IRQ密集），其它CPU0，不能把该trace叫全链路无损。完整dmesg提供深睡时长/return/PM完成证据；原始trace仍保留但丢失部分不得据此排除TX/RX级。外部netconsole、sender、before/after、route、stats已取回evidence/build297/wol-deep-v2-1acc3769，私人设备文件仍storage。

完成取证后移除BT runtime masks，time_out0和tracer nop已确认。为恢复已assert的无线芯片，sync后一次软件重启，尚在等待上线验收；没有改eMMC/固件或再次挂起。下一正常启动确认后停止本轮，不在故障态继续测。后续矩阵要先pin有线回程/隔离无线，再做足够静默窗与无包对照；WOL入口和WCN恢复分别验收。

恢复性软件重启已上线：新bf0ce4ce-f8db-4cc3-982f-dc370660a798，有线11/Wi-Fi102正常carrier，BT及固件服务active/rfkill unblocked，临时host route已消失、time_out0、tracer nop；Kodi尚在启动等待，继续核对。没有用户物理干预、第二次休眠或额外eMMC写入。

最终Kodi已active，恢复收尾完成。此后的任何新试验从该正常基准开始，不拿上一故障态当参考；本轮明确未再次挂起。

## 无包对照：真深睡49.533秒，正常完成退出

用户继续后同候选、新正常bootbf0ce4ce，只一次mem，不发任何Magic。BT按前轮关闭，提前pin本Mac有线host route；仅三项PM事件，不再记录高频IRQ/WCN函数。time_out仍45。实际returned0、Suspended for49.533秒，请求至用户态返回57.697秒（包括准备/恢复），POST/exit完整。请求45与实际49.533有偏差，只报告定时退出路径可工作，不保证精确45秒。legacy reason仍0，无包场景不能仅靠该值证明AUTO7。

对比上轮发包后sleep1.596秒：本轮没有快速自醒，持续接近定时窗后才退出，进一步支持先前Magic提前唤醒；但不同boot、原因值缺失和未重复Magic，仍是受限的对照而非产品验收完成。trace四CPU overrun/dropped均0。

WCN仍POWER_SAVE ACK超时、主动assert，恢复设备耗6207.607ms；Kodi active、有线SSH最终可用。管理连接恢复有延迟，原会话执行过route replace到eth0，最终route get为eth0；不能声称提前pin彻底消除了所有网络恢复延迟。time_out0、PM事件/原buffer已还原、BT runtime masks移除；未在故障CP上启动BT。原始资料取回evidence/build297/wol-control-bf0ce4ce，然后sync一次软件重启恢复无线，等待新boot核对。没有eMMC修改或追加挂起。

恢复软重启已上线：新cb7f1932-653c-44b1-b639-8ed286449bca，通过Wi-Fi102 SSH取证，有线11/无线102均carrier/IP正常，BT/固件active且unblocked，time_out0、tracer nop、临时host route已清。Kodi仍在原启动等待，待最终核对；未触发第二次休眠。

Kodi启动阶段实际为start-pre；journal为aml-wait-for-dispcap.sh报告No disp_cap，符合既有未接HDMI等待路径，不能声称Kodi已运行或硬解验收。未为加快验收改显示/服务配置。

13:50:32最终确认Kodi active；恢复收尾完成，无新挂起。
