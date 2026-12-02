# 双接口失链路由保护后的真实WOL验收（2026-12-03）

用户要求重试WOL、检查正常。旧boot BTfaultY，未在隔离故障态直接继续睡；软重启到c5fb748e-5368-43fd-8df0-0a0a00976bda。新启动实际eth0/wlan0 ignore_routes_with_linkdown均1，证明持久配置经原生启动加载生效；eth0 .11、WiFi ghjy .102/carrier1、BT UP/errors0/faultN，无基线MMC错误。用户问WiFi是否开启时明确告知双网均在线，尚未挂起。

## 本轮一次执行

有线netconsole READY实收，锁内存驻留UDP程序先完成READY/GO/REQUEST握手；只一次mem。请求实收后20.087秒发送一批5包Magic，Magic后9.830秒收到RETURN；总mem调用29.765秒，固件level1 returned0、真实睡18.982秒，早于45秒兜底。

七份UDP数据完整拼接：before-network2195、after-network2059、kmsg50754、trace192602、stats635、returned291、trigger62字节（解压后）。四CPUoverrun/commit overrun/dropped均0；trigger耗尽、首故障冻结；/dev/kmsg读取overrun0。另收到CLEANED回执timer0/tracer nop，不再像上一轮只从代码finally推断清理。

## 核心修复真实命中

恢复后wlan0仍保留.102和自己的192.168.31.0/24路由，且排在eth0同前缀路由前；其carrier实际0。ip route中该无线/24/default/网关路由均标dead，Mac.36回程选eth0。恢复期间之前的Mac/32临时路径已经消失，未靠它替代通用修复。

本次**没有再手工断开Wi-Fi**，.11新TCP得到SSH横幅、ping3/3（2.334/2.001/2.038ms），并通过原SSH控制会话实际root读取同boot地址、路由与内核。用户随后确认“都正常”，对应本轮提问的菜单/遥控；不据此说无线或蓝牙也正常。用户未说明是否中途重启电视，故不宣称老电视PHY/兼容问题已经修复。

这轮验收通过的是：真实内核mem、早于timer的Magic唤醒时序、有线网络/SSH保持、当前菜单及原厂IR可用。只有一轮真实新策略验证，不写成全矩阵或所有端点稳定性通过。

## 未通过/剩余

- BT恢复fd09 write后无ACK，-110，faultY；WiFi POWER_SAVE缺响应，channel8ret-1，wlan0 NO-CARRIER。这次是驱动自身恢复失败，用户未手动关WiFi；有线保护不修复WCN。
- eMMC恢复有6次data crc warning，本轮没有CMD18 req failed或EXT4错误，能正常读取日志/系统。不能将“暂未阻断”写成存储resume已修。
- 所附驻留network()代码存在键名碰撞：IPv4 address值被同名sysfs MAC address覆盖。原始文件按实际执行保存，不伪造字段；本轮具体IPv4与route-get由post-ssh.txt直接读回补足。后续复用应把IPv4命名ipv4_address、MAC命名mac_address。本轮carrier/route/statistics/ignore字段未受影响。

当前同boot保持有线可操作、WiFi失链但保留IP、BTfaultY，timer0/tracer nop，未再休眠或软重启。下一修WCN恢复/存储恢复，若需下一PM必须先恢复正常无线参考；不能在faultY态反复睡。源码键表和路由保护已分别提交，当前系统仍内核685，不把新源wireless0004当成已构建部署。
