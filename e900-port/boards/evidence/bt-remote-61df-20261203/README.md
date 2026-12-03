# 新模块蓝牙遥控基线：收到广播，但建链被内核超时取消

用户已遮挡红外并按方向键。实际61df/ab350b4b，保留原paired/bonded/trusted及8/99/5000ms参数，没有重配、改interval、latency或关Wi-Fi。先开被动btmon/独立trace和限时LE扫描，收到目标0C:F3:DE:B4:9C:1F广播（RSSI约-32dBm），仍未生成遥控器HID输入节点。

[目标事件去密钥摘要](summary.json)：目标广播在btmon相对267.656秒触发自动LE Create Connection，控制器接受；约269.679秒Cancel完成，随后Connection Complete status0x02。独立trace直接看到process_adv_report→hci_connect_le，然后le_conn_timeout→hci_abort_conn→__hci_abort_conn，不能再只说“2秒像是超时”。手动connect发生更晚的trace6183.613秒，没有观察到建链成功；不把它当第二次有效有广播试验。

这轮故障在建立LE连接之前，尚未进入认证/ATT/HID；不能归咎按键映射，也不能声称数据批处理修复已解决连接问题。新模块观察窗multi=0、RX/TTY/TX/recycle错误0，仅表明本窗没覆盖多节点，不排除其它场景。

原始btmon可能包含密钥和周围设备，仅保存在summary所列盒子私有目录，不复制或提交Git。observer到期已保存函数trace并清理独立实例；限时扫描自动结束，原配对未删除。

下一按既有计划，用新模块同boot做目标latency0单变量参考，若仍失败再对照之前成功连接过的interval54/latency0。每轮必须先让观测和参数准备就绪再请用户重新按键；广播没命中则无效，不将旧模块结果当新模块对照。需要再次物理按键时等待用户回复。
