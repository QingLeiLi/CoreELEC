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
