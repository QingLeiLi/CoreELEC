# 单轮PM：无Magic包，恢复期eMMC CRC故障（2026-12-03）

用户先明确电视独立断电恢复，老电视兼容性暂不处理，并授权一轮有线WOL。盒子boot仍e9b62abb-c88c-49ea-a047-bf2d0aa3eb15，eMMC685、PSCI10000、PMdiagnostic30、ETHwakeg、无线开启、BTfaultN。netconsole READY实收，13函数/SDIO IRQ与console quarantine traceoff装载；只一次mem，固件timer45。

## 本轮有效性

自动发送器等待请求标记上限15秒，超时退出；随后看见真实标记，但第二发送检查时已距标记43.20秒，超过35秒保护上限，拒绝发送。因此本轮Magic包为0，WOL未验证。不能把定时恢复或绿灯写成WOL通过。此执行失误已向用户说明。后续发送器必须在设备完整准备后启动，按真实请求标记等待足够长，单一程序完成定时与发包，避免跨工具调用人工补发。

## 远程证据

- 请求接收UTC16:02:02.835 / kernel2015.733835。
- 入睡阶段fd09、fd0d均有ACK（2016.012077、2016.022072），BTfault初态无异常。
- 恢复首条可见BT故障fd09 err-110、quarantined，kernel2019.105692；对应host16:02:55.758，时间间隔与45秒兜底相容，但固件返回/精确睡眠时长本机日志尚未取回，不作精确断言。
- Restarting tasks kernel2026.056382；其后首次可见eMMC CMD18 -84 kernel2026.186949，循环rx_phase0..3重试。connmand在mmcblk0p17读取inode/itable失败，EXT4报IO failure。
- PM exit仍出现kernel2069.040247，证明不是全PM永不返回。无法凭此证明用户态、无线、磁盘恢复正常。
- 截至归档CMD18错误744条、EXT4错误2条；netconsole有39条丢printk提示。因此只称最早**可见**错误，未排除更早丢失记录。
- SSH复用连接读returned.json挂住；本机冻结trace/returned落盘尚未取到。未宣称已拿到完整13函数故障trace，更不能用未取到的内容推导TX/RX边界。eMMC恢复故障可能妨碍脚本保存到/storage；下轮须考虑RAM预驻留及提前远程导出，但本轮不叠加硬件操作。

完整远程日志gzip与summary入档。当前无后续挂起/重启/改寄存器，等待用户冷恢复。下一先取已落盘request/trace/returned，确认存储重新可读；同时白盒检查eMMC resume时总线宽度/时钟/相位恢复。本轮没有证明eMMC CRC导致前面的BT ACK超时，两个问题分开记录。

## 冷恢复后补充（cd3a32ee）

用户报盒子绿色/网口无灯；最初双网22无响应，随后扫描发现.102 OpenSSH，新boot cd3a32ee-bef8-4a71-a72e-cbd4f54117ec、uptime不足1分钟。经Wi-Fi实际登录：Kodi/BT/ConnMan active，eth0实际carrier1/100M且.11，未见本boot CMD18/CRC/EXT4错误；tracer nop、timer0、BTfaultN、屏保false。不能沿用先前“系统仍失联”的结论，也不能把用户LED判断替代carrier读值。

上一轮本机文件最终成功保存并完整取回（子目录原样保留）。returned记录mem单写返回，tracing_on_at_return=0，trigger count=0；四CPUoverrun/dropped均0。after.dmesg由于海量MMC日志覆盖早期内容，不替代远程日志。冷启动已丢失原内存trace，但磁盘文件确实保存，纠正“尚未取到”的当时状态。

冻结trace揭示恢复实际顺序（同一global trace时钟）：2017.083059 hci_cmd_send_sync → 2017.099378 marlin_sdio_write → 2017.099396 sdiohal_tx_list_enq → 2017.099424 TX worker data_list_send → 2017.099443 sdiohal_sdio_pt_write。该恢复区间其后直到冻结没有所选SDIO IRQ47、pt_read、RX dispatch或BT callback入口。故不是仅知BT“排队成功”：已证TX worker及物理写函数被调用；尚缺物理写返回值、CP是否响应及IRQ电气/屏蔽恢复状态，不能宣称已证CP未收到数据或直接修某寄存器。首次可见eMMC CRC在2026.186949，晚于2019.105692 BT超时报错；不得用较晚eMMC故障当作已证BT根因。

当前继续保留黑屏，不自行重启Kodi/切格式或再PM。用户此前独立电视断电可恢复，本次仍需区分接收端锁黑；盒子当前系统已启动是实测事实。
