# DI 完成位 → IRQ：单次 bit31 对照计划

## 当前事实和新资料

新构建1a68a65117，boot c7decc5a：首帧submit时DI_INTR_CTRL=012c0000，约60ms后012c0003，ready0；唯一IRQ在submit前且flags0。默认DI仍黑，当前旁路CCTV-1经用户确认正常。完整时序见[首帧原始记录](evidence/firmware-47465732933-20261206/di-first-replay/trace-window.txt)。不把这种寄存器完成标志当作有效图像证明。

- [S922X v0.2手册，DI_INTR_CTRL 0x1730，PDF页437](https://www.scs.stanford.edu/~zyedidia/docs/amlogic/s922x.pdf#page=437)：bit31切换传统pre/post汇总与未屏蔽子源汇总；bit30列保留。该资料来自同系IP，不是GXLX2直接寄存器合同。
- [S905X v0.2手册，PDF页173](https://www.scs.stanford.edu/~zyedidia/docs/amlogic/s905x.pdf#page=173)：同地址列16/17掩码、0/1完成，未列bit31；不能据此断言GXLX2该位保留。
- [A311D2手册，PDF页665/表10-617](https://dl.khadas.com/products/vim4/datasheet/a311d2-datasheet-rev-c-0.2.pdf#page=665)：也列bit31为中断来源汇总选择、bit30保留。跨代一致性仅为候选依据。
- 固定源码de_irq在flags1/2且未mask、busy1时应完成交接；当前窗口没有相应入口，故优先IRQ输出而非后续blend/HDMI。0065使intr_mode和硬件高位从G12路径转为0；这与其它DI legacy寄存器应否切换是两项独立能力，不能混为同一代际规则。

## 可证伪假设

当前bit31=0选择的传统pre/post信号没有把本机新完成源传到GIC；置bit31可能把已置位、未屏蔽的NRWR/MTNWR源送出。若单次切换立即带来对应irq-entry、ready/seq前进，支持该连接；仍非完整修复。原驱动ack使用intr_mode0，会再次清bit31，所以只前进一帧也是有效区分结果，不能要求持续视频才算阳性。

若确认写位有效且无IRQ/状态前进，则不支持该单独设置充分修复。若回读未见目标位且无IRQ、发生其它写者覆盖、未复现同一首帧停滞或频道变了，标无效，不当阴性。不得连着再改bit30、IRQ极性或写别的控制寄存器。

## 唯一变量、读取与恢复

当前基准是用户看见正常的旁路CCTV-1（id44），参数bypass1、legacyY、traceN。实验脚本先检查同boot/板号/当前频道与基准，保存结果目录（必须新建），才停止播放器。随后bypass0只是进入已知故障基线，trace1提前开启并等待5.2秒刷新各自限流桶，再打开同频道。约1秒读取DI软件状态与固定寄存器，只有init1/seq1/ready0/busy1/done0、flags3、两mask0、高两位0，才允许唯一实验写。

固定物理地址 **0xd0105cc0**（VCBUS0x1730），通过已审查的内核reg_access.c paddr接口执行readl/writel；接口读选择只写单个地址，必须核对返回地址。工具不提供任意地址参数。

**W1C语义必须保留**：完成位写1会清除。本试验对012c0003发出的写字是812c0000，低16位全部写0，保留pending状态、bit30与所有其它高位控制；不能写812c0003。清回bit31也使用当前掩码和低16位0，不回灌过期低状态。

只置位一次；采立即、200ms和1200ms状态/IRQ/decoder与限流日志。若DI未live，禁止MMIO读写。finally在DI仍live时仅清回自己拥有的bit31（若handler已清则不重复写），再Stop→bypass1→Open同CCTV-1并关闭trace。即使资格不符也恢复旁路；若RPC停止/重开失败，结果保留并报告恢复失败，不能声称已恢复。无BL/ENV/固件/引导参数修改，不改驱动intr_mode或GIC类型。

原计划需要用户确认方便后执行。**12月6日已执行一次有效写入，以下补充实测；当前设备状态不可从历史运行记录推定。**

## 工具及检查

[scripts/di-irq-onepulse.py](../scripts/di-irq-onepulse.py)默认仅打印计划；--apply才执行。脚本绑定这一次boot/run，不是发布固件功能，不要复用到其他内核/重启后的盒子。

[主机测试](../tests/check-di-irq-onepulse.py)已通过：遍历低16位状态，验证置位/恢复均不误清W1C、其它控制不变；资格/关电拒绝、固定地址读回、单次实验写及恢复流程。只是策略与模拟流程测试，不是GXLX2硬件有效性证明。

阳性后才准备最小源码修复：分离DI中断输出能力与DI数据通路legacy能力，同步初始化与所有ack/关闭写者；不得只在开播后补一笔，也不强制所有模块改成G12。阴性/无效则按原始证据重新定边界，不自动追加下一猜测。


## 12月6日实测与12月9日源码收尾

用户授权并配合观察。先因实际频道变为CCTV-2在所有操作前退出；切回CCTV-1后，首次固定1秒等待遇DI未初始化，保护阻止MMIO写入并恢复旁路。工具改为有界8秒等待软件live/首帧故障条件，主机检查覆盖未就绪不访问硬件，使用新结果目录再执行；不是放宽写入资格或重复硬件试写。

**唯一有效实验写**：uptime2291.34秒，DI首帧seq1、ready0、busy1、done0，INTR=012c0003，IRQ25。写812c0000（只置bit31、低16位全0，不误清完成位）后，2291.416976秒irq-entry读到812c0003；立即采样IRQ26、ready1、busy0，INTR=012c0000。原handler的intr_mode0随ACK再次清bit31；随后200ms/1200ms未继续前进。这符合预先规定的“单次IRQ/ready阳性”判据，不能当连续播放修复。

工具结束后读回bit31已被handler清除，故无需重复清位；Stop、bypass1、重开CCTV-1、traceN。用户回复“正常”，确认旁路恢复。原始保护退出、阳性JSON及完整dmesg均保留在[证据目录](evidence/firmware-47465732933-20261206/di-bit31/)，包含[IRQ原始时序](evidence/firmware-47465732933-20261206/di-bit31/trace-window.txt)。

### 源码修复0067（待新镜像验收）

新增 `meson_di_irq_mode(legacy_gxlx2)`，把中断输出能力与DI MIF/NR的GXL布局分开。只在GXLX2 legacy模式返回2，即bit31=1、bit30=0；其他CPU和显式 `di.e900_di_legacy=0` 均保持原raw-CPU选择。不会把DI其它寄存器转回G12。

- `di_interrupt_ctrl`：按该独立能力初始化高两位。
- `set_di_flag`：为pre/post ACK的intr_mode设置同一模式，避免首IRQ一确认就清回0。
- `de_irq`/`post_irq`：保持原W1C/mask/收尾逻辑，仅使用上述一致intr_mode，并显式转unsigned后左移，避免mode2左移到符号位的C未定义行为。
- 两个可选DET3D整寄存器ACK：只在目标模式恢复bit31，所有原低30位/W1C意图保留，其他CPU写值原样。
- 完整固定内核media目录命名/字面引用盘点见irq-reference-audit.json；运行中的旧DI路径已覆盖，di_multi/sc2是另一实现，未盲改。文本盘点不证明所有动态写者不存在。

实际patched初始化函数及pre/post IRQ函数已在GNU89/GNU99主机环境运行，W1C模型覆盖连续12次ACK、masked/无flag不完成、CPU0..255和opt-out行为，低位/数据通路策略不变；可选ACK表达式也有保护检查。全补丁应用、安装器、CPU选择审计、缓存增量检查通过。0067仅decoder选入，CI前置加入真实IRQ函数测试；核内修改使linux/media重建，工具链保留。

### 下一构建与停止条件

构建 **profile=decoder、target=image**（需要同套SYSTEM和内核，linux-only不是完整部署包）。source_trace无需启用；VDIN不是本次DI验收必要项，保持原构建选择即可。不推送或启动Actions，等待用户构建。

下一实机先核对新版本、bypass_all=0，短时打开限流trace，在用户确认方便后播放固定CCTV-1：首submit高两位应mode2，首次完成IRQ须在60ms timeout之前到达；ready/seq与解码持续增长且超时不持续增长。再做Stop→Play和两个隔行频道、逐行视频回归，用户确认画面/菜单/去隔行质量。若IRQ持续但ready停止，沿首个停止点继续，不能据本次单pulse声称完整DI已修好。若高位又被清，保存具体首次写者时序，不循环补写；失败仅按明确操作恢复临时旁路，不持久化旁路掩盖故障。
