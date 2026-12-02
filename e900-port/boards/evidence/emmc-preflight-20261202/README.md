# eMMC实机只读预检与下一轮计划

2026-12-02，boot cb7f1932-653c-44b1-b639-8ed286449bca，USB build297。

已观测：/flash=/dev/sda1只读，/storage=/dev/sda2；/proc/partitions没有eMMC。运行DT的/emmc@d0074000为disabled。kallsyms存在e900_emmc_probe_setup/active/ro，实际Image也含只读guard日志。Kodi/BT active。本次未重启、未部署、未写eMMC。

已准备：从当前state10000 DT在盒子/tmp生成probe.dtb并取回本机emmc-verify-20261202。逐属性比较只有6处eMMC属性变化：status、max-frequency、f_max、save_para、caps、caps2。50MHz/普通高速，禁HS200/DDR和参数保存。DT本身不提供只读保护，必须和0053内核及e900_emmc_probe_ro=1配套。remote base64不存在，改用SSH二进制cat取回，未改变启动入口。

下一轮唯一变量是eMMC探测DT＋显式RO bootarg，Image/initrd/SYSTEM与显示、无线、PM策略保持不变。

1. 用户确认能提供启动异常恢复后，备份USB三入口，在USB部署探测DT/脚本；不改saveenv或eMMC。
2. 一次软件重启。先验证新boot_id、cmdline有e900_emmc_probe_ro=1、guard日志、raw eMMC容量与/sys/block/<设备>/ro=1。无guard或设备异常即停，不尝试清只读、不运行初始化/写入命令。
3. 只读取得CID/CSD/EXT_CSD可用信息、分区/MPT/env证据及私有备份。原始身份数据留本地，不进公开Git。不挂载原系统读写、不fsck、不分区、不触碰RPMB。
4. 读取后恢复USB原入口并软重启回正常DT；保留原Image/SYSTEM，不把探测DT变正式默认。

恢复边界：Linux上线则用备份脚本恢复；若未上线/卡住，需要用户冷重启或拔USB回Android恢复原USB入口。探测不承诺不会卡住，因而当前等用户物理恢复可用性回复后再部署。

判定范围：成功只证明当前4.9内核能只读访问eMMC，不证明正常写入、内部CE启动或最终AML通过。
