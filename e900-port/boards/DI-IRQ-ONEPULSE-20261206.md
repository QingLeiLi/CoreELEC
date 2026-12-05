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

需要用户观察最终旁路是否恢复；**当前尚未执行硬件写入**，播放保持旁路正常。

## 工具及检查

[scripts/di-irq-onepulse.py](../scripts/di-irq-onepulse.py)默认仅打印计划；--apply才执行。脚本绑定这一次boot/run，不是发布固件功能，不要复用到其他内核/重启后的盒子。

[主机测试](../tests/check-di-irq-onepulse.py)已通过：遍历低16位状态，验证置位/恢复均不误清W1C、其它控制不变；资格/关电拒绝、固定地址读回、单次实验写及恢复流程。只是策略与模拟流程测试，不是GXLX2硬件有效性证明。

阳性后才准备最小源码修复：分离DI中断输出能力与DI数据通路legacy能力，同步初始化与所有ack/关闭写者；不得只在开播后补一笔，也不强制所有模块改成G12。阴性/无效则按原始证据重新定边界，不自动追加下一猜测。
