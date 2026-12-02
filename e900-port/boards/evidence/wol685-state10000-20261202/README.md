# 0x10000已部署，新WOL轮远程日志闭环

用户“可以验证了吗”“继续”。当前bootf4a0c57b-cee4-47e3-a752-5535510dce59。先部署读回、再软重启、读运行值、接通远程receiver，随后仅单轮mem/Magic。

## 已部署与就绪

- 内部/dev/boot offset32976896/56882字节DT和/flash/dtb.img：仅system-sleep-0 arm,psci-suspend-param0x20000→0x10000，语义差一属性，长度不变。
- /dev/env首64KiB仍仅start_emmc_autoscript变动，新增gx_pm.e900_pm_timeout=30，其他变量/ENV尾部不变；旧boot/env/FATDT备份都在/storage/e900-wol-state10000。
- 全32MiB boot及8MiB ENV读回与本地overlay精确匹配、范围外不变，BL/MPT不写。运行DT读回00 01 00 00，参数30、网络/BTfaultN/timer0正常。
- receiver已持续运行，本boot READY marker真实收到。不是用模块加载代替链路验收。

## 一轮实际结果

准备低频PM/回调trace，固件timer45。通过pm-state-once.py只做一次os.write('mem')，没有旧脚本缓冲错误重试。唯一systemd服务e900-wol-state10000-once。

本地netconsole记录suspend entry15:01:44.880内核UTC（接收器stamp15:01:44.754，存在约0.13秒钟差；不能据两台不同clock计算精确固件退出）。20秒后首Magic15:02:04.441，五包只一批。之后：

1. 15:02:06.964接收器实际收到eth0 LinkUp（首包后约2.522秒）；后续大量恢复日志能经有线NIC发送。
2. 15:02:09.811最早已收到的无线错误是POWER_SAVE响应超时，之后才有主动dump和SDIO DMA WARNING。不能倒置为DMA warning造成原命令超时。
3. channel8 resume end ret=-1，PM设备恢复约8334ms；POST_SUSPEND timer canceled、Restarting tasks与全late_resume路径、15:02:14.201实际收到PM suspend exit（首包后约9.760秒）。因此不能声称全局PM仍卡在BT无限等待。
4. HCI休眠前ACK可见：0406状态18、2042状态12、fd0b/fd09/fd0d状态0。唤醒早期NIC未恢复时的CPwake/BTchannel3/PSCI返回日志未在UDP收全，仍需从本机after文件读取，不能从未收到排除它们。
5. 后续.11和.102 SSH均不通，本轮未再挂起/发包。已问用户当前菜单/方向键，不擅自断电。

时间关系支持Magic后发生唤醒，但没有完整PSCI返回/真实睡眠长度、同版本无包对照和端到端网络恢复，因此**尚未最终WOL通过**。当前确定的问题为恢复后POWER_SAVE回复缺失与网络恢复失败，全局PM已经退出；有线TX可发netconsole不代表正常RX/IP/用户态服务都健康。

下一：先同boot取本地完整after.trace/dmesg/returned（若管理无法恢复，等待用户现场反馈再安排恢复，并优先取落盘文件），确认CPwake→BTchannel3→WiFi TX enqueue/dequeue→IRQ/RX→响应匹配的最早断点；有线RX/ARP/IP配置另核对，不把所有网络失败都归于Wi-Fi。用户态脚本下一轮应在PM返回后立即向netconsole打服务/地址/阻塞栈摘要；不能再仅靠SSH取返回结果。未知点未收齐前不复位射频/禁用通道冒充修复。

用户随后确认黑屏/遥控无反应。IPv4双网及已知MAC派生IPv6 link-local SSH均尝试仍不可达；不把菜单异常简单归为Wi-Fi，功能恢复失败已确认。netconsole保留Restarting tasks done及PM exit，仍不能证明Kodi/SSH已恢复或整机已停。停新测试，下一用户冷恢复后优先读取/storage/e900-wol685-state10000/{after.trace.gz,after.dmesg.gz,returned.json}。

## 冷恢复取回完整本机日志：明确最早断点（覆盖此前缺项）

新e9b62abb已恢复，after.trace/dmesg/request/returned全取回。此轮只有一次mem，无buffered重试，返回成功；PSCI returned0、实际睡18.580秒，早于45秒timer。按内核entry UTC＋恢复前printk相对时间＋睡眠长度估计，CPU退出约首Magic后0.15秒（跨主机时钟/记录精度限制，不当精密测量）。这个时序支持Magic提前唤醒，但reason0/无同版本无包对照/端到端恢复失败，仍不标完整WOL验收。

有序链路在ordered-pm-stages.txt：

1. CP cached0→真实sleep status6/readret0→wake ret0，RX ready(type0 IRQ47 flag1)。这证明唤醒状态/主机配置步骤执行，不等于TX数据已到固件或RX中断已收到。
2. channel3先发BT fd09，write ret12（只证明传输write接口返回12）；2秒无ACK后-110、quarantine。旧callback因为void包装继续并返回0，日志错误显示channel3成功。
3. channel8随后发WiFi POWER_SAVE，缺ACK/超时-1，再主动dump与DMA warning；不能优先修dump warning当ACK根因。
4. PM完成全部恢复及POST/用户态脚本返回，四CPUtrace无overrun/dropped。黑屏/双网不可达不能再描述成“PM没有退出”。PM退出后的服务/网卡RX/IP状态尚缺，下一脚本需立即向netconsole打出这些摘要。

## 已完成源码修正与观察补齐，未部署

wireless0004只修错误传播/观察，不恢复射频：hci getter读取quarantine，bt_tx_powerchange向SDIO PM调用者返回-EIO，避免fd09超时仍channel3ret0。BSP上层仍按其既有策略继续其余通道，未改为整机断电/重置/无限重试；不据此宣称kernel整体PM错误已全部上抛。

新增默认关闭e900_hci_freeze_trace_on_fault（0644），只在实际GXLX2同步HCI故障路径显式启用时tracing_off，在后续Wi-Fi dump前保住窄trace。实际运行内核__ksymtab_tracing_off已确认，固定内核kernel.h声明已核对；不添加私有内存/寄存器接口。e900-wcn-resume-trace.py增加BT marlin_sdio_write/rx_cb及HCI sender，并可--freeze-on-hci-fault，要求新模块参数存在且无人占用，否则拒绝；collect按同boot恢复开关。当前模块尚无0004，不能开该新选项冒充已就绪。

主机实际C：HCI sender GNU89/99覆盖默认off、显式on、成功不冻结、首故障冻结/隔离后不重复；实际PM callback两种UNISOC编译分支、GXLX2/其他family、suspend/resume/开关/电源/错误矩阵；全补丁顺序/installer/缓存检查通过。首次check-local缺本地生成manifest的新fixture已同步，首次cache检查缺REFERENCE环境已用正确固定引用重跑通过。ARM模块构建/实机ACK恢复未验。

后续最小观测矩阵：HCI fd09 enqueue/write→SDIO TX线程→物理PT write/完成→外部IRQ47及主机MMC IRQ→PT read→RX dispatch→BT rx_cb→opcode match。当前只到write接口与超时，不能直接把CP状态6当传输通路全好。无需再扫显示寄存器，也不重复定时深睡耗掉现场；先有新BT模块及首错冻结观察，再安排用户可恢复的一轮对照。新恢复bootWiFi自动completed、BT UP/errors0/faultN，没再次挂起。
