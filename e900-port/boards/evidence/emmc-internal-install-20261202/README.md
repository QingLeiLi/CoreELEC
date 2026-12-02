# 三分区内部安装：已授权执行中

2026-12-02用户在准确boot/bootfiles/data范围和清空Android数据说明之后回复“授权”。不包含BL/MPT/ENV或boot0/1写入，ENV第二阶段仍另行批准。

USB685以显式MPT RW启动到3a2d7060，日志确认existing MPT partitions=17 mode=rw; vendor maintenance skipped；父盘/分区RW，原三USB入口已还原297、flash ro。写前用户区块write_ios/write_sectors均0。BL前4MiB、704字节MPT及完整8MiB ENV摘要已留，用于写后对照。

首轮服务在第一次写入前因BLKGETSIZE64的32位用户态ioctl编号不同返回EINVAL；日志emmc_written=false，实际块写0。已将请求编号按sizeof(size_t)生成，返回数据仍u64；32/64位主机检查和盒子只读容量查询33554432通过。无需重编内核，也未更换候选OS。

后续服务e900-emmc-phase1-v2-20261202由systemd承载，唯一实例、45min有界超时，报告在USB /storage/e900-aml-candidate-v3/apply-v2-20261202.json。执行全三分区写入及完整读回（含FILL零块）。当前结果必须以报告/后续实机证据为准，不把服务启动算成功。

后续判据：三分区完整读回一致，受保护BL/MPT/ENV摘要不变；才用临时USB脚本named read→booti尝试eMMC根系统，确认/flash及/storage真实在内部盘并读写/服务正常。脚本有USB297的booti失败返回回退，不保证内核挂住时可自动恢复；不写持久ENV。
