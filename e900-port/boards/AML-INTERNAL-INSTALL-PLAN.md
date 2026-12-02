# 当前候选的内部安装验证方案（第一阶段已授权）

候选来源：68570169 / run46845869682。完整AML由离线打包代码0aaa01aa77起生成，当前候选v3显式FILL零块；0059/MPT RO实机见[已验记录](evidence/emmc-mpt685-ro-20261202/README.md)。不需要新内核构建。

2026-12-02用户明确回复“授权”：仅第一阶段boot/bootfiles/data覆盖及其内部启动验证。第二阶段ENV仍须另行授权。

## 第一阶段：保留现有BL和持久ENV

仅在用户明确允许覆盖以下三分区后，使用已构建685内核显式MPT RW模式执行。下面均为eMMC用户区绝对字节；不写boot0/boot1，不改MPT/BL/system/recovery/env。

| 分区 | 设备 | 起点 | 长度 | 内容 |
|---|---|---:|---:|---|
| boot | /dev/boot | 1421869056 | 33554432 | raw内核＋uInitrd＋内部DT |
| bootfiles | /dev/bootfiles | 2621440000 | 536870912 | FAT及SYSTEM/副本/禁用错误OTA钩子 |
| data | /dev/data | 3191865344 | 4626317312 | 新ext4内部/storage |

bootfiles/data将被替换，安卓应用、用户设置和数据会丢失；不触碰USB的/storage和整套297回退。元数据/组件来源、实际hash和预期展开长度见AML manifest及本机proposed-install-plan.json。当前候选v3不含DONT_CARE，使用FILL(0)定义零块；逻辑清零不等于对eMMC物理残留的安全擦除承诺。

写入前固定核对当前model、用户容量、17项MPT、USB根盘、目标设备major/minor和无挂载；保存现有boot和必要元数据，准备现有已验Android线刷包。实际写入后每个有效写范围读回比对；任何范围/来源/读回不匹配停止，不写ENV。USB三入口和可用297回退保留。

持久ENV暂不改。由临时USB入口执行U-Boot named raw read→booti，但boot/disk标签改为CE_E900BOOT/CE_E900DATA，验证内核、SYSTEM和/storage均来自eMMC，确认读写与服务；这才是内部系统运行证明，不能用当前USB685代替。新data不克隆Wi-Fi/登录凭据，首次内部启动需有线DHCP可达；无法证明管理回程可用时不启动无人值守内部写入轮。

第一阶段执行结果：三分区全写/读回＋真实内部根系统首启已通过，[1fc63a45证据](evidence/emmc-internal-install-20261202/README.md)。当前eMMC运行；USB入口已恢复297，持久ENV未写。

## 第二阶段：持久引导（已授权并完成软件验证）

第一阶段内部启动通过后，单独核对原ENV备份/CRC，写入当前ENV仅改start_emmc_autoscript后的首65536字节（其余每个变量值保持原样，私有记录不分发）（绝对658505728起），保留其余尾部和BL。必须明确授权范围，再验不依赖USB的内部引导；SD/USB仍优先救援。后续冷启动/画面观察需要用户方便时协作。

## 回退及最终线刷

当前完整工作USB297仍保留，失败先恢复原入口；若内部Android区域已被覆盖，不能宣称恢复入口就恢复安卓，需要原已验证Android线刷固件，Windows晶晨工具＋HDMI短接头可用。已有原BL/ENV/首64MiB备份；这不是Android data完整备份，也不保证恢复用户数据。用户离场时出问题停止，等回家恢复，不反复写BL/休眠。

最终AML还须Windows无key导入、真实sparse烧入、烧后MPT范围、独立开机及功能/救援验收。软件三分区安装只验证内部系统方案，不能替代完整AML线刷验收；没有通过前候选不得给新用户直接刷。

可执行入口`e900-port/scripts/install-internal-emmc.py`已实现，默认只读预检。写入模式需已有授权＋显式MPT RW＋apply/ack＋USB持久报告；精确实现和只读命令见[构建说明](../firmware/aml/README.md)。脚本实现完成不代表获得写入许可。

实际第二阶段结果：仅一个函数的64KiB记录已写/读回，39b6af0e无USB脚本软启通过；用户不能拔U，故当前U盘配置内部优先/加载返回时USB297桥接，493cb627再启通过。原USB脚本*.e900-env-test完整保留。物理无USB断电启动仍未验，详见[完整状态](evidence/emmc-env-phase2-20261202/README.md)。
