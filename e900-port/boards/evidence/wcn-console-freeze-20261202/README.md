# 免编译 WCN 首故障冻结自测（2026-12-02）

当前 eMMC685 / boot e9b62abb-c88c-49ea-a047-bf2d0aa3eb15，原无线模块未替换，无休眠、重启或无线复位。

## 方法与实测

现有 `printk:console` 的 msg 字段支持条件 `traceoff:1`，匹配 BT0002 的 `quarantined until module reload` 报错。13 个函数覆盖 HCI、TX入队/worker/物理SDIO写、IRQ、SDIO读与RX分发、BT回调及WiFi响应。函数入口仅证明调用，不能证明写成功、返回值或ACK内容。

第一轮独立SELFTEST未命中：console_loglevel=1 抑制 pr_err 到console，不是trigger成功。清理后工具补保存/临时提高至至少4并回退；第二轮同boot独立标记验证 tracing_on 1→0，trigger count 1→0，原始文件在 e900-wcn-trigger-selftest2。标记明确为E900_TRIGGER_SELFTEST，并非真实BT故障。四CPU统计均未丢失。清理后tracer=nop、console trigger为空、printk恢复1/4/1/7、BTfault=N、bluetooth/kodi/connman均active。

已核对 console_suspend=N，工具新增此前置检查，避免直到PM末尾才打印导致误以为首故障即时冻结。仍须区分：冻结发生在console tracepoint处理该日志时，不是fault变量赋值处；并发console锁等可造成延迟。真实PM一轮后的时间/计数/overrun仍需核验。本工具不是wireless0004错误传播修复，也不是ACK缺失根因修复。

## 下一轮

先确认用户可在异常时冷恢复，准备netconsole实收及单次PM helper，再执行：

```
python3 /storage/e900-wcn-resume-trace.py --arm --freeze-on-console-fault --output /storage/e900-wcn-real-唯一目录
```

只一轮mem和已约定的Magic包；回收用相同output加 `--collect`，自动移除trigger/恢复日志等级和trace设置。不得重用已存在目录；不另外启用wireless0004冻结开关。重点对照第一条HCI超时前TX worker/物理写、IRQ47、RX分发及BT回调，不把通道callback的旧ret0当成功。若无故障触发，不能假称首故障已抓到。若失联，等冷恢复取同boot落盘文件，不重复挂起。

本轮只完成无PM触发器自测；真实PM尚未执行。
