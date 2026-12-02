# 有线Magic单轮 / 驻留RAM回传（2026-12-03）

基线cd3a32ee，eMMC685、原厂遥控覆盖已用户确认正常；BTfaultN、无新MMC错误，ETHcarrier1/wolg。用户明确继续WOL。本轮没有写内核/DT/ENV/BL；trace、返回值等写/run tmpfs，并由预先启动、mlockall(CURRENT|FUTURE)成功的Python进程绑定eth0 UDP自动回传Mac6667，不依赖恢复后SSH或/storage。netconsole6666另收。所附两脚本为实际执行版本；此实验不是正式用户刷机步骤。

## 实际执行与完整性

单次mem，固件timer45。接收端先启动，设备有线UDP READY实收，再由Mac发送唯一GO广播；设备接收socket强制eth0。REQUEST实收后20.119秒Mac发唯一一批5包Magic。此握手避免了上轮15秒等待标记超时导致零发包的问题。

远端RETURN/四份分片文件均完整到达：trace186924字节、stats633、returned273、trigger62（解压后）；四CPUoverrun/commit overrun/dropped均0。trigger count0，returned tracing_on0，首故障已冻结。UDP分片按total/index完整拼接，不是只收到了准备标记。

## 是否真的睡过

- 实际sysfs单os.write(power,b"mem")，返回3；没有重复写/重试/下一轮。
- trace machine_suspend[3] begin/end，global时钟均1780.105178；CPU挂起期间该时钟停止。
- REQUEST uptime1778.11，RETURN1808.19；设备epoch相差30.075秒。
- global trace请求marker1778.130706，采样末1790.116989；与epoch差比较得到约18.09秒挂起时间（非精确固件residency，采样点非原子）。纯Kodi屏保不能解释该内核调用和时钟暂停。
- Mac首次Magic1796229476.401960，RETURN实收在其后10.029秒，总轮次约30秒，明显早于固件45秒兜底。
- 与此前无包45秒兜底轮对照，时序支持Magic提前唤醒；本轮尚无可用固件wakeup_reason读回，故不声称仅凭这些证明排除了所有其它唤醒源。

## 恢复结果与限制

用户报告黑屏，独立重启电视后菜单正常、遥控有效；用户感觉屏保也出现，记录为恢复后的界面观察，不替代内核PM证据。电视接收端兼容故障与WOL分列。

主机双IPv4 .11/.102 SSH均超时；.11在MacARP对应真实ETH MAC02:c9:28:d4:bc:8f，尝试ETH IPv6 LL也超时。但绑定eth0的驻留UDP RETURN和完整trace确已送回，因此不能笼统称系统死机或有线全部收发失败；ETH RX/IPv4地址/回程路由/SSH服务尚需独立取证。

netconsole出现Wi-Fi channel8 ret-1；冻结trace恢复区间仍见HCI→TXworker→sdio_pt_write，后续首故障前没有所选IRQ47/RXdispatch/BT回调。与前轮同类故障相容，尚缺物理写返回/IRQ状态。冻结前一些IRQ47是入睡阶段，不能拼成恢复后ACK。

本次远程日志未见CMD18/EXT4错误；不据一次无错误宣布eMMC恢复永久修复。上轮CRC缺陷仍待白盒核查。

结论：已执行真正内核mem，并取得早于45秒兜底的Magic时序、独立有线回传，WOL唤醒有支持证据；无线/SSH恢复及电视兼容未通过，不能宣称完整休眠/WOL可交付。未再次休眠，未让用户再冷重启。

驻留程序finally包含timer0、trace恢复，但DONE是在finally之前发送；没有独立CLEANED回执且当前SSH不可达，不能将清理状态当作已实测。netconsole及Mac/32临时回程尚未主动卸载/撤销，冷重启自动失效。下一先通过本地或恢复网络取得地址/路由/ETH RX和服务状态；不重复同一无差别挂起。
