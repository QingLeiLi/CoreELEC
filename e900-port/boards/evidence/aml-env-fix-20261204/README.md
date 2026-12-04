# 首次完整线刷 env 初始化失败及修正版

## 最新：保留LZ4C格式的234935候选（覆盖下文233610交付状态）

用户反馈233610在DDR运行后状态切换失败0x10303004，彻底断电仍同样，已停用。片段没有显示UBOOT下载，不能据此证明新的BL33已经执行或认定确切根因。两包DDR.USB/platform.conf逐字节相同。

回查发现原gxlimg源中已有LZ4C格式定义；上一版改raw不必要，现撤销。使用HC12重压缩，仅保留11字节完成ENV修补，沿用原128字节头的格式/时间戳/nonce，更新compressed_size及header SHA256（前0x60字节），按原非16对齐规则保留文件hash为空。原头hash先验证；新载荷加密/解密、头hash及解压代码全部验证。BL33加密stage恢复原503808字节，整个UBOOT.USB长度不变，0x2c000之前及stage之后所有字节保持原始值。软件验证不等于ROM认证/握手成功。

最新交付：`/Users/lql/Downloads/E900V21C-CoreELEC-AML-47279070941-20261204-234935/CoreELEC-E900V21C-6d778b77-POWEROFF-WOL-ENVFIX-LZ4-TEST.img`。打包器521d8e66fd，完整AML往返通过，尚待实机；不再推荐233610。新清单以本目录lz4-*及LZ4-SHA256SUMS为准，下面的raw修补说明保留作历史，不再代表最新载荷格式。

2026-12-04，用户实机日志：boot、bootfiles、data 的传输和校验均通过；23:19:08 `download store env normal 8388608` 返回失败，未开始 env 数据传输，报0x30402004。不能把先前离线往返当完整烧录通过；也不能用此日志断言 eMMC 损坏。

原交付 `...-230237` 已加停用说明。修正版输出：

```
/Users/lql/Downloads/E900V21C-CoreELEC-AML-47279070941-20261204-233610/
CoreELEC-E900V21C-6d778b77-POWEROFF-WOL-TEST.img
```

打包器6435e1ba73；系统仍同次47279070941/6d778，不重编内核。**新USB加载器/单DTB及完整烧录尚待用户现场验证**。

## 两个独立问题

1. 原Android烧录DT有14个逻辑分区，不含env；env为eMMC固有分区。厂商下载初始化还会调用 `_assert_logic_partition_cap()` 检查逻辑表，找不到就返回失败。新DT只为本机gxlx2_p291_1g增加env/8MiB/mask0声明，放在data之前；实际vendor `compose_ept` 遇到固有同名env覆盖原条目，不能另加物理分区。提取真实函数编译对照，旧逻辑表拒绝env，新表允许，合成17项的顺序/大小/flags完全相同，故其后同一offset计算输入不变。真实新MPT仍须烧后读回，不能提前标验。
2. 原烧录完成函数 `optimus_set_burn_complete_flag()` 在TPL来自烧录包时 `set_default_env()`，然后设置firstboot/upgrade_step并saveenv，会覆盖预写的CE环境。真实USB最后BL33解密/解压与固定BL33摘要705998…一致。按其实际指令：0x4e340将w19固定1，0x4e344将条件跳转改NOP，0x4e350将set_default_env调用替换为env_relocate_spec。完成时读取已烧入且校验过的环境、保存upgrade_step2；共11个字节发生变化。

不调用普通env_relocate：其先检查旧gd->env_valid，旧flash曾空/坏时可能直接走默认环境而不重新读取。直接调用已存在的env_relocate_spec，仍走存储后端和env_import CRC检查。

## 派生与验证边界

`prepare-aml-burner.py` 由原builder自动调用，无新选项。输入Android基底仍按旧固定摘要先验证，随后派生单板烧录DT和临时UBOOT.USB；报告记录派生前后摘要。持久bootloader的BL33未修改；此前关机WOL BL30/BL301策略不变。

临时USB BL33使用GXL公开流程支持的raw形式，不臆造原LZ4C的不明metadata/checksum。已加密/解密回读，USB传输文件总大小不变，0x2c000之前原阶段及新stage结束之后尾段保持原字节。**这仍是新的USB运行载荷，软件解密通过不能证明ROM认证/实际握手通过**；若新包在DDR/UBOOT切换前期失败，停止保留日志，不改强制擦除。原恢复安卓包保持不变。

真实AArch64完成函数模拟覆盖旧/新×TPL0/1×saveenv成功/失败：旧行为丢CE，修补后导入一次、保留CE并保存upgrade2，原saveenv错误返回保持。存储读取和环境hash导入是mock，非实机IO证据。[结果](finish-emulation.json)。两份local检查脚本保留实际输入路径和源函数提取，依赖项目旁已下载的公开参考源，不作为CI硬件证明。

修正版完成AML pack/check/unpack及所有组件比对、FAT/原始boot槽/sparse回读。源码快照和manifest在交付目录。尚未实际烧录，没有关机WOL验收结果。

参考源：[下载分区校验与完成保存](https://raw.githubusercontent.com/khadas/u-boot/khadas-vims-v2015.01/drivers/usb/gadget/v2_burning/v2_common/optimus_download.c)、[固有分区合成](https://raw.githubusercontent.com/khadas/u-boot/khadas-vims-v2015.01/drivers/mmc/aml_emmc_partition.c)、[env_relocate入口](https://raw.githubusercontent.com/khadas/u-boot/khadas-vims-v2015.01/common/env_common.c)。本机实际二进制对照与数据分开记录，不把其他板源码直接当作本机运行轨迹。
