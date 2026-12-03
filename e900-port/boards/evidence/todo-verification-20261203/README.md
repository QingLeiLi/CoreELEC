# 新构建 TODO 无需现场协助的验证

2026-12-03，用户要求“查下todo，把能验证都验证了”，并指出路由器看不到有线IP。全程同boot `84d46e6f-679e-4ba8-aaa1-6f69486f46a7`，f718/run47032240374，实际eMMC；没有重启、休眠、改BL/ENV、改eMMC频率/相位、改DNS或配对/移除蓝牙设备。先建立独立Wi-Fi管理连接，再只重连有线服务一次。所有采集仅协议头/计数，无凭据或媒体/其他用户负载。

**后续更正**：本页DNS失败仅基于example.com，不能代表整体DNS。新域名/传输/业务矩阵已完成，见[DNS范围复核](../dns-scope-20261203/README.md)；以下保留当时原始观察。

## 有线：实际DHCP及通信已证实，路由器列表命名未验

- ConnMan IPv4及配置均DHCP，不是残留静态地址。eth0 MAC `02:c9:28:d4:bc:8f`，无线MAC另为48:7e:48:12:8e:eb，无两网同MAC。
- 无配置变化的第一轮抓包：eth0绑定ping2/2，请求和回复均在eth0，目标MAC为路由器44:f7:70:cd:c6:e5；Wi-Fi绑定2/2也正常。按IP绑定的请求可能跨接口，不能据此代替设备绑定测试。
- 有线disconnect/connect：REQUEST与ACK同XID a8b4a02d，client-id 0102c928d4bc8f，router192.168.31.1 ACK yiaddr192.168.31.11，租期43200秒。随后eth0绑定ping3/3，LAN路由器HTTP200，curl local=.11。无线管理始终保留。
- **前一轮部署后有线ping0/2，本轮在任何配置变化之前已经2/2；没有捕获先前丢包的原因，不能标永久修复。**
- REQUEST和ACK的hostname均为`MiWiFi-RB06-srv`，但系统hostname/CoreELEC配置仍CoreELEC。应在路由器按MAC/.11和该名称查，不能断言路由器UI为何未列出，未访问/修改路由器。
- 对照同版本ConnMan官方1.43 release（tar.gz SHA b8f5ab5d109d033edebe5b0564d20c9b7b9546a607195cdadc6754eb328b6f6e）：src/dhcp.c 370附近把ACK的HOST_NAME写入service；606附近下一轮优先service hostname，没有才取UTS hostname。这解释系统hostname和后续DHCP自报名可不同，**不证明首次错误名称起源**，不盲改hostname/MAC或ConnMan代码。
- 收尾三个标准ARP探测未观察到其他MAC抢占.11；这只是本次有限窗口，不等于排除所有间歇冲突。Kodi仍active，CRC/CMD18总数维持4/4，没有继续压力读。
- 外网验收未通过：connman.net HTTP被reset；example.com的有线/无线curl均DNS超时。直接向router/223.5.5.5发UDP DNS均无应答，盒子抓包见eth0发出查询无回复；同LAN Mac相同两目标也超时。不能归为盒子独有/有线驱动缺陷；本轮没改DNS。见dns-packets/dns-mac-reference。

## 补充：双网跨接口ARP代答已对照并落地

收尾探测确实收到本机Wi-Fi MAC替有线.11回应，而非外部MAC冲突。随后保持本boot/IP/MAC/连接，唯一预声明策略变量为eth0/wlan0的arp_ignore：

| 阶段 | wlan0替.11回答 | eth0替.102回答 |
| --- | --- | --- |
| A，原值均0，各2个探测 | 1次 | 2次 |
| B，两接口均1 | 0 | 0 |
| A，还原均0 | 0 | 2次 |

.11方向恢复A时本窗口没再收到回复，**不把它描述为该方向完整复现**；.102方向有完整A/B/A，另一个方向初始正例已存在。内核4.9文档明确mode1只回答入接口自身地址，与观察一致：[Linux原始文档](https://raw.githubusercontent.com/torvalds/linux/v4.9/Documentation/networking/ip-sysctl.txt)。

已在原维护的90-e900-linkdown-routes.conf增加两接口arp_ignore=1，不改all/default、不改ARP announce/filter/路由/地址/MAC。实际SYSTEM镜像复制/overlay缓存保护检查通过；运行机先备份/storage用户配置，再标准systemd-sysctl限定prefix加载，读回1/1，并仅在地址所属接口广播本机原有IP/MAC。文件已持久化、源码也已同步；新源码镜像本身尚未重组/重启验收。

最终正反控制全部有效：从eth0询问.11不再获得无线代答，从wlan0询问.102不再获得有线代答；从eth0询问.102收到正确无线MAC2次，从wlan0询问.11收到正确有线MAC2次。普通正确ARP未被禁用，两个接口绑定ping均2/2，SSH无线管理持续在线。证据arp-ab/applied/final-controls.json。

这项直接修复已观测的跨卡代答行为，可以避免该行为导致IP/MAC归属混乱；**没有访问路由器UI，不能据此宣布UI列表异常已验证修复，也不能反推它就是前轮0/2的唯一原因**。DHCP名称问题与DNS无应答仍独立保留。运行持久配置旧版位于/storage/e900-network-verify-20261203/before-sysctl.conf。

## 原生IR：实际缺陷及修复

新SYSTEM `/etc/rc_maps.cfg`沿用了旧SSH终端转录，包括spawn/password提示与CRLF。设备真实`ir-keytable -a /etc/rc_maps.cfg`退出64、line17非法；已有干净用户覆盖遮住了该问题。键表本身正确，源文件和用户副本字节一致。

已清理唯一维护配置及projects镜像副本，只删转录并规范LF，保留全部原规则和37键；真实image overlay回归增加整份配置的三列语法、无CR/终端提示检查，固定CE参考下通过，不再只检查目标行存在。

实机先加载/run干净配置成功；随后临时移开与SYSTEM相同的用户键表，`ir-keytable -v`明确从`/usr/lib/udev/rc_keymaps/e900v21c.toml`加载37键，读回与源码37项逐一相等。finally恢复用户文件，未要求用户按键。当前SYSTEM仍是f718，源码清理尚需下次image重组，**不能宣称原生故障已永久部署**；当前保留干净用户覆盖兜底。无需重编内核/工具链。

## 其它验证

| 项目 | 结果 | 边界 |
| --- | --- | --- |
| Wi-Fi | 扫描3.668秒完成；扫描前后绑定wlan0 ping均2/2 | LAN普通通信，不是外网或PM恢复 |
| BT发现 | scan on成功，5秒客户端退出后Discovering=no；批次7337→7411、提交同增，错误全0，fault N | 没有配对/按键，multi仍0，不覆盖0006多节点批次 |
| eMMC直接读 | 首次32MiB O_DIRECT读完，摘要5ff508…匹配本次raw boot；新CRC/CMD18重试各4，phase0→1→2→3→0 | **可靠性失败**，按停止条件未执行第二遍或recovery读，不写块设备，不凭正确最终摘要判通过 |
| 新eMMC观测 | 首错cmd18/status4，50MHz/实际49.8MHz/4-bit及cached/live clock等已抓到 | 是新的可定位证据，未证相位/频率/硬件损坏根因；不是稳定phase4 |
| NTP | ConnMan TimeserverSynced=true，TimeUpdates=auto | 不把时区当时间同步问题 |
| 时区 | 原为UTC，已按此前用户偏好经Kodi设置China/Asia-Shanghai，生成TIMEZONE=Asia/Shanghai，date为CST | ConnMan直接SetProperty先PermissionDenied、改manual后InvalidArguments，已恢复auto；白盒确认CE由Kodi补丁写cache并重启tz-data，所以最终用真实Kodi入口，不改内核时间/NTP |
| hwdb | 真实bin摘要匹配构建manifest；systemd-hwdb查询Logitech Unifying Receiver成功；启动update ConditionResult=no | 数据库/跳过重建通过，不代替新外设物理输入 |
| Kodi/服务 | Home/active、无failed units；HDMI HPD0 | 不代表可见像素 |
| SD/USB | 当前没有外置卡/盘 | 不读不存在的介质；TF/UHS/救援优先等待插卡 |
| WOL/新PM | armed g、PSCI10000已在上轮读回；本轮未挂起 | eMMC有新CRC，且用户不在现场/HDMI未接，不进行可能失联的PM |

## 下一项

用户方便后才测菜单/视频首播重播、中文页面、BLE遥控配对及按键；TF/UHS需卡；旧电视/WOL/无线恢复需用户可恢复现场且先满足稳定存储/网络基线。优先白盒核对eMMC cmd18首错配置与读重试路径；不以换相位、降频、反复休眠代替对照。正式AML真实Windows线刷/第二机仍待现场，不能拿本轮内部升级代替。

来源：https://mirrors.edge.kernel.org/pub/linux/network/connman/connman-1.43.tar.gz；发布/快照共同文件一致性另见tests/connman-source-audit.json。
