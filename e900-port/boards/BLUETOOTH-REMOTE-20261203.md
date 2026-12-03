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


## 新配对/加密已证，随后链路超时：首个完整对照

用户反馈本轮没有确认码，与实测一致：同boot完整窗口627.297s LE连接成功，初始67.5ms/latency0/timeout420ms；633.844s SMP Response声明NoInputNoOutput、Legacy Bonding；634.589s AES-CCM enabled成功。因此这轮不需要用户输入数字；先前数字键说明不适用本次实际协商。此后Paired/Bonded/Trusted=yes但最终Connected=no、无BLE输入节点，不能写成按键验收成功。

633.846s遥控器主动L2CAP请求interval8/8、latency99、timeout500，host接受；634.452s更新成功成为10ms/99/5s。GATT发现继续推进，HID1812与Report Map等特征已发现，途中ATT0x0a是查询结束响应；本轮未出现线上ATT0x0e，不能把历史日志Unlikely error直接当作本轮远端拒绝。635.135s Service Changed订阅写，636.140s响应；随后Read Device Name(0003)未见响应，641.150s以HCI reason08/Connection Timeout断链，间隔约5.01秒。随后的10ms/99缓存重连再次2秒取消。**已缩小到配对成功后的链路稳定性，不是没进入配对或密钥已证失败。**

[去密钥时间线](evidence/bt-remote-20261203/pair-success-disconnect-summary.json)已入仓库。原始完整btsnoop可能含密钥，仅在盒子私有目录与仓库外../bluetooth-private-captures（目录700/文件600）保留，不提交。高latency与断链有时序关系但未证因果；该参数组合本身符合基本约束，不能直接称遥控器参数非法。

### 下一单变量试验（已准备，尚未执行）

脚本e900-bt-latency-trial.py默认只提示，不操作；--execute才执行。校验板型、controller与目标、paired但未连接、缓存精确(8,8,99,500)。用标准MGMT Load Connection Parameters保留已存LE记录，只将目标latency99→0，其余interval/timeout不改；已知此内核命令还清理disabled transient参数，不是修改配对密钥。现机只读预检已确认仅1条存储LE参数、数据包只差第19字节，标准控制接口支持0035。

同时使用标准HCI事件socket跟踪此目标的实际handle；若对端再请求99，最多一次HCI LE Connection Update只改latency0，其余沿用事件实际interval/timeout。必须实际看到Update Complete成功latency0，不能拿命令已发当硬件生效。300秒有界，连接保持20秒或断链就结束；finally恢复原缓存参数，配对/密钥/控制器电源不动，成功连接的实时latency可能仍为0，结果须明确记录。输出私有result/capture，不能把这次实验当永久修复。

现机Python没有AF_BLUETOOTH地址解析，libbluetooth也不可用；用数值AF31创建标准socket、libc bind标准sockaddr_hci，已实测只读MGMT查询及HCI事件filter可用。主机包编码/事件解码/非法handle拒绝检查通过。脚本已复制/run，**未执行参数修改或新连接**。下一用户方便时先启动观察/对照，再让其按方向键唤醒并连接；已配对后无需为了本试验反复重新配对。判据：实际latency0、同pid/handle无5秒断链、HID输入节点生成，随后单独测试按键。未收到广播或未应用参数则无效，停止而非猜下一模块。


## latency0有效对照：本轮不能单靠它修复

第一轮60秒窗口在用户询问唤醒原理期间到期：只有cached_latency_zero、没有目标连接事件，缓存已恢复，试验无效。已将观察窗口改为300秒，明确告知用户后再按键；不把到期后的按键计入结果。

第二轮目录latency-zero-1796260832：3638.720s临时latency0装入；用户按方向键后3660.462s控制器报告LE连接成功，interval8/latency0/timeout500；约2ms后Disconnect reason62(0x3e，Failed to be Established)。线上22.456921→22.458298约1.38ms，属于主机接收事件时间，不能称稳定链路真的存在过该时长。ATT0，无输入节点；finally已恢复缓存参数。由此只能判“latency0不足以使本轮建链成功”，未测试到加密后remote latency99→0回写，不能排除它对另一阶段的影响。[实际结果](evidence/bt-remote-20261203/latency-zero-link-failure.json)。

先前成功首连为interval54(67.5ms)/latency0，当前失败首连为interval8(10ms)/latency0，提供更直接的连接间隔候选。下一保持同boot、WiFi、latency0、timeout500和bond不变，只将目标interval min/max8→54；若对端改回8/99，最多一次标准HCI请求回54/0。与上一latency0对照只差interval，不同时切WiFi；必须实际看到54/0完成、无断链、HID节点再判结果。脚本新增--interval-units54已准备/复制，未执行。协议包验证只差目标min/max两个字段，其他设备/latency/timeout相同。

补充只读管理状态：.11为eth0地址但到Mac .36的当前回程走wlan0/src.102；未来若做WiFi关闭对照，应先验证/固定有线管理并设回退，不能直接关WiFi导致取证失联。本轮未改路由或WiFi。WCN报告chipid0x56630001、固件MARLIN3E_20A_W22.47.2/uwe5623_marlin3E_ott；尚无证据说它与板子不匹配，不盲换固件。
