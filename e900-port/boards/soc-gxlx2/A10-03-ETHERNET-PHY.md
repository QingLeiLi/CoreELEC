# A10-03 有线 Ethernet、双网接管与唤醒

2026-12-10，仓库基准 `967dea6998`，Linux `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41`。核对 AMLogic PHY、stmmac、板级 DT 与既有现场记录。

## 绑定与写者

- **保留 DT 分发。** run47465732933 内部读回的 `/ethernet@0xc9410000` 为 `amlogic, gxbb-eth-dwmac`，`internal_phy=1`、`phy-mode=rmii`、`mc_val_internal_phy=0x1800`、`wol=1`，选 `internal_eth_pins`，无外置复位/strap GPIO。绑定选择 `.g12a_phy=false`，vendor `network_interface_setup()` 从 DT 编程 RMII、PHY 地址、模式及使能，并把 `wol` 交给 `support_internal_phy_wol`。启动归档的 MDIO 地址 8、ID `01814400`、100Mbps Full 对应这个分支。MAC 速度回调也用该设备数据。没有依据把它切到 G12 PHY 分支或按 CPU 大小调度。[启动原始日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz)
- **四个独立环节。** PHY `internal_wol_init()` 通过 MDIO WOL bank 写当前网卡 MAC、控制和中断，逐次访问未检查返回。PHY suspend 清 link IRQ，在板级 flag 为 1 时跳过 `genphy_suspend()`。MAC 的 ethtool `Wake-on: g` 是软件 `wolopts`，setter 控制 device wake 并对 IRQ 增减 wake 引用，已有开机脚本在 g 时跳过重复设置。MAC suspend 在 device wake 可用时写 PMT bit 5，vendor 分支用固定值；随后还需板级供电、AO 唤醒条件和 BL 报告。分别观测 PHY、MAC、内核 suspend 与固件结果。
- **legacy 全局字段有适用范围。** legacy setup 的 `internal_phy` 是局部值；G12A setup 才写同名意义的全局 `is_internal_phy`。legacy suspend/resume/shutdown 中受此全局值保护的模拟 PHY 分支不会因 E900 DT 的 `internal_phy=1` 自动执行；resume 另有独立 reset 分支，有线真实恢复已有证据。单改全局字段会改变模拟关断和恢复，缺少本板电气依据。
- **独立错误路径缺陷。** legacy setup 在缺资源或映射失败时可返回 NULL。vendor probe 未在保存 `dwmac->reg` 后处理失败，随后可能注册带该指针的速度回调，回调会访问它。归档正常启动不命中该路径。候选是传递 setup 错误并进入已有清理路径，单独验证故障注入及其他板分支。
- **活跃状态 MDIO 观测缺口。** 归档 11.282s 有一次 `wol_reg12[12]==0`，13.331s 建链。日志来自 `internal_phy_read_status()` 的 bank 1/reg12 读回，驱动仅在其缓存的 link 已上且速度非 10M 时累计，阈值 15 后调用 `reset_internal_phy()`。现有读写路径未单独识别 MDIO 传输负值和 bit 清零，reset 路径只显式调用 `internal_config()`，完整 config/resume 路径才明确执行 `internal_wol_init()`。一次日志与实机 WOL 失败尚无配对。若再出现，先分别记录 MDIO 访问返回、错误计数、复位是否实际执行及复位后 WOL bank/网卡 MAC；reg12 bit12 的硬件语义待手册确认。禁止仅凭日志名称把该字段当 Magic 唤醒使能。[启动原始日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz)

## 实机证据的边界

|场景|已有结果|
|---|---|
|双网接管|同 boot 让断链的 wlan0 /24 排在前面，eth0 入包/回包 5/0；只开忽略失链路由变 5/5，关掉回到 5/0，两卡 MAC 始终不同。另有实际拔/插网线，SSH 与 ping 在 wlan0 和 eth0 间切换。现行 overlay 对 eth0/wlan0 设置 `ignore_routes_with_linkdown=1` 与 `arp_ignore=1`。前者依赖正确 carrier，后者控制 ARP 答复；原始 PM 丢 SSH 当时缺完整查路由与入包采样。[同 boot A/B/A](../evidence/route-order-20261203/README.md) · [实拔插](../evidence/todo-onsite-20261204/network-handover.json)|
|有线深睡|run47076789435 同 boot 实际 suspend 18.965 秒，固件唤醒原因为 10/`ETH_PHY`，恢复后双口到网关各 2/2。该轮无屏幕观察。 [原始摘要](../evidence/emmc-v3-resume-20261203/summary.json)|
|关机|0064 默认关闭，运行时启用后 guard 还要求真实 CPU 2a、精确板 ID、DT 内部 PHY、匹配驱动 PHY、接口行政 up、设备 wake 和 Magic 选项，以及无平台 suspend/exit 回调。一次对照记录先出现 PHY suspend 保留日志，随后 guard 被拒绝、执行 Power down；SSH 不可用 61.552 秒后发送五个 Magic 包，出现新 boot。没有关机唤醒原因为 `ETH_PHY` 的记录和物理供电观测。PHY 在关机前的 release 中可被解除绑定，随后守卫无有效 PHY；该次拒绝具体字段缺读回。还缺一轮同时记录关机前后 carrier/PHY、守卫字段、AO/BL 唤醒源与新 boot 的验收。[关机对照](../evidence/poweroff-control-20261205/README.md) · [关机调用链](../evidence/poweroff-control-20261205/PHY-SHUTDOWN-ANALYSIS.md)|

主机复跑 `check-poweroff-wol.py`，实际 0064 函数在 GNU89/99 的 4096 组 guard、回调排除和 quiesce 错误用例通过。本轮只更新证据与待办，未构建 ARM 或触发设备状态改变。下一 A10-04 核蓝牙绑定与恢复，0067 独立验收。
