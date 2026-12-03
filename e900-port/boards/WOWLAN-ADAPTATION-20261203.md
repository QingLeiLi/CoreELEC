# P291 / E900V21C WoWLAN 适配候选

2026-12-03。此为源码与离线机器码候选，**未部署，未完成ARM构建和物理唤醒验收**。本轮不再挂起设备，不写BL/ENV/eMMC。

依据：[真实无线包未唤醒、timer reason7，但无线恢复成功](evidence/wowlan-recheck-20261203/README.md)。目标是补全无线唤醒入口，不重新修改已通过单轮的IRQ恢复路径。

## WCN输出端

`patches/wireless/0007-p291-wowlan-opt-in.patch` 已选入decoder。只读模块参数 `uwe5621_bsp_sdio.e900_wowlan_host_wake` 默认false，只在CONFIG_AML_BOARD、非PARSE_DTS模式、本机GXLX2 CPU且root compatible为skyworth,e900v21c时生效。其它板即使误传参数也不启用；模块加载后不能在线改CP策略。

显式启用后加入WL_WAKE_HOST，复用现有CP SDIO配置、物理触发极性选择和AP_SUSPEND/AP_RESUME协议，不直接写CP寄存器位、不额外重复AP通知。当前基线0x8c7931，既有高电平配置下候选为0x8ff931，低电平对照为0x8cf931；这证明位生成逻辑，不证明芯片/物理wake输出。CP config传输原返回检查保留。

Wi-Fi set_wakeup回调原本是void，iw成功不能反馈过滤命令失败。新增 `sprdwl_ng.e900_wowlan_last_result`（初始-ENODATA）和 `e900_wowlan_last_subcmd`（初始-1），记录真实sprdwl_set_wowlan传输返回值/日志，补enabled时NULL cfg拒绝。字段只代表最后命令；不是物理唤醒、过滤策略新鲜度或多命令整体成功。必须结合本次操作日志与配置读回，不能仅看旧0值。

正式控制参数须在匹配BL候选和可恢复试验准备完成后，再用临时modprobe配置显式开启：

```
options uwe5621_bsp_sdio e900_wowlan_host_wake=1
```

本轮没有添加这个运行配置，也没有卸载/加载模块。不得仅部署实验BL却忘了配对CP输出策略：当普通RX与wake复用时可能导致无关流量唤醒。

## BL30 / BL301接收端

`prepare-wol-firmware.py --wowlan-experimental` 显式生成独立候选；不带参数仍生成原有线载荷。固定基线full hash、原布局、原hook字节检查保留。不根据CPU编号套社区通用BL。

| 阶段 | 候选行为 | 编号/约束 |
| --- | --- | --- |
| source callback | 保留原GPIO记录/有线source，仅suspend非0追加Wi-Fi描述 | source bit5，第三记录GPIO86/非AO/IRQ9/high；86经真实BL30 +10映射IRQ mux96/GPIOX7 |
| arm wrapper | 先屏蔽IRQ9、清共享槽/待处理中断，安装IRQ9处理器并DSB/ISB；再调用原有线wrapper及原配置 | 向量0x10000064；必须在原配置可能unmask IRQ9之前安装；不在unmask后清新消息 |
| GPIO配置 | 执行原厂真实配置函数，不新增裸GPIO寄存器写 | 原GPIO0选择器0x6b保留；独立channel1选择0x60，high level；无需猜GPIO97属于Wi-Fi |
| IRQ9 | 原调度ABI记账→屏蔽level IRQ→原publisher写slot2=9→原调度退出 | slot2=0x1000d388；避免Linux尚未ack时电平风暴；不改wired IRQ23/slot10 |
| poll | 仅source bit5 armed且slot2=9时消费一次，经真实原厂epilogue返回 | reason5=WIFI_WAKEUP，与source bit5/IRQ9/slot2分别记录；无事件走原有线poll/原厂循环 |
| cleanup | 原厂描述清理＋有线清理均执行；恢复新增channel1的EDGE_POL/FILTER字段，清IRQ9 pending/slot、恢复精确原向量并DSB/ISB | vector原值0x100037b5；timer/IR/BT/有线唤醒胜出也清理无线现场 |

新增人可读汇编位于 `firmware/wol/*wowlan*.S`。扩展从c600..c800增至c600..ca00，BL301由0x2400增至0x2600字节；没有借用BL30尾部/END。真实receiver复制和真实九任务初始化测试覆盖整个候选，最低task栈写cd80，未覆盖代码区。不能将这项静态初始化证明扩大成运行栈高水位保证。

此候选固件在编译选择后对所有非0 suspend启用Wi-Fi描述；它还没有与iw配置动态联动。默认wired构建无此变化。对于临时试验，需要成对部署CP选项和实验固件，并保留timer/IR恢复，不能标作默认正式固件。

## 已运行验证

- `check-wowlan-host.py`：实际补丁函数GNU89/GNU99严格编译运行，开关/板型/CPU矩阵、原CP值保留、高低极性、真实set_wakeup错误保留/NULL拒绝通过；加入云端ARM构建前检查。
- `check-wowlan-firmware.py`：先完整运行有线基准，再执行新source、真实GPIO配置、向量先于unmask、IRQ先mask后publish、armed gate、错误slot、不重复消费、真实reason5 epilogue、原清理/向量恢复。
- `check-scp-receiver.py`：真实receiver完整复制0x2600候选及额外512字节边界用例，坏摘要拒绝；真实task初始化保留整段c600..ca00。
- `pack-wol-offline.py`：新BL30/BL301加解密及FIP提取回读相同，BL2/BL31/BL33与基线逐字节一致。**不代表设备认证、运行或物理IRQ已通过**。
- 全补丁顺序、installer与缓存复用检查；Linux/无线变更分别清理对应包，工具链保留。

[候选来源/输出hash](evidence/wowlan-adaptation-20261203/candidate-manifest.json)、[真实receiver结果](evidence/wowlan-adaptation-20261203/receiver.json)、[封装回读](evidence/wowlan-adaptation-20261203/pack-verification.json)。私有载荷不提交Git，已生成的研究件暂存`/tmp/e900-wowlan-local-v3`和`/tmp/e900-wowlan-local-v3-packed`，需要时从源码重现。

## 下一验收门槛

1. 配套ARM模块构建；保持开关off先验普通Wi-Fi/蓝牙及有线WOL不退化。新eMMC V3仍独立需要验收，不混淆其CRC因果。
2. 具备恢复条件后核对当前BL原始来源、已有备份、启动介质与匹配内核；准备候选部署和明确回退。无人值守不试写新的实验BL；本轮未触发任何刷写工具。
3. 实验开关on后冷加载，读回CP配置/过滤命令实际返回值与本次日志，先在awake态用已知Magic流量核对普通RX/源过滤行为。未确认CP成功时不进入深睡。
4. 一次mem，静默窗、无线MAC Magic、固定timer兜底和有线独立日志；要得到真实reason5且早于timer，并确认没有Magic时不自动醒。恢复Wi-Fi实际通信/BT错误、IR、有线WOL与存储错误数都单独记录。
5. 若仅定时器醒，先查CP pin输出/IRQ9发布与poll入口，不能直接继续换GPIO/时钟。若醒后无线失效，沿当前TX/IRQ/RX/ACK观测；若存储CRC恶化，停止PM，先恢复存储。

局限：Magic包是否被AP转发及被CP接收、CP物理输出、SoC深睡GPIO供电/路由、中断处理器SRAM现场和运行栈均待硬件验证。当前只给出可复现候选，不能承诺新构建一定完成WoWLAN。

## 本地加强测试与清理缺陷修复

用户要求“先本地测试”后，加入非零寄存器初态、同一模拟机连续3轮×3种初态、IRQ刚unmask到达事件、Wi-Fi/ETH同时pending以及无事件真实fallback对照。实测发现原厂BL30只保存/还原PIN_03_SEL，不保存EDGE_POL/FILTER；上一候选也未覆盖新增channel1，可能遗留其触发类型/滤波配置。不能把零初态第一次cleanup通过当全部现场正确。

现arm在c9f0..ca00独占数据区保存入睡前EDGE_POL/FILTER；cleanup调用c840辅助函数只RMW恢复channel1的EDGE_POL bits1/17和FILTER bits4..7，不改其它通道；原厂仍负责整个PIN_03_SEL还原。代码区域与数据区不重叠，完整扩展仍到ca00，没有增大载荷。新增同机9轮和竞态/组合矩阵通过，默认有线载荷仍逐字节保持原hash。

BL31实际sender也跑过0x2600等边界，[报告](evidence/wowlan-adaptation-20261203/loader.json)；修正后的真实receiver/task初始化与加解密/FIP回读重新通过，来源hash/报告已更新。本轮没有连接或修改盒子。

本机未安装ARM交叉工具链，也没有可用Docker命令；宿主回调C测试和固件Thumb模拟可以本地运行，ARM无线模块构建仍需现有云端流程。**本地模拟通过不等于盒子临时唤醒通过**；物理CP输出、M3路由和匹配模块仍待实机验收。
