# A9-05 PSCI、BL31 和唤醒反馈

2026-12-10，仓库基准 `287eb6c98a`。对照有效内核的 `gx_pm.c`、Linux 固定 revision `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41` 的 PSCI/SCPI 源码、run47465732933 的两份 DTB 与内核 IKCONFIG，以及此前实机 suspend 和 BL 容器验证。

| 环节 | 已核接口与证据 |
| --- | --- |
| Linux → EL3 | 两份 DTB 的 `/psci` 都是 `arm,psci-0.2` / `smc`；所有四个 CPU 指向唯一的 `system-sleep-0`，参数 `0x10000`。归档启动日志报告 PSCIv0.2 和 GX suspend level 1。IKCONFIG 确认 `AMLOGIC_MODIFY`、`ARM_CPUIDLE`、`ARM_PSCI_FW` 均启用。 |
| `mem` → CPU_SUSPEND | GX probe 在精确 PSCI 0.2 时安装平台 ops，选择 CPU0 idle state 引用数作为层号。进入时 `arm_cpuidle_suspend(1)` 经 PSCI finisher，以 native64 `CPU_SUSPEND` 传 `state[0]`、`virt_to_phys(cpu_resume)`、context 0。本板不走 PSCI 1.0 的 `SYSTEM_SUSPEND` 探测和入口。 |
| 关机与重启 | 通用 PSCI 初始化登记 `SYSTEM_OFF` 和 `SYSTEM_RESET` hooks。是否进入板级唤醒等待、PHY/DDR 状态以及返回后走恢复还是新引导，仍依各阶段的固件和实机结果。带 BL30/BL301 关机网络候选的封装回读保留 BL31 字节，不能替代验证其关机分支。 |
| 唤醒反馈 | GX syscore resume 从 DT 指定 exit 寄存器的高四位读原因，并写入 cached method；`suspend_reason_show` 则经 SCPI mailbox 的 `WAKEUP_REASON_GET` 取值。固件倒计时由另一个 debug 寄存器传递，当前 2a 在 syscore resume 后清零。Linux 的 `e900_pm_timeout` 是独立诊断定时器，需要 Linux 时间和中断恢复才可执行。 |

旧 `0x20000` 的受控试验在 0 秒内实际返回 BL31 原始 `INVALID_PARAMS (-2)`，且发生在发包之前。用实际代码验证：Amlogic 扩宽 type mask 后，Linux 对 `0x10000` / `0x20000` 都判为合法且需要恢复入口。标准 mask 下只接受前者；普通 Linux errno 映射会把固件 `INVALID_PARAMS` 和 `INVALID_ADDRESS` 都变成 `-EINVAL`。0055 已使 2a 向上返回真实 Linux errno。另一次 `0x10000` 归档确有 18.580 秒睡眠、CPU 返回 0、设备 PM 完成和用户态返回；同轮 reason 0 且端到端网络和画面未恢复。这组证据确认受测固件接受 `0x10000`，单靠此轮无法确认 Magic packet 的来源或功能全恢复。[原始拒绝结果](../evidence/build296/extended-regression/wowlan/suspend-raw-status-binary/trial-result.json) [真实休眠与回收](../evidence/wol685-state10000-20261202/README.md)

**已证接口缺陷。** `suspend_reason_store` 对 `kstrtouint` 返回 1 才进入写路径，内核约定转换成功返回 0，失败为负 errno。主机对有效与无效字符串均得到 `-EINVAL`，模拟固件调用计数为 0。它是独立的可写诊断接口，既有休眠、读取原因和计时路径不需要它。若后续处理，需先确认厂商写接口合同，本批保留现状。

**固件适用范围。** 原厂备份与实际借用过的 Android 引导容器不同。可比较的回读归档给出借用 BL31 明文 SHA-256 `75880bbed592248a891bbb0f86e7d4a73794cc4d20147920a869221593401b58`，容器中的 BL31 加密段 SHA-256 `28e9228b3d11e2893c80552e13b84fd719336cad88443e6823723a226af65cf5`。现有 BL30/BL301 改动和 BL31 装载器主机验证仅覆盖封装、传递及已核实的分支，不能证明其它 BL31 接受这套 DT 参数、关机能被网络唤醒或 DDR 电源状态。本轮未重新读取运行设备的 BL。[原厂与借用版对比](../FACTORY-BOOTLOADER-WAKE-20261201.md) [BL31 来源与封装](../evidence/poweroff-wol-20261204/pack-verification.json) [装载器对照](../evidence/poweroff-wol-20261204/loader.json)

主机跑过原始 PSCI masks/errno、实际 wake reason store、`check-pm-suspend-result.py` 和 `check-pm-timeout.py`。未改固件策略。A9 的已知接口和剩余实机条件已分别入账，下一 A10-01 核板级 DT / eMMC / SD 启动与实际状态。0067 照旧独立验收。

源码 SHA-256：有效 `gx_pm.c` `186ccc85e063d29582e48cfde7036725d23f4f7d9fd6846266e0a4a1db45685a`，固定 `psci.c` `4dffc76f670afd8dc4520c9ac4f32d1d2adaa2007090c517deb9341f317f4267`，`psci.h` `16c035431d5b5fe55e804b55f17b2886af75c450a0fa42c67cb319f9da019c53`，`scpi_protocol.c` `692d7dffe02a5be029ecb669339efd9514caf54b9609f7534ce3c9191411cc5b`。[归档启动日志](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz)
