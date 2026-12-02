# eMMC只读探测：成功读卡，内部CE尚未验证

2026-12-02。用户明确授权直接部署/一次软重启；异常等回家协助。原boot cb7f1932，新boot abc29c5f-6c1e-4217-8cac-7eca6fee4695。Image/initrd/SYSTEM保持build297，只换探测DT并加e900_emmc_probe_ro=1。

## 已验证事实

- eMMC型号字段8GTF4R、容量7818182656字节。guard日志明确跳过vendor init，用户区ro=1。
- 8位切换时CMD8/data CRC重试失败，驱动回退4位；最终普通高速/3.3V/实际49.8MHz。不是8位高速验收通过。
- 用户区前64MiB只读备份，一次O_DIRECT绕缓存复读同摘要4733e223ec6ba0c44e7eb0778d98aee56da26d8aa456ece927f2f39e21f8cce2；前4MiB与已写WOL BL读回完全相同。
- 实盘MPT在0x2400000（36MiB），17项。结构按开源emmc_partitions.h交叉核对；校验按实际vendor函数（重复首条累加）匹配，非自行把全部条目求和。边界和非重叠检查通过；这是现盘事实，不从DT尺寸累加猜offset。
- 环境分区offset658505728、大小8MiB；有效环境为起始64KiB（CRC32/4字节头匹配）。只发布引导变量白名单。
- bootcmd=run start_autoscript; run storeboot；start_autoscript按SD→USB→eMMC脚本顺序。eMMC候选入口为fatload mmc 1 1020000 emmc_autoscript；它没带明确分区号，不能据此声称能读取bootfiles。
- boot头为ANDROID!；system/bootfiles/data头含ext超级块。bootfiles目前不是FAT，不能直接复制emmc_autoscript就宣称内部启动可用。
- Linux用户盘统计write_ios=0、sectors_written=0。原三USB入口已恢复，/flash再次只读。没有第二次重启；当前继续运行只读探测DT，下次重启才回原eMMC-disabled DT。Kodi/BT服务active，用户不在屏幕旁，未验画面。

## 只读范围与证据边界

0053只对用户主盘设置ro；boot0/boot1节点ro=0，且驱动显示fake boot分区。此次没有访问这些区域，也没有RPMB/原始MMC ioctl、写入试验或清RO动作。不可把用户区只读结论扩大成所有节点硬件写保护。

原始64MiB、env.bin、完整环境/分区头及完整dmesg只保留本机emmc-verify-20261202，不进Git。保留本机USB回退文件与RECOVERY.md。该备份不是全盘备份。

## 收敛后的下一步

1. 基于4位模式形成正常eMMC配置，并厘清8位失败是引脚/配置还是时序；先保持稳定读取方案，不开启HS200/DDR。
2. 正常CE枚举须暴露目标分区并避免无关厂商key/tuning维护写；只读探测的提前返回不能当作正式可写安装实现。
3. 内部路径二选一实际验证：现有storeboot读取boot Android容器；或明确可寻址的FAT启动区/脚本配booti。先证明加载路径，不能仅凭环境字符串下结论。
4. CE init源码mount_sysroot固定读取/flash/$IMAGE_SYSTEM并loop挂载。因此最终boot/flash承载SYSTEM文件与storage路径必须成套设计，不能直接把裸SquashFS替换原ext system后沿用原参数。
5. 后续写入/格式化另行明确授权与恢复方案；内部独立启动和最终AML仍未验收。
