# 云构建47076789435：已准备、待外置介质启动验证

用户要求验证云端已成功的一版。公开Actions最新成功run47076789435，artifact15714907412，commit61df00bf99f3488002c5b55c23ebbb82a3c2aa74；**含eMMC V3/50MHz/8-bit DDR，不含后续wireless0007 WoWLAN适配**。不能用本版宣称新WoWLAN通过。

## 已完成

GitHub插件查询artifact并下载，ZIP SHA256 c4571393a000e7ee8e466dcfb141c193f8aa4f67fc5c4392c137a76e7cd53cf4；提取原FAT配套Image/uInitrd/DTB/SYSTEM，和云端fat_readback对应。实际Image包含专用meson-mmc-gxlx2与controller=3初始化代码，实际构建DTB的板级检查通过（非仅源码DTB）。

本机`cloud-artifacts/47076789435`、`aml-burn-work/inputs-47076789435`保留下载/配套文件。完整配套约198MiB已暂存盒子`/storage/e900-validation-47076789435/new`，上传结束大小核对一致，余3.49GiB。[来源](provenance.json)、[暂存状态](staging.json)。

准备独立emmc-raw-ro.dtb：继承新板V3/8-bit DDR/50MHz，禁vendor维护/写；临时外置脚本只将dtb加载目标切为该文件并增加`e900_emmc_probe_ro=1`，其余boot参数沿用同产物脚本。[DT派生](probe-dtb.json)、[脚本文本](probe-autoscript.src)。原Image自带0053只读门禁。**尚未把此脚本写入任何引导介质。**

## 当前停止边界

实机仍84d46e6f/旧f718内核、内部eMMC根盘、临时25MHz、BTfaultN；没有USB/SD设备。暂存后无新增CRC观测，旧PM两次CRC仍在日志中。/flash、BL、ENV均未修改，没有新内核启动、没有重启、没有新PM或硬件测试通过结论。

已通过异步问题请用户插回救援U盘，尚无回复。依已记录eMMC控制器验收方案，先外置启动再只读探测内部盘，不能在正在使用的eMMC上热切V3或无恢复入口试换根盘布局。

## 收到U盘后的下一步

核对实际分区/COREELEC和STORAGE，保留现有启动组；从暂存配套更新外置盘，使用只读probe DTB/脚本，保留可回退入口。用户允许当前验证，但需要其插盘的步骤先等待回复。引导新内核后确认V3、实际协商50MHz/8-bit DDR，再固定区域只读CRC/摘要；新增错误立即保存首错停压测。稳定后另验文件写回、内部启动与PM，不拿主机检查或一次启动代替验收。
