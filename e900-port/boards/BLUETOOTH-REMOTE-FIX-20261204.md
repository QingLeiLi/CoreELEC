# 联通BLE语音遥控器修复记录与当前基准

更新：2026-12-04。机型E900V21C/GXLX2、UWE5621；盒子当前为CoreELEC61df00bf99/run47076789435，boot `ab350b4b-40ca-43ef-8585-be510dce41d7`，eMMC系统。BlueZ5.75，Linux4.9.269。

本文为开发记录；新用户刷机路线仍独立于调试记录。阶段原始抓包/配对备份可能含密钥，仅存设备私有目录，不随源码发布。

## 当前可用状态

- 用户已确认蓝牙方向/菜单操作正常；默认GAP、遥控器原生10ms/latency99，无54/0覆盖。最后核对Connected=yes，抓包64条HID通知、无断开。
- HID设备：蓝牙总线0005，VID0416/PID0300，名字`联通BLE语音遥控器`。event4是本次枚举结果，规则不依赖事件编号。
- 用户确认返回键临时修正后能返回上一层；持久规则实际触发后已读回验证。
- **不是完整新固件验收**：盒子仍加载临时蓝牙模块，MTU正式源实现已接入decoder构建、ARM与实机替换待验；普通待机后定向重连、盒子休眠/恢复、整机重启后完整蓝牙功能尚未通过本轮验收。

## 修复链和证据

|阶段|直接证据|落实与边界|
|---|---|---|
|断开状态错误|失败的内部0406 status0x12仍置dis_flag100；真实原函数可复现吞后续复用句柄的断开事件|wireless0008修复，已选入decoder；本机二进制含对应两处改动。不能据此宣称RF断链已修|
|区分建链与认证|8/99自动连接2秒取消；8/0成功事件后reason3e；54/0可到加密但旧bond返回0x06|HCI所发LTK/EDiv/Rand与host缓存一致；备份后一次重新配对，加密status0；不能仅由0x06确定哪端丢bond|
|服务发现重复停点|CCCD写成功，DeviceName0x0003读无响应；临时禁GAP后进展到ReportMap0x002a读无响应|GAP禁用只用于隔离；后续已撤销，不能作为最终修复|
|连接参数候选被收敛|8/99后一次覆盖54/0实际完成仍断链|当前已撤销覆盖，原生8/99在MTU修正后可工作，不持久化该参数hack|
|MTU与长属性|原协商28，收到的ATT最大23；修正后的MTU双向限制下，ReportMap169字节按22字节分8段读完，HID出现|当前模块限定当前句柄的实验改包仅用于验证，不能直接发布为通用驱动|
|真实按键|首次上下左右各按下/释放8条蓝牙HID通知，用户确认菜单响应；撤GAP/参数覆盖后64条通知、操作仍正常|event4读监听当轮未捕获事件，不能冒称evdev已记录；蓝牙通知和用户反馈为实际证据|
|返回键|usageF3两次按下/释放确实收到；EVIOCGKEYCODE查询700f3→128/KEY_STOP|仅目标设备改158/KEY_BACK，用户验证能返回；随后udev规则128→158实测通过|

逐轮文件、时间线与无效实验边界见[证据汇总](evidence/bt-disconnect-binary-20261203/README.md)。较早记录[蓝牙调查](BLUETOOTH-REMOTE-20261203.md)保留历史结论，不能覆盖本文当前状态。

## 返回键如何固化

规则源：`e900-port/config/99-e900-unicom-ble-remote.rules`。

同时匹配输入父设备的以下属性：

- 名字`联通BLE语音遥控器`；蓝牙bustype0005；vendor0416；product0300。
- action为add/change，subsystem=input，节点为event*。
- 设置 `KEYBOARD_KEY_700f3=back` 和 `KEYBOARD_KEY_c03ff=c`，由 udev keyboard builtin 应用。Kodi 将 C 解释为当前选中项的上下文菜单。

不绑定单个MAC、不绑定event4，不改其他按键、红外键表、Kodi全局STOP动作。相同名字/VID/PID的同款设备可使用；不同名字的其他遥控器需独立观测，不能直接扩大匹配范围。

构建入口`e900-port/scripts/install-patches.py:image_overlay_files('decoder')`将规则复制到：

```
projects/Amlogic-ce/devices/Amlogic-ng/filesystem/usr/lib/udev/rules.d/99-e900-unicom-ble-remote.rules
```

因此最终SYSTEM为`/usr/lib/udev/rules.d/...`，不要求用户每次手动修。baseline/identify/hdmi不引入该规则。镜像覆盖字节与规则源一致已检查；新完整镜像ARM/启动验收未执行。

当前盒子的持久用户规则为`/storage/.config/udev.rules.d/99-e900-unicom-ble-remote.rules`（/etc/udev/rules.d指向此目录）。它与源码字节相同。实际核验流程：读回当前158→暂设128→仅触发目标event4 change→udevadm settle→读回158；有异常时保留158回退，不断开蓝牙。此次已通过。将来镜像自带同名规则后，用户目录规则会优先；只在确认两者一致后清理重复用户副本，不影响当前使用。

## MTU源码集成状态（2026-12-04更新）

唯一实现为`e900-port/patches/bluez/0001-opt-in-att-mtu23.patch`，已加入decoder安装/构建前测试；旧candidate patch和测试重复副本已移除。固定源码fixture来自BlueZ官方5.75，Git文件与发行源逐字核对。

bt_gatt_exchange_mtu显式开关为1才限制LE本机发送及保存MTU≤23，mtu_cb按min(本机,peer)计算；不改L2CAP socket配置、不改RX包、不依赖handle16。经典蓝牙保持。E900镜像服务通过精确board DT ID默认开启，其他板关闭；`/storage/.config/e900-bt-att-mtu23`写0可关闭。该板上BlueZ所有LE ATT受上限影响，其他BLE设备的吞吐/兼容仍待回归，不能把限定板型写成限定某只遥控器。

实际BlueZ函数GNU89/99测试、板型/关闭开关/畸形配置、镜像接线、全补丁应用和缓存回归通过；BlueZ补丁变化只清BlueZ。盒子独立oneshot验证服务环境交接通过，没有重启蓝牙。**ARM新BlueZ构建和源码替换后的配对/重连未验；当前仍用临时模块，不宣称正式镜像通过。**详见[本轮源码接入与卡点](evidence/todo-onsite-20261204/README.md)。

试验中两处错误已单独记录：socket ExchangeMTU23被旧L2CAP ABI拒绝，已回退；首版TX匹配12字节漏掉SITM实际补齐至16，后经真实对齐函数及ARM64仿真修正。只有修正版形成有效双向对照。

## 蓝牙 HID 实测键码（2026-12-15）

联通 BLE 语音遥控器，VID:PID `0416:0300`。从此设备的 hidraw 报告读取，按下和释放均收到。下表记录原始用法码。收到报告与 Kodi 动作分别验收。

| 实体键 | HID 用法页 | 用法码 |
| --- | --- | --- |
| 上、下、左、右 | Keyboard `0x07` | `0x52`、`0x51`、`0x50`、`0x4F` |
| 确认、返回 | Keyboard `0x07` | `0x28`、`0xF3` |
| 主页、菜单 | Consumer `0x0C` | `0x0223`、`0x03FF` |
| 音量＋、音量－、静音 | Keyboard `0x07` | `0x80`、`0x81`、`0x7F` |
| 频道＋、频道－ | Consumer `0x0C` | `0x009C`、`0x009D` |
| 数字 0 | Keyboard `0x07` | `0x27` |
| 数字 1–9 | Keyboard `0x07` | `0x1E`–`0x26`，按数字递增 |

实物没有独立的播放暂停、快进、快退或四色键。用户在播放时用确认键控制播放暂停，用左右方向键快进和快退。

菜单映射通过 IPTV 列表实测。之后出现过一次按键集中生效，临时撤回了当前盒子的菜单规则。撤回后的方向键对照恢复即时响应，集中生效的阶段及原因未确定。

## 余项

2026-12-15 实机校准确认返回键可退出 IPTV，菜单键原始蓝牙消费页用法为 `0x03ff`，内核原映射为 `KEY_UNKNOWN`。临时映射为 `KEY_C` 后，用户确认 IPTV 频道的上下文菜单可打开。主页、音量加减及静音已收到各自的蓝牙报告，界面动作待单独确认。 当前盒子的持久规则通过 `udevadm verify`，重新触发该输入节点后读回两个映射。已验证 decoder 镜像覆盖层包含同一规则，新镜像首启待验。

Kodi 界面动作待逐一确认：主页、音量加减、静音、数字和频道。语音键的原始键码待采集。语音键报告到达与语音采集/识别是不同验收项。

电源键/唤醒另测：区分蓝牙、红外和盒子深睡唤醒；不要用当前菜单输入验证代替电源管理验收。普通遥控器待机后的定向重连、冷启动、新固件持久化和长时间稳定性也仍待验。物理操作先与用户确认；不为逐键验证擅自触发关机/休眠。

回退返回键规则：移除当前用户规则并reload；本次活动设备可用EVIOCSKEYCODE恢复128。该操作会恢复此前返回键无响应行为，仅作排障。系统自带规则的修改需要重新构建镜像，或通过同名用户规则有意覆盖。
