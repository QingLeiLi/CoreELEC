# A10-06 浅睡、深睡、关机与无线恢复

2026-12-10，仓库基准 `6203dd7a20`。核对 Linux `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41` 的 PM 入口、现有补丁、run47465732933 的 SYSTEM 及各轮原始记录。

| 入口 | 系统路径和最强已有证据 |
| --- | --- |
| `freeze` | 直接写 `/sys/power/state` 经设备 suspend/noirq，固定内核启用 `CONFIG_AMLOGIC_MODIFY`，先下线非启动 CPU，再进 `freeze_enter()`。分支在 syscore 和平台 PSCI enter 之前退出，跳过 GX 固件定时器交接。历史关闭 BT 一轮实际持续 6.436 秒，首个有线 Magic 后约 96ms 结束等待，随后 eth0 IRQ26 和 PM 返回 0；网卡中断的 wake 事件在判明 IRQ 原因之前发出。原本要求的 10 秒静默窗未达到，同配置无包对照缺失。有线 Magic 因果仍缺一次受控重复。 [原始 trace](../evidence/build297/freeze-wol/after.trace.gz) · [轮次说明](../SUSPEND-ISOLATION-20261129.md) |
| `mem` | 设备挂起后关 IRQ，先 syscore，再查 wakeup pending，成功进入 GX PSCI CPU_SUSPEND。0055 把 GXLX2 enter 错误带回调用者。syscore 成功后，因 pending 放弃进入也会调用 syscore resume。读到相同 boot、实际间隔及 AO reason 才能区分进入过深睡与提前退出。run47076789435 有 resume reason 10、18.965 秒后恢复、有线及 Wi-Fi 网关各 2/2。 [PSCI 契约](A9-05-PSCI-BL31-ABI.md) · [实机结果](../evidence/emmc-v3-resume-20261203/summary.json) |
| `systemctl suspend` | 经 systemd sleep hooks，再写选中的内核 state。run47465732933 的 vendor drop-in 只设 `HibernateMode=false`，并允许 `/storage/.config/sleep.conf.d` 覆盖。判现场 mode 看 journald、PM trace 或试验实际写入；直接写 state 的上述两个实验均不能验证 systemd hooks。 |
| `systemctl poweroff` | 服务关停后经设备 shutdown 和系统关机。对照 pstore 有 `reboot: Power down`、0064 guard rejected；等待 61.552 秒后 Magic，返回时为新 boot。缺独立唤醒原因和 PHY 供电观测。红外 BL301 detector 在模型中支持 mode 0，实机带电关机唤醒另验。 [关机对照](../evidence/poweroff-control-20261205/README.md) · [有线边界](A10-03-ETHERNET-PHY.md) · [红外模型](A10-05-IR-WAKE.md) |

## 定时唤醒与恢复

有线 WOL 启动服务用 `ethtool` 判断 Magic 已启用。旧脚本把 `Supports Wake-on: g` 的能力行也当成 `Wake-on: g` 当前状态，主机用同时返回 `Supports Wake-on: g` 和 `Wake-on: d` 复现了未启用的误判。现只认当前状态行。实际镜像 overlay 中的脚本通过主机对照，`d` 会请求一次 `wol g`，已有 `g` 不重复设置。真实休眠和带电关机的 PHY／唤醒原因仍待验。

- **自动醒来。** 无包对照请求固件 `time_out=45`，记录 49.533 秒和 legacy reason 0；另一无线 Magic 试验真正睡 49.538 秒并读到 AO reason 7，确认那次是兜底计时器。前一轮现象与显式计时安排相符，尚无 timer=0 后无包自动醒的可归因证据。0058 在 GXLX2 的 syscore 写零并于恢复清空软件和 AO 寄存器；主机真实函数覆盖下一次 mem 不复用 45。TF/USB、CEC 和网络候选原因需按实际 wake 源观测。0057 的 Linux 诊断 timer 自 PREPARE 计时，依赖中断和 timekeeping，可在慢进入或恢复过程中转储，提醒日志不能充当固件唤醒原因。 [零包旧对照](../evidence/build297/wol-control-bf0ce4ce/summary.json) · [无线负对照](../evidence/wowlan-recheck-20261203/summary.json)
- **WoWLAN ARM 装配已证，物理条件未齐。** run47465732933 SYSTEM 的 `uwe5621_bsp_sdio.ko` 含 `e900_wowlan_host_wake`，`sprdwl_ng.ko` 含过滤返回码和 subcmd。0007 仍为板型、真 2a、模块加载参数三条件，默认关。实验 BL30/BL301 在模型中才加入休眠 source bit5、GPIOX7→IRQ9→slot2→reason5，mode 0 沿用有线候选。旧实机无线 Magic 20.060 秒发送、49.538 秒由 timer 恢复，不适用于配套实验 BL。物理最后一段还需先确认 AP 转发、CP 已接收过滤命令、CP 实际输出与 M3 IRQ，再看有线独立记录和恢复通信。 [配套候选与模型](../WOWLAN-ADAPTATION-20261203.md)
- **复现过滤控制的观测限制。** 从真实 `sprdwl_set_wakeup()` 提取 GNU89/99 对照，在一次 cfg 同时请求 Magic 和 Disconnect 时注入 Magic `-ETIMEDOUT`、Disconnect 成功，最终 last_result=0、last_subcmd=2。该参数语义仍是最后一条命令，成功读回不能代表全部过滤器生效。验证单一 Magic 时同时核本轮 subcmd=1 和时间对应日志；未来若要支持组合验证，保留每项状态或首错，并对齐配置代次。本轮未改过滤策略。
- **恢复成功分层。** 依次核 CPU/PM 返回、IRQ47 类型重放、SDIO TX/RX 与 FD09/POWER_SAVE ACK、实际有线和无线通信，以及 HDMI 和 Kodi。旧故障 `POWER_SAVE` 缺 ACK 在 dump 前，之后的 CMD53 超时来自转储阶段，不能把它提前为首故障。已有实机单轮 GPIO 重放及双无线控制 ACK；Wi-Fi 有地址、SSH 可达与遥控器/电视画面分别验收。旧电视屏幕恢复的 0061/0062 次序另查实机配对，不能从 PM 返回 0 推导完成。 [恢复证据](../evidence/wowlan-recheck-20261203/README.md) · [HDMI 路径](A5-03-HDMI-DISPATCH.md)

主机复跑 PM 单写、PSCI 错误传递、诊断 timer、无线 PM/一次性固件 timer、WoWLAN C/Thumb 及 HDMI 次序检查均通过。本轮未改固件或触发设备状态。A10 白盒归档至此，下一 A11-01 核 Kodi/GPU 选择及实际 SYSTEM 装配。0067 独立验收。
