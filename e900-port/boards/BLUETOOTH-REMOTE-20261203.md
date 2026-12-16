# 联通BLE语音遥控器：连接失败进展

**当前汇总已更新**：[2026-12-04修复全程、源码固化与未验按键](BLUETOOTH-REMOTE-FIX-20261204.md)。以下为历史逐轮记录，当前状态以上述汇总和执行台账为准。

目标0C:F3:DE:B4:9C:1F，HID service1812，Appearance03c1。BlueZ5.75，当前4.9.269/685。后文按时间记录配对重建及临时参数试验；最新一轮仅离线白盒，未再操作盒子。

**最新停点**：用户暂不方便，暂停全部需要按键的试验。已完成下文白盒复核：本地合成HID错误、参数缓存链、RX批量丢包可复现缺陷，以及最后读请求的控制器完成事件。interval54试验仍未执行；未部署修复、未宣称遥控器可用。

## 61df新模块实机基线（覆盖上文旧停点）

用户本轮唤醒遥控器，ab350b4b/61df保留原bond及8/99参数。收到目标广播-32dBm，但未建链/HID；btmon Create→约2秒Cancel→Complete0x02，独立trace实际捕获le_conn_timeout→abort链。观察窗multi0/transport错误0；不是HID映射问题的证据阶段。原始抓包只留私有目录，未清bond/改参数。下一新模块latency0参考，再按结果决定54/0；需要用户再次按键时先等回复。[去密钥原始摘要](evidence/bt-remote-61df-20261203/README.md)。

## 61df latency0实际结果（后续最新）

用户再次按键：只改99→0后收到LE Complete成功/handle16，但4.4ms后Read Remote Used Features返回0x02，随后Disconnect返回0x12。ServicesResolved=false、无HID；旧工具的connected_20s/BlueZ Connected=true判据过强，已纠正并改名。MGMT回退旧socket报ENOMEM而原包有Success；后用新socket重载原8/8/99/500得到成功确认，bond保留。下一先核对控制器handle/命令不一致，不盲目进入HID或54试验。[完整摘要/工具修正](evidence/bt-latency0-61df-20261203/README.md)。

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

## 用户离开后的离线白盒复核

本轮只读本地源码和已有私有抓包，无新连接、射频扫描、参数写入或服务重启。

### 固定源码及复现方法

- 内核：CoreELEC/linux-amlogic `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41`。
- 驱动：CoreELEC/uwe5631-aml `c9621e32c743ed37bdb54a60f8aa8b329b4bb56f`，完整源码与既有审计fixture摘要相符。当前仓库无线补丁没有改下面的RX回调/分发及SITM路径。
- BlueZ：官方5.75 tar.xz，SHA256 `988cb3c4551f6e3a667708a578f5ca9f93fc896508f98f08709be4f8ab033c2f`，与CE package定义一致。
- 本地完整UWE/BlueZ源码位于仓库外 `../coreelec-audit/bluetooth-whitebox-20261203/`，原始配对抓包只保存在私有目录，不纳入git。

[离线复现脚本](evidence/bt-remote-20261203/reproduce-whitebox.py)从所提供源码提取实际函数，使用桩模拟内核分配/回收和GAttrib回调；不是重写待测逻辑。运行：

```sh
python3 e900-port/boards/evidence/bt-remote-20261203/reproduce-whitebox.py \
  ../coreelec-audit/bluetooth-whitebox-20261203/uwe5631-aml-c9621e32c743ed37bdb54a60f8aa8b329b4bb56f \
  ../coreelec-audit/bluetooth-whitebox-20261203/bluez-5.75
```

Clang C99 / Wall / Wextra / Werror通过，复现以下两项行为。它不替代ARM或实机因果验证。

### 1. HID错误可由断链在本地生成

BlueZ `src/shared/att.c:disconnect_cb`清理pending request及排队请求时调用`disc_att_send_op`，后者以`BT_ATT_OP_ERROR_RSP, NULL, 0`调用结果回调。`attrib/gattrib.c:attrib_callback_result`遇到该空错误响应会生成`BT_ATT_ERROR_UNLIKELY(0x0e)`，最终HOG读取回调打印Unlikely error。

实际原函数离线复现：断链清理产生本地0x0e；对照合法远端ATT错误0x05仍返回0x05。**因此旧日志不是远端发送0x0e的证据，不应据它修改HID报告或键位映射。** 当前完整配对抓包里也未见线上0x0e。这里只证明日志产生机制，不能倒推所有历史错误都一定是这一来源。

### 2. RX批量接收存在可复现丢包，不能被pool_size=1排除

调用链：`BSP/sdio/sdiohal_rx.c`的普通DMA/ADMA解析器 → `sdiohal_data_list_assignment`按通道累加`node_num` → `BSP/sdio/sdiohal_common.c:sdiohal_rx_list_dispatch`把完整链表及数量交给`pop_link` → `BT/tty-sdio/sdio.c:marlin_sdio_rx_cb`。

蓝牙回调只解析并上传`head`，然后`sprdwcn_bus_push_list(chn, head, tail, num)`回收整批。原函数复现：输入1/2/3节点，分别回收1/2/3节点，上层每次仅收到首节点，后续节点未交付。

`BT_RX_POOL_SIZE=1`并非反证：`BSP/wcn_bus.c:bus_chn_init`将其用于每通道`buf_pool_init`，但SDIO RX节点来自`sdiohal_get_rx_mbuf_node`使用的全局`p_data->list_rx_buf`；普通DMA同样逐包分配再按通道累计，没有按该pool_size截断。故不能假定实际回调永远num=1。

**边界**：已证明源码在num>1时丢后续节点，尚未观测这次失败窗口实际num>1，更未证明它导致reason08。控制器的空口监督超时也不能仅凭主机漏读一个ATT响应解释；还须捕获控制过程/对端行为的关联。下一次应记录批次数量、逐节点交付计数、TTY短写及发送错误，与HCI同boot同窗口对齐。不得直接将该缺陷宣布为根因。

### 3. 最后读请求有控制器完成事件，非只有主机TX意图

对已有完整私有抓包重新做ACL credit核算，见[去密钥摘要](evidence/bt-remote-20261203/last-read-controller-completion.json)。最后Read Device Name之前handle16 outstanding=0；发出后9.597ms收到Number Of Completed Packets(handle16,1)，outstanding回0；5009.797ms后reason08断链，未见该ATT请求响应。7499条记录未截断，capture drop字段为0，但这不证明SDIO/TTY从未丢包。

时间以私有文件第一条记录为零，与先前btmon打印时间零点不同；用同文件内时间差关联，不能把两种相对时间直接拼接。控制器完成只证明host-controller信用已归还，**不能宣称空口ACK或遥控器应用层收到了请求**。不过它比仅见host ACL TX更强，降低了“最后读请求卡在主机发送队列”的可能性。

### 4. 新参数为何留到下一次重连

内核`l2cap_core.c:l2cap_conn_param_update_req`接受请求后调用`hci_conn.c:hci_le_conn_update`。该函数先改内核设备参数缓存，再发送HCI更新命令；返回值用于store_hint，不是控制器成功确认。随后`mgmt_new_conn_param`发布参数，BlueZ `src/adapter.c:new_conn_param`在store_hint成立时写入设备info。下次启动`load_conn_params`导入，`hci_connect_le`优先选这份参数。

因此遥控器提出的10ms/99/5s进入后续连接，首次无该缓存时的67.5ms/0与其不同。捕获的更新确实成功，参数也满足基本约束；缓存先写不能单独认定上游逻辑错误。`hci_le_conn_update_complete_evt`主要更新当前连接，不会自动把后来直接HCI试验的值持久化回BlueZ。

### 5. TX错误处理缺口单列，不贸然改返回值

`tty.c:mtty_write_plus` → `sitm_write` → `parse_frame` → `sdio_data_transmit` → `marlin_sdio_write`。底层可能返回ENOMEM/EBUSY，但`parse_frame`忽略frame_complete返回值并清回BRAND_NEW，`sitm_write`仍返回已消费字节数。这是可静态确认的错误处理缺口，当前未捕获对应底层报错，不当作此次根因。

不能简单将错误向TTY返回负值：该固定4.9内核`drivers/bluetooth/hci_ldisc.c:hci_uart_write_work`直接用write返回值执行`skb_pull`，源码自身留有未处理负值的REVISIT。若修复，需成套定义保留待发帧、正数字节消费、重试及write_wakeup，不能仅冒泡errno。RX向TTY短写同样只日志、未恢复，列作待观测错误边界，不因存在就归因。

### 下一轮顺序与停止条件

1. 用户继续方便前，不发起连接。当前已配对、断开，无输入节点；interval54候选仍未执行，缓存已恢复，未部署永久策略。
2. 优先补RX实际批次/交付和TX失败的计数证据，避免仅HCI层漏掉SDIO→TTY之间的损失。不要开启会输出原始配对载荷的全量VERDUMP当普通日志。
3. 保留已准备的interval8/0 → 54/0单变量对照；如执行，须提前准备同窗采集和自动回退，再请用户唤醒，不同时关WiFi或清bond。观察建立失败还是加密后断链、实际参数完成、HID节点和按键；未见广播/未到目标阶段就停止，不重复算有效样本。
4. 只有实际批次证据命中后才把RX丢包与本故障关联；若所有批次为1，该源码缺陷仍成立但本轮不支持它解释断链。若54/0稳定，再单独恢复remote请求参数，定位建立阶段与后续更新阶段，不直接把两者合并验收。

## 后续本地落地：RX批量修复与计数，尚未部署

`wireless/0006-bt-rx-batch-delivery.patch`已加入decoder安装列表：按链表原顺序提交每个节点，最后一次性归还原始整批。接收方尚未注册时也回收合法链表，避免原来的提前返回遗留整批。检查空buffer/无效payload长度，坏节点计错后仍处理后续节点。没有修改连接间隔、latency、bond、HCI过滤或发送重试。

新增只读接口（新模块才有）：

```sh
cat /sys/module/sprdbt_tty/parameters/e900_bt_transport_stats
```

字段为`batches / multi / nodes / submitted / rx_errors / tty_short / recycle_errors / tx_errors`。`submitted`只表示recv返回完整长度，不能替代TTY或无线交付；TTY短写、底层TX短写/错误单独计数。计数一直递增至32位回绕/模块卸载，字段各自原子读，整体不是事务快照；用同boot同模块的静止前后差值，不能跨重载相减。计数不输出载荷/密钥，不产生逐包日志。已有TTY错误日志仍保留。TX仅计数，不冒泡负值到TTY、不增重试。

观察器和参数试验脚本均保存带monotonic时间的`transport_before/after`；旧模块缺接口写`unavailable`，不能当0错误。为了避免把模块修复与interval改动混为一个变量，**新模块部署后先保持原参数建立新基线**；若连接恢复，先验HID节点及按键，不执行54；若仍断，再按同一新模块重做latency0参考、随后才考虑54。旧模块结果保留作历史，不直接冒充新模块单变量对照。

`check-bt-rx-batch.py`已经加入CI，提取实际补丁代码，用GNU89/99、Wall/Wextra/Werror覆盖1/2/3包顺序、整批仅回收一次、接收方缺失、坏节点不阻断后续、回调短写、总线回收失败、TTY短写和TX失败计数。全部源码补丁按顺序应用及installer检查通过；BT PM回调检查、无线缓存失效检查通过。无线补丁变化只使uwe5631-aml失效，保留兼容内核和工具链；构建仍可使用现有image流程。

**待验**：完整ARM模块编译、新模块部署、实机RX批次与断链的关联、遥控器输入。没有推送、触发Actions、改盒子或宣称修复蓝牙。既有抓包无法恢复SDIO回调的num值，这个缺口只能靠新计数补上。

## 最新：失败PM断开留下过滤标志（本地修复，实机待验）

[同boot事实、真实函数复现、0008补丁和下一轮判据](evidence/bt-disconnect-filter-20261203/README.md)。本条覆盖旧的“继续54/0”建议：先补过滤前后证据，不在幻影Connected状态下重复调参数。已确认代码缺陷，未确认它解释当前RF链路失败；新模块尚未部署。
## 2026-12-16 开机后的自然重连

U 盘启动 boot `2cb94f78-961d-4454-811c-2cc81c707800`。用户在看到首页后等了一会儿才按键，首次按键没有时间戳。内核在 8.78 秒给蓝牙上电，在 183.34 和 188.43 秒记录 LE Complete 状态 `0x02`，191.77 秒 LE Complete 成功，194.02 秒注册联通遥控器 HID。首个已见连接失败到 HID 就绪为 10.68 秒，最后一次建链成功到 HID 就绪为 2.25 秒。

12 月 14 日自然重连也有四次 `0x02`，间隔约 5.1 秒，最终成功后 2.10 秒注册 HID。更早的 HCI 抓包曾见 Create Connection Cancel 后收到相同状态。本轮只有完成事件，不能据此确认发起方、超时来源或第一次广播时间。下一轮保留原 bond，在遥控器自然断开后按一次方向键，用 btmon 和独立 ftrace 同时对齐目标广播、Create、Cancel、成功及 HID。改 BLE 参数前先确认哪一步消耗了这段时间。
