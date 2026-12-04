# 用户遥控关机后请求唤醒：发包后出现新启动

2026-12-05北京时间00:03左右。用户说已用遥控器关机，要求尝试唤醒。仅发送一轮5个有线Magic Packet到已知MAC02:c9:28:d4:bc:8f，广播192.168.31.255:9；ARP仍匹配。发包结束UTC16:03:55.033，轮询四次SSH未通后.11上线。没有再次关机/重启/休眠，没有修改运行开关。

SSH密钥已变化，结合刷机情境及匹配的ARP，使用独立新known_hosts记录连接，未覆盖旧信任文件。登录后版本20261204061256、新boot24903584-0b07-4ed1-9b87-8fbe73303967；Kodi/ConnMan/BT active。设备NTP后wall clock减uptime估算Linux启动UTC16:03:58，与发包时间接近。该估算不是直接记录的固件唤醒瞬间。

上次pstore末尾确实`reboot: Power down`（uptime333.845397），不同于当前新启动；新boot日志没有mem suspend/resume过程。因此这是关机后重新开机的观察，不是本轮Linux休眠恢复。pstore有loop设备无法完全卸载的提示，不能将Power down外推为所有供电轨都关闭。

从当前/dev/bootloader偏移512只读2096640字节，SHA256为e5548c9f…，与234935线刷包bootloader组件完全一致，证明配套关机WOL候选BL已实际写入。新系统/新SSH密钥也已观察；用户Windows完成百分比/全日志未提供，不擅自补成“全部线刷验收完成”。

当前启动后e900_poweroff_wol=N。**不能反推关机前的值**：该参数为运行时状态，重启即复位，用户关机前是否手动开启没有采集。本轮没有开启该参数。

限制：发包前未独立测端口状态；没有无包静默负对照；新启动CEC记录reason0，没有独立ETH reason10证据；物理绿灯/菜单已询问，尚待用户回复。因此仅记“用户关机后发Magic，随后出现新启动且服务上线”，不宣布关机WOL已稳定通过或排除自行启动/其他唤醒源。用户协助相关下一轮须先等回复，不能自行再关机。

[结果字段](result.json)、[上次pstore](pstore-console.txt.gz)、[末尾](powerdown-tail.txt)、[新boot](boot-id.txt)。
