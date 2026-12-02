# Wi-Fi、蓝牙与自动唤醒：修复范围与剩余验收

用户要求三项都修。当前实机build297，BL已授权写入候选；本轮只读源码与主机测试，**没有新增实机挂起、重启或刷写**。不能把以下源码修复称为Wi-Fi/蓝牙硬件恢复已通过。

## 三项不能混为一种故障

| 项目 | 实机/源码事实 | 本轮处理 | 状态 |
| --- | --- | --- | --- |
| 自动醒来 | 上轮time_out显式45，无包实际49.533秒退出；这是测试安排，并非证实异常自醒 | 撤销测试参数已完成；另修内核单次deadline残留 | 运行值已0；0058源码待构建 |
| 蓝牙 | BT开启时resume worker停在hci_cmd_send_sync无期限down，PM/user冻结；关闭BT后PM能完成 | 既有wireless0002检查写入、single-flight、有界等待/隔离；本次一起保留 | 主机通过；实机仍旧模块，尚未加载补丁；不能称BT恢复成功 |
| Wi-Fi | resume POWER_SAVE ACK timeout在驱动主动dump前；PM能退出，Wi-Fi NO-CARRIER | 修CP wake错误状态及错误传播，增加少量PM阶段记录；追真实首断点 | 独立缺陷已修；缺ACK根因仍未确定，不能承诺新image必修复 |

## 0058：GXLX2定时唤醒应为一次性

旧gx_pm_syscore_resume只把sys_time_out清0，不清debug_reg；旧syscore_suspend仅在sys_time_out非0时写debug_reg。因此未经过我们手动清0的普通后续睡眠可能复用旧测试值。0058限GXLX2在resume清实际寄存器，在下一suspend即使默认0也明确写0；其它CPU保留旧行为。没有改IRQ、BL、正常WOL/遥控路径，也不禁用用户显式设置的本次定时器。内核e900_pm_timeout=30只转储诊断，不等于固件自动唤醒。

实际函数主机测试覆盖：45→resume软件/寄存器均0→下一轮不复用；原source非GXLX2无参数时不写寄存器，显式时间保持。没有改trace timer。

## wireless0003：CP未醒不能标已醒

真实slp_mgr_wakeup有三处问题：ap_wakeup_cp返回值被忽略；状态读取全失败时slp_sts未初始化仍被打印；超时路径把cached cp2_state标STAY_AWAKING，后续call由缓存跳过唤醒。0003检查GXLX2请求错误并解锁返回；超时保持STAY_SLPING允许后续重试；slp_sts初始ff使失败日志确定。其它CPU保留旧状态转移。

SDIO resume原来忽略slp_mgr_wakeup返回。现在保存它，仍先恢复原临时clock及host IRQ/pm_flags，再在失败时返回而不进入Wi-Fi/BT命令队列。不能在error分支提前跳过enable_irq，否则下一轮disable_irq会计数不配对。没有添加芯片重置/断电/不同GPIO，也没有盲开RESETSDIO或RESUME_POWER_DOWN宏。

该错误处理只有CP唤醒失败时改变路径。当前实机没有wakeup fail直接证据，因此**不能认定它就是POWER_SAVE缺ACK根因**。源码只修独立可证缺陷，不能用“已修”省略首断点验证。

新增日志仅PM边界/失败：

1. pm wake begin：cached state/active_module。
2. 若缓存已醒而跳过，明确日志注明不是hardware check；否则记录实际sleep status和read_ret，或具体失败返回。
3. CP wake结果与RX恢复IRQ/flag。
4. 每个实际注册power_notify通道begin/end/返回，区分先BT channel3还是Wi-Fi8失败。
5. BT0002同步write/ACK/timeout/fault日志。

不全局追高频IRQ，避免上轮CPU0 overrun66874重演。已有function/PM trace仍可按需要另开，日志存在不等于传输已成功。

## 验证与构建

check-pm-radio-errors.py应用真实补丁并执行抽取的真实C函数，GNU89/99覆盖timer单次性、CP请求失败、读失败/深睡状态超时、后续重试、非GXLX2旧行为和resume原clock恢复。实际source清理顺序检查保证host IRQ先于错误返回、错误返回先于通道调用。check-hci-wait和check-wireless-major均通过；check-local全部源码补丁按顺序零冲突、CPU/installer等主机检查通过。首次完整检查受未挂载卷的bt_device.c悬空fixture链接阻断；改为固定Gitblob/SHA256验证的公开源码本地副本后94项fixtures完整通过，不隐瞒该检查前置。

workflow已经加入check-pm-radio-errors，fixture manifest加入BSP sleep/sdio两原文件；installer decoder加入0058及wireless0003。0002也一并存在。**下一需要decoder+image构建**，0058触及内核，不能只更换无线模块声称生效；兼容工具链/源码缓存仍复用，不要求清全cache。不需要改BL或重新刷eMMC来应用本轮Linux修复。

## 下一实机判据

新内核/模块版本读回后：先正常Wi-Fi和BT基准；有线管理回程必须可用，用户能恢复时一次深睡，定时器仅显式测试轮启用，结束读回0。不能在Wi-Fi assert旧现场连续试。

- 若CP wake明确失败：以sleep-status/read errno作为最早故障，不再等3秒POWER_SAVE或HCI无限等。
- 若cached awake跳过硬件唤醒：这是候选分支，有日志后安排单变量核查缓存与芯片状态，不直接强制唤醒当修复。
- 若CP wake成功、RXready后Wi-Fi仍超时：继续窄查第一个command TX/write→IRQ→RX→response match；0003不能解决或排除这一段，必须报告未完成。
- BT fault必须0且实际配对/控制恢复；只完成PM退出不算蓝牙通过。
- 无包普通深睡不应因残留timer提前醒；显式timer轮只作对照，不能当“异常自醒”反复修。

验收应分别报告Linux超时保护、射频功能恢复、网络包唤醒与定时器单次性；当前Wi-Fi/BT实机恢复仍未解决。
