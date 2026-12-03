# E900V21C eMMC 原厂合同对齐

2026-12-03。用户决定直接验证原厂组合，不再先做4-bit SDR中间档。
原始依据：[旧备份DTB、启动日志、原kernel反汇编和寿命](evidence/factory-mmc-20261203/README.md)。

## 本次源码变化

- 板级DTS是参数唯一出处：eMMC C专用`amlogic, meson-mmc-gxlx2`、50MHz、8-bit、DDR，f_min300kHz、tx_phase0、128KiB最大请求。保留原厂8项caps，取消HS200/HS400 caps2；原厂没启用的高速模式不额外启用。
- Linux0063增加独立GXLX2 match data，chip_type0x2a，经现有probe选择ctrl_ver3、V3 IRQ线程/初始化/set_ios。复用GXLX旧物理地址及V3相位表，不改全局CPU身份，不选G12地址，不把VPU legacy政策套到MMC。SD/SDIO绑定不动。
- V3初始化实际CLOCK0x1000033c（always_on bit28/core3/div60），DELAY1/+4、DELAY2/+8、ADJUST/+c清零，与原厂初始化反汇编吻合。DDR采用上游GXLX V3表core2/tx0；**这项不是原厂DDR最终全部寄存器逐位等价证明**，最终时序仍需实机验证。
- `make-emmc-probe-dtb.py`直接继承新板caps/宽度/频率，raw-ro、mpt-ro、mpt-rw三个派生都为8-bit DDR。拒绝新合同下的4-bit覆盖；历史旧镜像转换仍明确记录旧SDR政策，不能冒称新配置。
- 默认USB板仍禁用eMMC；内部/AML转换才启用。0053/0059只读/可写引导门禁、save_para0和分区维护隔离不变，未写设备BL、ENV、DTB或控制器。
- 初始化记录`e900-emmc: controller=3 chip=2a init_clock=1000033c`用于确认实际执行分支；恢复快照按V2/V3实际布局分别读取。V3首错在命令retune和重试改变延迟之前记录cmd/arg/status/ios/actual/width/timing/CLOCK/DELAY1/2/ADJUST/CFG，成功I/O不增加日志。

## 已验证与边界

- 全部补丁对固定源顺序应用、生成板DTS与维护源一致。
- 主机编译并执行真实V3 init/timing函数：初始化CLOCK与原厂值一致，DDR/HS/legacy路径、初始化错误返回通过。恢复函数GNU89/99测试覆盖V2/V3、失败不读复位后MMIO及错误状态保留。
- 用本机CPP及盒子现有dtc编译候选DTB，核对全部板参数和三个内部派生；父子频率漏同步、错误PSCI及意外4bit覆盖在ARM构建前被拒绝。仅通过SSH stdin/stdout调用dtc，未部署、未重启。
- 主机模型不证明ARM二进制/实际采样/DDR电压正确。**完整ARM构建、真实启动、50MHz CRC、写回和休眠恢复尚待验证。**

## 优先临时验证（免完整构建）

本轮实机SSH只读确认4.9.269含V3 init/set_ios/IRQ线程和`mmc_data_gxlx`。可尝试临时DTB绑定已有`amlogic, meson-mmc-gxlx`、50MHz/8-bit DDR，使用现成V3驱动；先核对chip_type0x26与新专用0x2a在可达分支上的差异，不能仅按表字段相似就宣布等价。

当前只有eMMC，无USB/SD，根/flash/storage均来自内部盘；**等待插回救援U盘**。其后准备独立临时DTB、保留原入口，从外置系统启动，仅只读探测eMMC，核对实际模式后做固定区域读取/CRC对照。临时DTB尚未制作/部署，未改根盘控制器、未重启。旧内核无0063新增快照，临时试验须明确日志能力边界；结果不能代替新专用绑定和完整镜像的正式验收。

## 下一步与停止条件

1. 构建decoder + image，使用同版本内核、模块和DTB。只换DTB不足以得到新match data。兼容工具链继续复用；Linux包因源变更需要重建。无需因此改变VDIN/source_trace选项。
2. 先用可回退USB/SD启动新内核，受控只读启用eMMC，确认专用compatible、ctrl_ver3、ios宽度枚举3（8bits）、DDR52 timing8、目标50MHz及实际频率；DT能力声明不代替实际协商结果。
3. 保存该boot起始日志及错误计数；对固定已知区域做同方法32MiB直接读取/摘要对照，CRC、timeout、IO错误一旦新增即停止压力测试，保存V3首错快照。不要先调相位或在错误现场叠加PM。
4. 只读稳定后再验证受控1MiB文件fsync/直接回读及内部冷启动；存储稳定且用户可恢复时，最后做一次受控休眠/恢复。各轮保留旧可启动介质，不能在当前运行根盘上热换控制器布局。
5. 全部通过即保留原厂组合，停止eMMC参数探索。若仍失败，只说明组合未解决，不足以排除V3或DDR中的任一项；对照首错stage/原始DAT错误/延迟及正常初始化，按证据分离驱动、板级时序和硬件因素。寿命01/01且pre_eol01未预警，不证明接口或焊接完好，也不支持直接判老化。

当前实机仍旧f718内核/旧GXL控制器，运行时临时25MHz；本次没有改变该状态。以前25MHz缓解属于错误布局下的现象，不是新合同验收结果。

## 首轮实机结果（覆盖上文尚未部署状态）

47076789435/61df在用户明确授权后内部配套升级、软启动至ab350b4b：真实V3、8bit DDR52/1.8V/49.8MHz，两次32MiB O_DIRECT约66MiB/s及1MiB文件fsync/direct回读通过，CRC/IO全0；回退备份及USB优先保留，BL/ENV未写。当前保留这组配置，不继续调相位；冷启动/长稳/PM仍待。[原始结果](evidence/firmware-47076789435-20261203/README.md#已实际部署软重启并验证)。

## 实际休眠恢复已通过一轮

同ab350b4b，实际睡18.965秒、原因10有线唤醒；reset ret0，恢复8bit DDR52/1.8V/49.8MHz与相同配置，CRC/IO均0。恢复后2×32MiB约64MiB/s摘要一致及1MiB文件fsync/direct回读通过；双网/蓝牙服务正常。停止调参，剩余断电冷启动/长期观察。[证据](evidence/emmc-v3-resume-20261203/README.md)。
