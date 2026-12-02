# PM后SSH/ping失联：Wi-Fi断开隔离及MAC核查

2026-12-03，同boot cd3a32ee；未增加休眠/重启/改MAC。

## 已观察

1. PM后设备经强制eth0 UDP发回完整RAM trace，但双IPv4 ping/SSH超时；不能将TX成功当作入站/SSH正常。
2. 用户查看Connections：eth0/wlan0均DHCP、online/ready。驻留netconsole仍有按遥控产生的声音日志，设备非整体死机。
3. 单次Kodi EventServer UDP广播日志标记未收到回执；其是否监听远程接口没有校准，此失败不能推出以太RX坏。Mac尝试仅删除.11邻居缓存时sudo需密码，未执行删除，未请求用户提供密码。
4. 用户在GUI断开Wi-Fi连接后，.11 ping2/2恢复（1.969/3.240ms），SSH横幅出现并实际root登录。原sshd、Kodi、ConnMan仍active，没有重启服务/网卡或盒子。需纠正“关闭无线技术”的用词：实际读回WiFi Powered=True、Connected=False；wlan0为UP/NO-CARRIER且无IPv4，技术并未完全断电。
5. 当前只剩eth0 .11与其/24路由；route get Mac.36走eth0。RPfilter all/eth/wlan均2；iptables-save无规则输出。BTHCI faultY仍在，不把恢复有线写成无线芯片已修复。
6. 同boot完整内核日志终于取回：firmware suspend level1 returned0、Suspended for18.174 seconds，修正此前仅trace时钟差估计18.09s的证据层级。

## 当前可作的结论

无线连接断开是本轮恢复有线ping/SSH的唯一主动隔离；已排除sshd未启动和需要重启以太MAC才能恢复。影响范围收敛到无线连接存在时的网络路径/状态。默认/直连路由、ARP及地址有效性仍应分别验证，不能仅凭成功隔离宣布某个具体sysctl是根因。

ConnMan日志明确PM后wlan0 carrier down但仍残留连接，eth0经过disconnect→configuration→online、地址del/add且互联网online检查成功。此前实测双接口/24时到Mac的查路由可选wlan0；但故障当时没有完整ip route/ARP/RX快照，所以“坏无线直连路由接走局域网回包”仍是强候选，不写成已完整白盒证实。后续观测须在失联态由驻留程序同时回传地址/全路由/查路由/ARP/ETH入包计数，再按单变量做处理；不新增一次无观测的深睡。

## MAC重复假设

本机eth0=02:c9:28:d4:bc:8f，wlan0=48:7e:48:12:8e:eb，互不相同，且本次PM前后稳定。三次.11 DAD零应答；一次有线ARP扫描的响应MAC均不等于本机两MAC。当前无MAC重复证据，但未响应/休眠设备及路由器代理ARP限制不能排除。

此前Mac将.11/.102均映射到无线MAC，后又均到有线MAC；内核all/两接口arp_ignore/announce全0，符合跨接口ARP应答/通路变化，并不证明两块网卡设置了相同MAC。不能为此盲改MAC。源码stmmac还有chipid派生本地MAC的后备路径；当前cmdline无mac=，设备树是否有更高优先级MAC尚未完整枚举，因此不声称已证明本机一定走了该后备分支。

当前保持有线可用、Wi-Fi未关联；未改网络持久策略。完整日志after-wifi-off.txt与MAC探测摘要随文保存。
