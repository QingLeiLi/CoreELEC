# 联通BLE语音遥控器：连接失败进展

目标0C:F3:DE:B4:9C:1F，HID service1812，Appearance03c1。BlueZ5.75，当前4.9.269/685。未改配对、未休眠、未重启服务/控制器。

## 已观察事实

旧boot423用户配对后记录Paired/Bonded/Trusted均yes；曾Connected=yes，日志PNP/HID信息和report读取收到“Unlikely error”，未见遥控器输入节点。之后断连。不能因Paired=yes就宣布按键可用，也不能因这些旧日志把后续所有失败归为HID。

后续用户“好了”触发的有效被动抓包：目标确实发ADV_IND可连接广播、Limited Discoverable、信号-38到-47dBm；LE Create Connection控制器返回Success，但约2.02秒出现Cancel完成，随后Connection Complete状态0x02。约43.08/48.25/53.35秒的多轮均如此，未实际建链、未进入认证/ATT。这一轮不是“没搜到”或认证密钥已证错误。

前一准备轮因timeout命令缺失没有抓包，该轮无效；改Python后那次窗口未见目标广播/建链，也不用于推导协议错误。有效旧抓包在/run，后来盒子新启动后已丢失；以上时间/参数来自当时实际工具输出，不能冒充当前仍有完整原包。后续不再只留RAM。

本轮恢复SSH，新boot5d710320-4f74-47bc-80e5-2904df1b1b95，遥控器仍paired/bonded/trusted但未连接。控制器UP/errors0、无本bootACL包；缓存ConnectionParameters为min8/max8/latency99/timeout500，与旧抓包10ms/99/5s吻合。该参数组合并未被证明非法，不盲改。

## 白盒定位与观测计划

固定内核50c8e8154c5aba3c7cd8438d04dd5fdd51733e41：include/net/bluetooth/hci.h中普通LE连接超时20秒，AUTOCONN为2秒；hci_event.c的check_pending_le_conn在可连接广播命中pending设备后调用hci_connect_le，传AUTOCONN；hci_conn.c的le_conn_timeout最终调用hci_abort_conn。源码提供与2.02秒一致的具体路径，但尚未捕获本机该回调，不能仅靠时间相似宣布根因。

下一轮只验证“取消是否来自内核LE连接超时”并同时保留完整HCI时序。不清配对、不改间隔、不关WiFi、不改固件或同时改多个变量。若未收到目标广播/未触发建链，试验无效，不继续推导。

已准备e900-bt-observe.py：创建独立trace实例e900_bt_pair，只过滤hci_connect_le、hci_connect_le_scan、le_conn_timeout、hci_abort_conn、__hci_abort_conn。global tracer原为nop、保持nop。当前内核没有kprobe_events，故函数追踪**不能给出函数实参**；它能确认实际执行回调和时序，HCI参数由btmon核对。

观察器被动限时300秒，SIGTERM/到期停止btmon、保存函数trace并移除独立实例。原始抓包可能有配对密钥/邻近设备广播，仅以私有权限保存在/storage/.cache/e900-bt-evidence/<boot-id>-<time>/；**不提交原始btsnoop/完整解码到git**，只归档去密钥的目标事件摘要。/run/e900-bt-observer-ready指向当前目录；触发前必须确认实例/服务仍active，过期则先重建观察器，再请用户进入配对模式。观察器自身不会触发连接。

本轮观察器已启动并确认5个过滤函数，尚未请用户再次进入配对模式，未执行新连接。下一用户就绪后立即单次定向connect，结束停止观察器、取函数trace和HCI摘要，确认取消来源再选择单变量验证；需要再次按遥控器时先停等用户。


## 本轮“好了”之后的实际结果

先前300秒观察器已到期，预检拒绝触发连接；随后即时新建独立实例再连接一次，证据目录5d710320…-1796258011。函数trace显示820.745s进入hci_connect_le_scan（来自l2cap_chan_connect），12秒窗口内目标广播0、HCI Create Connection0、ATT0；没有le_conn_timeout/abort回调。这不是对2秒候选的否定或复现，而是未到建链的无效对照。连接命令退出不代表设备连接成功。观察器已停止并保存原始私有记录；[去密钥摘要/函数trace](evidence/bt-remote-20261203/no-advertisement-summary.json)。

复看用户IMG_7261/7262照片：背面明确分为TV红外学习和蓝牙配对，两者不是同一操作。蓝牙说明能看见【首页】字样，另一组合键被贴纸遮挡，不能猜。下一先请用户确认实际组合键及灯是否持续闪烁，再把新广播与手中遥控器动作对应；同名联通设备/HID属性只能确认设备类型，不能独立证明就是手中这一只。不得在未见新广播时反复connect、清密钥或改内核超时。


## 后续明确进入配对反馈后的观测

用户再次报告进入配对，观察器即时重建到私有目录5d710320…-1796258611。1420.923s hci_connect_le_scan来自l2cap_chan_connect，15秒窗口仍目标广播0、HCI Create Connection0、ATT0。为避免只等未证实的后台扫描，追加一次主动LE discovery：SetDiscoveryFilter success/Discovery started，15秒内实际接收316条Advertising Report；仍没有目标地址、Keyboard/HID/Limited Discoverable候选。只能确认扫描接收链确实工作，不能由邻近设备广播证明本遥控器发射/建链正常。

下一步等待用户确认实际组合键；同名缓存只作候选，不等于当前手持遥控器身份已确认。没有清配对/改连接参数/延长内核超时。应在已验证主动扫描就绪时做手持遥控器动作→新广播的对应，然后才测试建链；不得继续把仅hci_connect_le_scan入口当2秒取消复现。


## GUI窗口完整抓包与重新配对验证准备

用户指出确认码有时限，先前无广播窗口不能否定其配对操作。改为提前启动15分钟私有btmon记录，用户通过原GUI agent操作，目录ui-pair-1796258972。该窗口实际抓到目标26处、六次Connection Complete均status0x02，ATT0、认证事件0；当前Paired/Bonded/Trusted=yes但Connected=no、没有输入节点。说明该窗口在重试已有配对连接，不能由GUI“连接”选项宣布输入可用，也不能据此否定更早曾出现确认码。

为区分旧配对状态与新认证流程，已执行一次范围明确的状态重建准备：断言目标名称一致且Connected=no、抓包仍active；将该遥控器的目录及GATT cache备份到同会话private-pairing-backup，逐字节检查info备份与源一致；随后只remove 0C:F3:DE:B4:9C:1F，CLI确认removed。未重启蓝牙/盒子、未改其他设备。已开启120秒主动LE discovery，等待用户重新进入配对并在GUI选Pair/处理确认码；尚未由agent发起新pair。

这同时清理旧bond/缓存/连接状态，不是单个密钥或单个连接参数的因果隔离；即使成功也只能先判重建配对链有效。私有备份含密钥不入git；异常时保留备份/抓包，不自动还原数据库或反复清配对。
