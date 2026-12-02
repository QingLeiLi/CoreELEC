# 第一阶段内部eMMC安装及启动通过

2026-12-02用户在准确范围和数据丢失说明后回复“授权”，仅boot/bootfiles/data；BL/MPT/ENV及boot0/1不在写入范围，第二阶段ENV仍需明确授权。

## 实际执行和范围

USB685/MPT RW新3a2d7060，4位49.8MHz。开始前恢复原USB297三入口、flash ro，用户区块写0。BL前4MiB/MPT704字节/完整8MiB ENV摘要留存。

首轮BLKGETSIZE64因32位用户态请求编号不同在零写处失败；实际块写0、报告emmc_written=false。修为按sizeof(size_t)选择请求，返回u64；32/64位检查和盒子只读33554432容量查询通过。

v2唯一服务e900-emmc-phase1-v2-20261202终态inactive/dead、Result=success。boot33554432、bootfiles536870912、data4626317312共5196742656字节完整写入并读回相同（FILL零块也比较），见apply-v2-20261202.json。不是从缓存单独取值：各分区fsync后BLKFLSBUF，再完整读回。第一次错误报告另存，不重复写已完成分区。

写后BL/MPT/ENV摘要与写前相同。内部FAT挂载与四文件大小/禁用错误OTA钩子通过；fresh标签可解析到/dev/bootfiles和/dev/data；内部ext4的4096字节写/读/删及root:root通过、卸载后再启动。

## 首次内部启动（真实根盘，不只是USB685）

临时USB脚本执行三次store read boot→booti。新boot **1fc63a45-97be-4b53-b51a-d9322d23fddb**：

- cmdline有e900_internal=1及本轮trial；内核/initrd/DT由已写eMMC raw boot槽读取。
- /flash为/dev/bootfiles FAT ro；/storage为/dev/data ext4 rw。
- /根为loop0 SquashFS，backing_file=/flash/SYSTEM；没有从USB SYSTEM挂根。
- 实际/storage读写/删除成功，/dev/.update_disabled存在；上游不匹配raw槽OTA已禁用。
- Kodi、Bluetooth、ConnMan均active，有线SSH192.168.31.11；未验收屏幕/播放或配对功能。
- 再次读BL/MPT/ENV摘要全相同，安装器没有改这些区域。

原USB两分区自动挂在/var/media/COREELEC、/var/media/STORAGE。随后已将三入口恢复sha18a1bf…并把USB FAT设ro，无第三次重启。**当前运行eMMC；USB仍是本次引导脚本来源。下次插USB重启回297；不拔USB宣称无外置介质独立引导通过。** 原安卓boot/data/bootfiles已覆盖，不能再宣称安卓原系统可正常启动。

## 独立启动剩余项

持久ENV未修改，实际线刷未做；不能标FINAL_AML_VERIFIED。下一仅提议ENV首65536字节绝对658505728：只改变start_emmc_autoscript，保留当前其他每个环境值、MAC/序列等身份及板级显示/电源配置；私有记录不随公共AML分发。精确摘要见proposed-env-phase2.json，尚未上传或写入。

首启观察到借用BL33将systemd.show_status直接拼在末尾loglevel=7后。通用构建器已补尾空格（与原USB脚本相同），无需新内核；未来ENV及完整AML需采用此修正。v3首次内部启动/服务结果仍成立，不能把源码修正当已部署。修正后的独立引导、无USB验证、冷启动/画面、Windows完整AML实际烧录及恢复仍待验。
