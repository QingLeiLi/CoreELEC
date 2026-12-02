# 685首轮WOL：固件入口被拒绝，非真正深睡

以下是冷重启后实际取回日志纠正的结论，覆盖本文件此前“可能PM卡住/after日志未保存”的待定判断。所有after.trace/dmesg/returned已在故障期间成功写入eMMC，冷断电后取回。无pstore残留，但不需要用推测替代这些实际日志。

## 同步事实

- 用户授权一次WOL验证，boot2d70637d双无线开启，timer45，唯一systemd脚本请求mem。
- 请求epoch1796221480.935756，脚本以EINVAL返回epoch1796221483.742059；首Magic1796221500.513734，即脚本已返回约16.77秒后才发包。
- 实际内核有两组suspend entry/exit；两次CPU固件入口都是level1/return-22，Suspended for0.000。没有真正深睡，本轮不能证明WOL有效或无效。
- 首次恢复CP由cached0实际wake成功status6，RXready、BTchannel3与Wi-Fichannel8均ret0，HCI fd09 ACK0；2042 ACKstatus12不是正常成功，现有包装没有传播状态。
- 第二次恢复ap_wakeup_cp返回-74，0003按设计跳过通道命令、仍恢复IRQ/flags，sdio:8800:1 resume async报-74；PM仍完成late_resume与suspend exit。
- 四CPU trace overrun/dropped0，错误回调见nonzero-pm-callbacks.json。之后双网不可达、屏幕黑/遥控无反馈是真的，但不能说是这次PM仍未退出；后来用户断电恢复。

## 两项具体缺陷与修正

1. 新685源码板DT继承system-sleep-0 arm,psci-suspend-param=0x20000；旧USB297已验深睡DT为0x10000。该运行时修正遗漏于源码，现补板级DTS并加validate-board拒绝回归；PSCI函数ID/其他板不变。使用本地固定内核DT引用树真实cpp/dtc编译后读回0x10000。当前运行DT尚未更新，根因因果仍需受控同板对照确认，不能把源码改好当已恢复WOL。
2. 测试脚本用Python文本缓冲写sysfs。相同错误RawIOBase复现：一次with f.write('mem')遇EINVAL，close期间raw.write调用两次；与两组内核尝试一致。新增pm-state-once.py只做一次os.write，错误/短写不重试；host mock覆盖ok/EINVAL/short及close。以后PM脚本必须调用此入口，禁止BufferedWriter/Path.write_text写state。

## 日志链补齐

新boot6eac8a18网络已恢复，实际固件timer0/tracernop。PM netconsole模式不再错误依赖video init wait。接收端先绑定Mac .36:6666，modprobe发READY后真实收到12包含标记；持续接收器又实际收到LIVE_RECHECK（boot6eac8a18），记录于recovery/netconsole-test.json及netconsole-live-excerpt.log。这只证明当前NIC正常时UDP工作；NIC暂停前/恢复后缺包不自动等于CPU没运行。

当前只准备/修源码，未再次挂起、未部署新DT/启动参数。下一受控试验必须：新DT0x10000读回、gx_pm.e900_pm_timeout=30由启动参数启用并读回、receiver真实标记、unbuffered单写、实际进入深睡时刻，再按Magic/无包对照判断。保留有线回程和现场恢复条件，错误即停止。
