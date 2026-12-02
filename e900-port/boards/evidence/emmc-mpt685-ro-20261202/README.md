# 685/0059真实MPT只读验收

2026-12-02，用户明确允许只读/USB部署/软件重启及离场失败等待。问题：685的新0059能否实际读取已有MPT、暴露精确分区且阻止用户区写？变量仅USB成套685 payload＋派生4位50MHz MPT DT＋e900_emmc_mpt=ro；保留297完整回退。未触发休眠、修改持久ENV或写eMMC。

## 结果

- 新boot8dc2390a，USB685内核/uInitrd/SYSTEM同run46845869682。SSH在Wi-Fi192.168.31.102上线，Kodi/BT active，未目视验屏幕。
- eMMC4位49.8MHz直接识别；日志明确existing MPT partitions=17 mode=ro; vendor maintenance skipped。
- 17分区的offset/size全部吻合固化型号契约，父盘及所有用户区分区ro=1。system/bootfiles用实际分区节点ext4 ro,noload挂载成功，随后卸载；无RO loop代替枚举。
- 用户区块write_ios/write_sectors前后均0；不等于boot0/boot1的全局硬件只读，后两者未读写。
- 厂商sysfs/DEVNAME使用boot/system/bootfiles，/proc/partitions仍显示mmcblk0p12等；采集最初使用标准sysfs名称失败，修正为实际PARTN/DEVNAME后完整验证通过。没有因此修改内核。
- 原三入口sha18a1bf…已恢复，/flash只读；当前仍运行685 MPT RO，下次重启回原297普通DT。没有第二次重启。
- 为FAT腾出空间，296旧payload先复制到同USB /storage/e900-mpt685-ro-20261202/archived296并逐文件核对，再删除FAT副本。297完整保留，685仍在FAT。

## 结论和下一步

0059的真实只读枚举/分区挂载已通过，不再列为待构建。RW/内部root/持久引导和Windows实际烧录仍未验证。下一步应是准备准确三分区写入和回退，明确授权后分阶段验内部启动；不再重复MPT读取或为离线打包要求新内核构建。

## 后续仅U-Boot长读验证

第二次已授权软重启后新boot a56cdc03，cmdline中e900_named_bulk=pass及e900_named_offset=pass：

- 现有Android boot内容按offset0/29073920字节读出；
- 同一分区offset29077504/3897856字节读出；
- Linux事先RO取上述范围参考，USB fatload至0x22000000，U-Boot store read至0x20000000后cmp.b完整比较。使用的长度/偏移与候选三个slot中Image/uInitrd完全相同；内核和ramdisk仍从USB685启动，不执行Android参考内容。

两项都通过，证明真实当前BL支持所需长读/非零偏移，不能代替内部root启动。eMMC用户区块写仍0，Kodi/BT active，有线.11上线。三USB入口再次恢复sha18a1…、flash ro，FAT参考文件已清理（/storage保留），未第三次重启。目前仍运行USB685/MPT RO；下次为原297正常DT。当前下一步为[分阶段内部安装方案](../../AML-INTERNAL-INSTALL-PLAN.md)，需明确授权三分区覆盖。
