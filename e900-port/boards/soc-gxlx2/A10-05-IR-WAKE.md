# A10-05 红外接收、原机键表与低功耗唤醒

2026-12-10，仓库基准 `d3c155f824`。固定 Linux `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41`，实际 DTB/SYSTEM 来自 run47465732933。旧机原厂与借用 Android BL301 按已有 SHA-256 分别核对并离线运行。

| 阶段 | 实际分发和证据 |
| --- | --- |
| Linux 接收 | 实际 `/meson-ir` DT 为 `amlogic,meson6-ir`，MMIO `0xc8100580`，pulse-inverted，无 `linux,rc-map-name` 或 `wakeup_protocol`。驱动选 REG1 RAW 模式，按上升/下降沿将事件交给 rc-core，probe 的初始键表为 rc-empty。此处按 DT 选择寄存器布局，没有 CPU 数值比较。实际启动日志记录 meson-ir 和 LIRC 注册。 [启动日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz) |
| Linux 键表与 Kodi | 原厂 Android `remote.conf` factory_code `0x4cb30001`，标准 NEC 地址 B3，Power 命令 DC，Down 为 D2。逐项比较当前表与备份得 37 个 scancode，预期略去 D6/88/9A。历史现场在原始 NEC 帧中抓到 B3/4C/D2/2D，并在加载 B3D2 后看到 LIRC KEY_DOWN。旧版漏打包，用户目录完整键表恢复使用。新 SYSTEM 已回读 `/etc/rc_maps.cfg`、`e900v21c.toml`、`70-infrared.rules` 三份与源码逐字节相符。规则优先读用户目录 rc_maps.cfg，因此现有用户覆盖下的功能反馈不能验证新 SYSTEM 的默认选表。 [原始遥控证据](../evidence/network-ir-20261203/README.md) |
| Linux 交接给低功耗固件 | meson6 suspend 备份 IR 寄存器，再按 DT override 或 last_protocol 切硬件解码，shutdown 同样准备硬件解码，resume 回写备份。归档进入睡眠时确实记录无 override、last protocol=0（走默认 NEC 模式）。这些函数配置时序和模式，未写 B3DC 键表或 BL301 匹配器，也没有为 IR IRQ 调用 `enable_irq_wake`。因而 `freeze` 上的红外恢复需要另证，不能套用 BL301 模型。 |
| AO 固件匹配 | 原厂和借用 BL30 正文相同，已知将 IR42 写入共享槽 `0x1000d394`。不同的 BL301 分别从 `0x1000b654` 和 `0x1000b6c0` 执行 detector，确认 IRQ42 并清槽，读取 status `0xc8100598` bit3 和 frame `0xc8100594`，与内部表或非零用户码比较。NEC Power 原始顺序 B3/4C/DC/23 对应固件字 `0x23dc4cb3`，两份内置表均有。只读复现实际 Thumb 指令，在 mode 0/1 均验证 Power 命中 reason 2，普通 Down、无就绪、无 IRQ 和零码继续等待，模型中预置用户码时可匹配 Down。测试直接给共享槽和 MMIO 输入，尚未验证运行时用户码写入入口、硬件解码和电源轨。 [可复跑模型](../evidence/ir-wake-20261210/check-detector.py) · [原厂来历](../FACTORY-BOOTLOADER-WAKE-20261201.md) |
| 其他路径 | 借用 U-Boot 的 `preboot` 执行 `irremote_update`，是已上电后的启动/恢复选择。归档 CoreELEC inject_bl301 配置含通用 remotewakeup 变量说明，但无此 E900 DT ID 的匹配条目。普通键表、U-Boot 启动选择与实际待机匹配各自独立。 [既有 ENV 读回](../evidence/boot-chain-20261203/environment-public.json) |

## 残余问题及下一次验收

- **已复现 IR 寄存器交接不完整。** 固定 `meson-ir.c` 快照止于 REG1、STATUS 等主寄存器，RC5/RC6 分支另写 REG2、DURATN2/3，RC5 还写 REG3。提取实际保存、配置和恢复函数，用模拟 MMIO 复跑，NEC 对照保留这组扩展字段，RC5/RC6 恢复后仍留低功耗配置。E900 DT 没有协议 override，原机键表启用 NEC，归档该轮也走 NEC。硬件上扩展字段是否可访问、被谁消费，以及固件是否另改这些字段，仍需真实寄存器对照才可决定修法。
- **Linux 唤醒原因与系统恢复已分开。** 较早现场有按原装红外电源键后 LED、同 boot 内核恢复日志的记录，随后仍发生 WCN 问题；那轮 CEC reason=0，不能把它写成实测 AO reason 2。下次若验收，以实际 BL 摘要、same/new boot、AO reason 2、PM 返回和 HDMI/Kodi 分别记结果，区分深睡恢复、带电关机启动与物理断电。先用用户确认可操作的设备，并保留普通键和无输入对照。 [恢复现场](../evidence/build297/bt-off-resume/netconsole-after-ir.log)
- **主机结果。** 固定 CoreELEC 的真实 image overlay 检查通过，归档 SYSTEM 逐字节回读通过，原厂/借用两份 detector 共 24 个用例通过。上游 IR 性能旧对照只覆盖 LIRC→Kodi，单键 2.76–34.40 ms，IR 解码前与真正上屏时间仍未知，保留用户暂缓延迟调查的决定。 [旧延迟记录](../REMOTE-LATENCY-20261128.md)

本轮只归档，没有开展新挂起或刷写。下一 A10-06 核浅睡、深睡与关机的系统入口和无线恢复依赖，0067 独立验收。
