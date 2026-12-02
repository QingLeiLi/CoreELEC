> 2026-12-03新验收：双接口保护开机自动生效，WiFi正常连接起测，真实睡18.982秒、Magic提前唤醒后无需手工断开WiFi，有线ping/SSH成功，用户确认菜单/遥控正常。WCN fd09/POWER_SAVE超时仍存在，不能当作无线恢复通过。见[本轮原始数据](evidence/wol-ram-retry-20261203/README.md)。

> 2026-12-03：已实机复现失链wlan0直连路由抢走有线回包（A/B/A，唯一MAC不变），增加仅wlan0 ignore_routes_with_linkdown=1保护，本机已生效并进入镜像overlay。这保护有线管理，不修复WCN命令缺ACK；新设置后的真实WOL尚待验收。见[原始对照](evidence/route-order-20261203/README.md)。

# WOL、蓝牙、Wi-Fi：当前修复入口

## 当前最新：CP醒后首个BT命令未回ACK，已补假成功与首错冻结

恢复至e9b62abb后取回全本机证据：仅一次mem、实际睡18.580s/PSCIret0；CP硬件wake成功/RXready，BTchannel3 fd09 write12但2秒无ACK→quarantine，旧回调仍报ret0；WiFi通道随后POWER_SAVE缺ACK。全PM和脚本返回，不能再称全局resume死锁。WOL时序积极，但端到端恢复失败未验收。

wireless0004修这个已证假成功，加默认关闭首HCI故障冻结trace；增强窄trace覆盖BT实际write/rx入口。GNU89/99 sender/实际callback矩阵、全补丁顺序和增量缓存主机检查通过；新BT模块尚未ARM构建/部署，不宣称ACK根因已修。下轮必须先具备首错冻结/队列→硬件TX→IRQ/RX→ACK匹配观察；PM返回后补即时netconsole服务/IP/RX摘要，不靠SSH猜。当前e9WiFi自动关联、BTerrors0/faultN，未新挂起。

## 最新：DT修正已部署，新轮PM完整退出但无线命令失败

f4a0c57b实际0x10000/diag30/receiver就绪；单次os.write深睡请求后20秒5包Magic，首包后2.52秒有线LinkUp并能发netconsole。WiFi POWER_SAVE缺ACK先出现，随后主动dump/DMA warning、channel8ret-1，最后全PM exit；SSH双网不通。缺早期PSCI/CPwake/完整RX匹配与网络状态，尚不能报最终WOL通过，不再将其描述为已证全局resume死锁。正在等用户现场反馈并保留本轮。[证据](evidence/wol685-state10000-20261202/README.md)。

## 当前进展：真实日志已取回，首轮未进入深睡

冷重启后已取回完整aftertrace/dmesg/returned，必须以这些证据覆盖此前推测：固件状态0x20000入口返回-22、睡0秒，脚本在Magic前16.77秒已返回；Python缓冲写close错误重试导致两次尝试，第二次CPwake-74，但Linux PM完整退出。板级源码遗漏的0x10000已修/真实DT编译读回，单次os.write工具已补；均未部署/未再挂起。netconsole已真实实收两种测试标记，后续不再遗漏。见[纠正后的完整分析](evidence/wol685-first-20261202/README.md)。

### 现场不可达时的原始判断（已被上述日志修正）

用户明确验证WOL后执行一次双无线开启mem＋45秒固件兜底＋20秒后5包Magic；超预期窗口双网不可达，用户仅反馈绿灯。未取得真实PM进入/退出日志、不能算WOL成功，已停后续测试并询问画面响应。见[首轮原始记录](evidence/wol685-first-20261202/README.md)。

### 此轮之前的普通无线基线

用户拔USB冷启动到2d70637d，实际无USB/SD、纯eMMC根盘通过；无需重启supplicant，Wi-Fi自动关联.102/网关通信通过，BT errors0/faultN。见[冷启基线](evidence/emmc-coldboot-no-usb-20261202/README.md)。当前已配置网络冷启正常；空配置首启挂扫描和PM仍分开保留。

同493cb627：scan1/2新扫描未进入内核；标准取消失败仍scanning。仅重启supplicant的scan3首次得到完整驱动→cfg80211→netlink完成链；随后不重启服务的scan4同样3.6秒完成。ConnMan29服务，supplicant44BSS/Scanning=false。配置同盒原网络（凭据只在盒子内），wlan0 .102实际关联、绑定接口ping网关3/3。蓝牙保持D-Bus会话的发现5秒true、停止false、HCI errors0/faultN，未配对。原一次性busctl发现测试无效已记录，没有据此打补丁。

[四轮原始trace、私有配置边界和最终状态](evidence/radio-scan-convergence-20261202/README.md)。未改内核/模块/BL/ENV/启动入口；恢复用户态本轮可用性不等于首启竞态永久修复。下一首启早期补扫描完成/用户态状态证据；新WOL/无线PM单轮必须等用户能断电恢复的明确回复。不要直接安排第二次服务重启或射频reset当根因修复。

## 2026-12-02最新状态（覆盖后文旧297待构建说法）

用户要求AML资料收尾后开始三项修复。AML v4导入包已整理，源码/摘要/工具/导入步骤已归档；Windows导入/实际烧录仍未验。盒子当前493cb627运行eMMC685/run46845869682，USB优先救援已恢复，不因无线调试改BL/ENV或内部安装布局。

新模块实机标记已证：sprdbt_tty含0002有界等待/故障隔离，uwe5621_bsp_sdio含0003 PM通道诊断；0058/0059在685内核。不能再要求用户为这些已构建补丁重编。当前没有执行任何新PM挂起，也没有新resume证据，旧297的失败不能替代当前版本结果。

### 当前基线

- 有线管理.11正常；Supports Wake-on ug、Wake-on g，仅证明Linux已启用，深睡Magic/恢复仍待实际验证。
- BT hci0 UP RUNNING，RX/TX errors均0、sync_fault=N，控制器powered；当前未配对遥控，也未验证新补丁的深睡恢复。
- 内部ConnMan无Wi-Fi profile，USB旧系统有1份。因此无关联既有“干净安装无配置”因素，不能直接判驱动坏。不打印/公开密码/SSID，不默认把开发机profile写进交付镜像。
- 一次connmanctl scan wifi长时间不返回。读取现场：wpa_supplicant D-Bus State=scanning/Scanning=true/BSSs=0，ConnMan无线service_count=0；内核iw cached scan dump最初30个BSS，后续基线4个（缓存动态变化，不作为同一瞬时结果）。说明射频/内核缓存有数据，但扫描完成链尚未闭环。
- 只终止本轮pending扫描客户端PID9347，没有重启ConnMan/supplicant/驱动，没有追加扫描/重置/休眠。基线无POWER_SAVE超时、WCN ASSERT或BT fault。tracer nop/PM timeout0。

[当前脱敏基线](evidence/radio-baseline-20261202/baseline.json)。脚本`e900-radio-baseline.py`有界只读，不触发扫描/配对/挂起；BSS缓存不证明扫描结束。

### 白盒拓扑及下一轮计划

固定无线源码c9621e32c743ed37bdb54a60f8aa8b329b4bb56f，内核50c8e8154c5aba3c7cd8438d04dd5fdd51733e41已取本地。确认cfg80211_scan_done实际签名是scan_info指针，与驱动编译分支一致，不把4.9/vendor ABI猜测列作根因。

Wi-Fi观测顺序：

1. `WIFI/cmdevt.c:sprdwl_event_scan_done`接收固件scan done事件及type。
2. `WIFI/cfg80211.c:sprdwl_scan_done/sprdwl_scan_timeout`确认scan_vif/request及完成/超时分支；驱动启动扫描先登记request并设置timer，完成路径清request/vif。
3. `net/wireless/scan.c:cfg80211_scan_done`入队→`__cfg80211_scan_done/___cfg80211_scan_done`工作完成。
4. `nl80211_build_scan_msg/nl80211_send_scan_result`的实际完成通知→supplicant D-Bus Scanning=false和BSS列表。
5. ConnMan展示service并在已配置的同一网络做关联/传输；恢复管理回程保持有线。

下一实验预先记录基线、启用仅上述函数/事件的窄采集，再进行一次有界扫描或受控取消/重新请求。必须取得相同轮次的请求/事件/完成/用户态状态，不能用旧缓存排除固件、只看函数入口当成功，不能修改未知寄存器或用重启服务掩盖断点。窄采集无数据时先报告缺口，不先打猜测补丁。

蓝牙白盒额外事实：旧hci.c的hci_set_*包装多为void、调用者未传播hci_cmd_send_sync结果，bt_tx_powerchange最终返回0。0002能终止无界等待但不证明ACK到达或controller恢复；该遗漏需以一次新resume的opcode/ACK/fault证明后限定修复，不能仅凭服务active宣称恢复成功。

WOL/PM顺序：先修复或明确Wi-Fi基线；新0002/0003版本上准备一次有线管理+显式timer兜底+Magic/无包对照，采集pm wake cached/actual、IRQ恢复及channel3/8返回。需要用户可物理恢复时先询问并等明确回复；当前不做无人协助挂起。完成PM退出、BT射频/配对、Wi-Fi关联/传输、Magic触发和timer清零分别验收。

## 历史补丁设计及旧版本证据（保留出处）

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
