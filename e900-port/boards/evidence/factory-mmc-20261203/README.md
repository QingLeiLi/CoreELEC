# 原机“旧”备份MMC参数、原厂内核反汇编及寿命复核

2026-12-03，用户明确要求核对原机备份DTS及寿命。此前主要对照Android过渡底包，不足以代表原机；本轮直接读取指定旧整盘备份，未刷回安卓、未改控制器/时钟/引脚、未压力读写eMMC。

## 来源

`IPTV/backup/1055E4A92BD1（旧）/emmc_image/emmc_full_backup.img.gz`。流式解压到用户区0x02800000取得gzip DT容器；解压后483328字节，与原历史original-dtb-container-02800000.bin完全一致。AML容器含12板，选amlogic-dt-id=gxlx2_p291_1g的0x4e000条目、40010字节，与历史副本一致。设备1GB/备份日志型号相符；容器本身不能单独证明启动选择，需同备份日志结合。

真正用dtc -I dtb -O dts反编译。完整DTS/原kernel/Image/恢复ELF只存仓库外`original-emmc-analysis-20261203`，Git保存eMMC相关节点、原始来源摘要、反汇编与无密钥观测，未公开用户整盘/ENV/应用数据。

从同备份dmesg读得boot分区0x43000000（**不是现过渡包MPT的boot偏移**），Android header page2048，kernel7239094字节、gzip解压16987400字节；ARM64 Image魔数，版本3.14.29/2022-06-09与备份日志一致。原uname报ARMv7不能据此用ARM32反汇编，实际按AArch64恢复68529个kallsyms后用llvm-objdump反汇编。元数据见provenance.json，ELF基址恢复为ffffffc001080000。

## 参数差异

| 项目 | 原机旧备份 | 当前实机CE/f718 |
| --- | --- | --- |
| DT兼容 | amlogic, aml_sd_emmc（原厂泛型入口） | amlogic, meson-mmc-gxl，匹配mmc_data_gxl |
| eMMC模式 | 日志实证8-bit DDR、50MHz | 4-bit SDR；存储DTB cap50MHz，目前仅运行临时25MHz |
| f_min | 300kHz | 400kHz |
| f_max | 50MHz | 50MHz（未应用候选25MHz DTB） |
| tx_phase | DTS显式0 | 原GXL初始化0 |
| 数据引脚 | BOOT0..7、CLK8、CMD10、DS15，数据/CLK/CMD pull-up、DS pull-down | 当前归属/pull核对一致，未观察到争用 |
| reset | BOOT9/GPIO索引35 | BOOT9/GPIO索引35；phandle编号差异不是GPIO差异 |
| 控制器实现 | probe显式CPU0x26/0x2a设ctrl_ver=3，原厂日志已运行v3 init | GXL match data走旧控制器，不因CPU为GXLX2自动改v3 |

子节点status=disabled是原厂DT原文，但日志证明旧驱动仍实际枚举并运行DDR；不能据它推断原机没用eMMC或照抄status到新驱动。cap能力字符串也不等于实际运行方式，DDR8bit必须以备份日志作证。

## 关键新证据：真正的V3寄存器布局，不是只凭函数名

1. 原厂probe反汇编ffffffc00166e3bc/e3cc调用get_meson_cpu_version，显式比较38(0x26)、42(0x2a)，命中后在e734/e738写ctrl_ver=3。随后比较该字段>2，进入e740分支，调用init_host_v3和reg_init_v3。备份dmesg已有执行日志，不只是二进制含未用函数。
2. 原厂reg_init_v3（ffffffc0016759a4）分别str零到base+4、+8、+12，并构造CLOCK=0x1000033c：div60、core phase3、TX/RX phase0、bit28=1。关键指令OR byte41 #3、byte43 #0x10，以及store(base+0)。固定4.9源码的V3布局同样always_on位28、DELAY1/2/ADJUST在4/8/c；旧V2 always_on在24、DELAY/ADJUST在4/8。
3. 当前实际CLOCK=0x01003268，按旧V2解释always_on1/rx_delay0；按原厂V3解释则always_on0/rx_delay4。当前core_phase2，而原厂初始3。读取base+c当前0（不是遗漏的非零遗留值），因此不能把未清c单独称为已证CRC成因。
4. 4.9的sd.h已含MMC_CHIP_GXLX2=0x2a，但aml_sd_emmc.c没有本板的专用match data；GXLX数据表已有旧地址区域的V3样式，而当前DTS继承P212/GXL绑定。这是**明确的软件/原厂硬件初始化契约不一致，应优先对齐的适配问题**；是否就是DAT2 CRC的充分根因，尚待新驱动实测。

先前“没有G12误选，所以当前MMC旧布局已正确”的排除不充分，现撤销。VPU使用legacy不能推出MMC也用旧布局；各IP块需按本机实际版本选择。下一优先核对/修正eMMC专用V3描述及调度，先保留其它SDIO/SD不变，以50MHz/4-bit SDR同源对照CRC，再单独恢复原机8-bit DDR评估。不能一次同时改三路控制器、总线宽度/DDR/相位，否则失去因果对照。

## 磨损寿命

当前直接sysfs：Samsung manfid0x15、name8GTF4R，DEVICE_LIFE_TIME_EST_TYP_A/B均0x01，PRE_EOL_INFO=0x01，boot仍84d46e6f。mmc-utils原始代码把0x01寿命解释为累计消耗0%–10%档，把预警1解释为Normal：[上游实现](https://kernel.googlesource.com/pub/scm/utils/mmc/mmc-utils.git/+/refs/heads/master/mmc_cmds.c)。这不是“精确健康度99%”，也不能直接把A/B等同指定SLC/MLC区域（缺本三星型号映射说明）。

没有写寿命耗尽/备用块预警证据，不支持现在就以闪存磨损为根因或要求换芯片。寿命字段不能检查BGA/焊点、供电、IO焊盘/信号或器件日历老化；不能用01彻底排除硬件故障。此次不做全盘压力、修复/擦写或厂商私有健康命令。

## 当前停止边界

保持当前临时25MHz，未修改存储DTB/BL/ENV、未切控制器、未重启或翻回安卓。上一限速候选f9c不作为根修收尾构建，新的优先项是原厂证实的V3布局契约；仍需源码实现/编译及可恢复环境下的50MHz实测。现有候选无需先让用户重编一轮再发现布局差异。
