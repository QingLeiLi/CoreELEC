# 新模块latency0对照：建链成功事件后控制器拒绝该连接标识

用户确认继续、随后按键。61df/ab350b4b，只临时将目标0C:F3:DE:B4:9C:1F的latency99→0，interval8和timeout500不变；保留bond及Wi-Fi。实际程序参数加载成功后才通知用户按键。原始捕获只留盒子私有目录，不提交密钥/周边广播。

[去密钥结果](summary.json)：相对43.552666秒，LE Connection Complete status0/handle16，实际interval8/latency0/timeout500。43.557072秒LE Read Remote Used Features命令状态0x02（Unknown Connection Identifier）；主机随后向handle16发Disconnect，控制器又在43.558933秒返回0x12（Invalid HCI Command Parameters）。无成功加密/ATT/HID阶段证据，ServicesResolved=false，未生成新HID节点。

**纠正当轮口头“保持20秒”的说法**：旧工具只凭连接成功事件后20秒没收到Disconnect Complete便记录connected_20s，BlueZ仍Connected=true；两者均不能证明控制器链路有效。现在明确本轮失败，停点已从旧8/99基线的建链超时推进到控制器连接标识/后续命令不一致，不能归咎映射，亦不能根据这个差异宣布latency0修复。

## 参数回退与工具修正

旧工具回退报告send errno12，但原始btmon在63.656692秒实际有同一MGMT Load Connection Parameters完成Success，不能把异常直接解释为全机内存不足或参数未应用。固定内核mgmt.c先修改参数再调用mgmt_cmd_complete，hci_sock.c将处理函数负返回传给发送方；回包发送失败可发生在修改之后。扫描期间原控制socket未持续读取，队列拥塞是候选，未现场测队列，不称已证根因。

本轮随后使用**新MGMT socket**单次重载原参数，并确认匹配Success，目标原值8/8/99/500已恢复；不清bond、不复位控制器、不再连接。当前BlueZ Connected=true仍可能是失效缓存，不当可用状态。

本地工具已改：回退使用独立新socket，发出错误不盲重发；将connected_20s改名connection_event_without_disconnect_20s，明确只是事件观测。修改后语法检查通过；新回退流程与本次实际手动fresh socket操作一致，但尚未再执行整个物理试验。

下一优先核对成功事件的handle、紧随特性命令载荷及控制器状态码/时序，排除事件解析/数据传输异常；再决定是否执行既有54/0单变量方案。需再次按键先等用户回复，不在失效Connected态叠加试验。
