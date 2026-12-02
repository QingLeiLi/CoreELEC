# E900V21C AML持续目标

2026-12-02用户明确建立goal。目标：可复现源码→AML生成→必要验证→明确授权后的实际内部启动/线刷验收。新用户仅取得源码＋已验AML＋简短刷机说明，开发探索另归档。

## 当前事实与进度

- 已验证：当前BL的命名读取4分区各4KiB，与备份cmp一致；候选所需29MiB长读及29MiB偏移处3.9MiB读取也实机完整cmp一致。
- 已验证：旧297/0053内核可raw只读访问MPT；用RO loop可挂载system/bootfiles，零块写。无需为这些验证重编内核。
- 当前设备：a56cdc03，USB685/MPT RO，有线 .11；原三USB入口已恢复，下次重启回297正常DT。无新eMMC系统写入。
- 正式可控枚举0059已由用户构建68570169，Actions46845869682成功；不是继续验证旧系统读取的前提。
- 已完成：固定型号契约＋685成套payload生成raw boot、干净ENV、FAT/SYSTEM、空ext4 storage和277MiB AML候选；实际容器往返与USB文件镜像RO挂载通过。普通生成无需私有备份。正式MPT只读枚举和直接分区挂载已通过，17范围/RO一致、块写0；未写eMMC。[实机证据](evidence/emmc-mpt685-ro-20261202/README.md)。[构建方法](../firmware/aml/README.md)，[实证](evidence/aml-candidate-20261202/README.md)。

## 下一批产物及边界

1. 分区镜像构造与来源manifest（包含32MiB boot上限、文件系统/标签、内核/DT配对、无私有身份）。
2. AML组件列表/再解包比对；有明确NOT_READY门槛，不冒充已验成品。
3. 匹配的新内核/系统产物、正式DT访问和启动环境；构建/实机分别记录。不得把MPT新参数交给旧kernel。
4. 写入前准备准确范围、原系统恢复包、所需原始备份及失败恢复，并取得用户明确授权。此前只授权只读/软重启/USB调试；旧WOL BL小范围授权不扩大到新系统写入。
5. 最后内部独立启动、软/冷重启、救援及实际AML线刷验收。只有这些完成才标goal完成。

当前没有触发新云构建或推送远端；如确需这些，按仓库授权规则处理，不以goal存在代替未取得的外部发布/烧写许可。最新实验顺序仍以VD1-VPP-CONVERGENCE.md开头为入口。

准确下一轮写入范围、数据丢失、独立启动门槛和回退见[分阶段方案](AML-INTERNAL-INSTALL-PLAN.md)。当前未取得该三分区写入授权，goal保持active。

2026-12-02追加：候选v3改显式FILL(0)，打包/解包往返通过；默认只读安装器在当前a56cdc03预检成功（三组件/17分区/USB系统/有线IPv4）。主机写入函数仅用临时普通文件验证；真实apply从未运行。第一阶段三分区实际覆盖仍等明确回复，未改启动入口/未新增重启。

2026-12-02用户授权第一阶段三分区覆盖。已全部写入并完整读回，BL/MPT/ENV不变；1fc63a45从eMMC内核、FAT/SYSTEM、ext4/storage首启成功，实际根盘与数据读写/服务已证。原USB入口恢复，仍未修改持久ENV，不算脱USB独立启动或AML线刷验收。下一ENV首64KiB仅改start_emmc_autoscript，保留其他值，另行授权。[实证](evidence/emmc-internal-install-20261202/README.md)。

2026-12-02第二阶段也获授权并完成。ENV首64KiB仅改start_emmc_autoscript，其他值/尾部/BL/MPT保持；39b6af0e在USB脚本缺席时持久ENV直接内部启动通过。USB最终配内部优先及加载返回时USB297桥接，493cb627软启通过、Kodi/BT/ConnMan active。当前不需拔USB也可日常软启内部系统。物理USB未拔、冷启动和完整AML线刷未验；v4候选离线重包/往返已成，仍非正式已验固件。[证据](evidence/emmc-env-phase2-20261202/README.md)。

用户随后最终指定USB优先：原USB297三入口已恢复、FAT sync/ro，ENV不改且未重启，当前仍493cb627/eMMC。后续插U盘优先外置，拔盘走eMMC。临时内部优先桥接已撤销；物理拔盘/冷启等用户回家验证。

用户要求先制作供后续晶晨工具导入的包，已整理v4 TEST.img＋配套源码81ae0f678a79/工具/摘要/说明到Downloads/E900V21C-CoreELEC-AML-v4-20261202。未动设备；下一Windows导入和实机线刷，仍未满足完整goal验收。

用户实际拔USB冷启动后已核实2d70637d无USB/SD块设备且纯eMMC内核/SYSTEM/storage；本机脱外置介质冷启动门槛通过。Wi-Fi自动关联及网关通信通过，蓝牙控制器正常。Windows完整AML烧入/公共默认ENV/第二机及画面功能仍未验，不能据此标goal完成。
