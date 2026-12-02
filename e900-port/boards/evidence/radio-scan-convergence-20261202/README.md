# Wi-Fi扫描闭环及普通连接恢复（同一493cb627）

2026-12-02。未休眠/重启、未写BL/ENV/启动入口，eMMC与USB优先救援不变。所有trace仅指定函数+两个扫描tracepoint，finally恢复nop/原buffer7KiB/local/on1，无overrun/dropped。Wi-Fi原未关联，有线管理始终保留。

## 对照矩阵与实际链路

| 轮次 | 唯一动作/变量 | 结果 |
| --- | --- | --- |
| scan1 | ConnMan一次扫描，18秒上限 | 客户端超时；仅BEGIN/END两个trace，驱动/cfg80211/netlink零命中 |
| scan2 | 标准AbortScan后再次请求 | Abort failed or no scan in progress，supplicant仍scanning；再次超时，内核扫描链仍零命中 |
| scan3 | 仅重启wpa_supplicant用户服务，保持驱动/固件/有线/蓝牙 | 新请求进入nl80211→驱动；3.434秒固件done→sprdwl_scan_done→cfg80211_scan_done(aborted=false)→work→build/send netlink，客户端Scan completed |
| scan4 | 无服务重启的下一次扫描，已关联状态 | 同链完整，3.600秒，aborted=false，客户端正常结束 |

scan3后supplicant Scanning=false、BSS44，ConnMan可见无线29；之前supplicant BSS0/Scanning=true，内核cache曾30/后续4。缓存不是当前scan完成证明。scan1/2证明所测新请求未触发内核，不能排除首启时曾有丢通知。scan3/4直接证明此同boot恢复后驱动/固件/内核通知具备完整工作能力；**不等于首启永久根因已修好。** 首启早期尚缺同样trace，下一应在boot阶段补用户态调试/内核完成观察，不能盲加“每开机重启supplicant”掩盖竞态。

## 连接数据路径

当前eMMC无Wi-Fi profile、同盒USB有一个原网络profile。前次格式断言失败无写后，实际只读取原profile的SSID/Passphrase在盒子内生成ConnMan标准provisioning `/storage/.cache/connman/e900-local-recovery.config`（0600），不停止ConnMan、不复制/storage；秘密不离开盒子，也不入源码/AML。connmanctl connect完成，wlan0得到192.168.31.102，绑定wlan0 ping网关3/3、0%丢包。有线carrier1、BTfaultN。它解决缺配置和本轮可用性，不解决尚未复现的新PM恢复问题。该配置是本机使用设置，不加入通用固件。

## 蓝牙发现控制

初次一次性busctl StartDiscovery返回0但未观察Discovering=true，StopDiscovery返回1，不能算控制器故障：BlueZ发现会话归调用D-Bus连接所有，短命busctl退出即结束会话。换保持连接的bluetoothctl后5个1秒采样均true，停止及退出后false；RX事件44→180增长、HCI errors0，faultN。没配对/信任新设备，不能宣称遥控器配对或深睡恢复已验。

## 下一步门槛

用户被询问是否在设备旁可恢复，未回复前不挂起。WOL仍仅Linux配置g与既有旧版本对照；新版本需一次显式timer兜底的挂起/Magic对照并同步追CP缓存/硬件状态、channel3/8、HCI ACK及Wi-Fi重新关联。普通Wi-Fi/BT现在有正常参考，才具备进入这个对照的条件。首启扫描挂住单列，不能用PM/WOL猜测替代。
