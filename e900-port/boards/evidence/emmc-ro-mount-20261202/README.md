# 既有297内核：偏移映射与只读挂载通过

用户澄清“只做验证，不必先做正式枚举”。本轮没有使用0059、没有新编译；旧0053/raw只读入口启动到e3f7a096-4286-4736-976a-8ed172d3f209。

按已读MPT，对system(offset1463812096/1GiB)和bootfiles(offset2621440000/512MiB)各用losetup --read-only --offset --sizelimit映射。读4KiB头与既有备份完全一致。ext4以ro,noload,nodev,nosuid,noexec挂载成功，内核显示norecovery；仅统计根目录数量，不保存文件名/内容。每个挂载及loop均清理，最后只余原系统loop0。

原始盘RO=1，前后write_ios/sectors_written均0；无修复、格式化或eMMC写命令。原USB入口恢复、flash只读、Kodi/BT active；未再次重启，当前仍raw RO，下一重启才回eMMC-disabled正常DT。

结论：当前内核通过人工只读映射，已能访问/挂载既有MPT分区；读取/映射/挂载验证不需要等0059。0059只是后续正式集成方案之一，不是这项验证的前提。尚未验证新FAT/存储镜像、可写storage、内部完整启动和最终AML。
