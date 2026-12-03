# UWE PM disconnect过滤生命周期：源码缺陷与待验边界

## 同boot事实

设备仍为61df00bf99 / run47076789435，boot `ab350b4b-40ca-43ef-8585-be510dce41d7`。本轮只读，没有重启、重新连接、改参数、清bond或换模块。配对缓存保持原8/8/99/500。

- 内核506.758993发送内部Disconnect0406；506.761083同步ACK status18，即0x12参数无效。随后suspen_disconnect2/resume_null2。bounded-wait fault=N不表示HCI status成功。
- 之后latency0私有btsnoop：LE Complete成功handle16；0.343ms后主机发送Read Remote Used Features，4.406ms后返回0x02未知连接；主机Disconnect随后返回0x12。完整4724记录、drops0，HCI监控侧没有Disconnection Complete。
- `monitor-control.json`仅保留上述控制包，不含SMP、密钥或ACL载荷。原包仍在设备私有`/storage/.cache/e900-bt-evidence/latency-zero-1796310899/capture.btsnoop`。记录的timestamp为btsnoop原始时间基准，比较差值，不当作内核monotonic。

## 源码可证 / 可复现

来源：CoreELEC/uwe5631-aml c9621e32c743ed37bdb54a60f8aa8b329b4bb56f，`BT/tty-sdio/hci.c`，叠加现有0002/0004。

1. recv_kernel_event：匹配内部0406，不论status，一律dis_flag=0x64。
2. rx_data_recv：新LE连接保存handle，但不清旧flag。
3. 同handle的下一条0x05被吞，不送upper_cb；btmon位于其后，不能看到。
4. 内核先向MGMT报告device_connected，再读取remote features；失败后发送disconnect。若后者失败且断开完成未上送，BlueZ可能遗留Connected=true，不能作为HID成功判据。

`check-bt-disconnect-filter.py`提取修改前后实际recv_kernel_event/rx_data_recv，用GNU89/99严格编译运行：旧函数重现失败0406→新成功handle16→真实断开被吞；补丁后上送。覆盖CMD_STATUS/CMD_COMPLETE、普通/Enhanced LE、成功/失败连接、不同句柄、合法PM只抑制一次、非GXLX2维持原行为。HCI sender与PM status回归通过。

## 本地修复0008

- GXLX2失败的内部Disconnect不再取得过滤权。
- GXLX2新成功LE连接清除前一连接的过滤标志。
- 合法内部PM命令原一次性过滤保留；其他CPU不变。
- 在过滤前记录Disconnect status/handle/reason/suppress/match，以及LE连接旧标志，明确btmon看不到的边界；不记录地址、密钥或ACL。

## 下一轮判据

需要ARM构建新无线模块；本轮没有推送/触发Actions或部署。新版本部署后保持原参数和bond先建基线，提前准备btmon、过滤前内核日志和transport计数，再请用户唤醒一次。不要沿用旧模块的幻影Connected状态开始新试验；先检查状态并安排清理，不能仅凭BlueZ true跳过。

- pre-filter看到断开而btmon无：核对flag/match，可直接判定本地过滤问题。
- 两侧均看到断开：按reason及最早协议失败继续，不再猜HID映射。
- 两侧均无断开、features仍0x02：源码修复不能解释控制器丢失句柄，转查CP/固件/链路行为；此时停止调latency，先保留失败证据。
- 真正通过需要加密/ATT完成、ServicesResolved、实际HID节点和按键，不能用“20秒无断开”替代。

**边界**：已证明源码缺陷；未证明这一轮CP确实发过被吞的0x05，也未证明它导致链路本身失败。ARM编译、过滤前实测及遥控器可用性仍待验。
