# 云构建47076789435：内部升级、软启动与V3短读写通过

用户要求验证云端已成功的一版。公开Actions最新成功run47076789435，artifact15714907412，commit61df00bf99f3488002c5b55c23ebbb82a3c2aa74；**含eMMC V3/50MHz/8-bit DDR，不含后续wireless0007 WoWLAN适配**。不能用本版宣称新WoWLAN通过。

## 已完成

GitHub插件查询artifact并下载，ZIP SHA256 c4571393a000e7ee8e466dcfb141c193f8aa4f67fc5c4392c137a76e7cd53cf4；提取原FAT配套Image/uInitrd/DTB/SYSTEM，和云端fat_readback对应。实际Image包含专用meson-mmc-gxlx2与controller=3初始化代码，实际构建DTB的板级检查通过（非仅源码DTB）。

本机`cloud-artifacts/47076789435`、`aml-burn-work/inputs-47076789435`保留下载/配套文件。完整配套约198MiB已暂存盒子`/storage/e900-validation-47076789435/new`，上传结束大小核对一致，余3.49GiB。[来源](provenance.json)、[暂存状态](staging.json)。

准备独立emmc-raw-ro.dtb：继承新板V3/8-bit DDR/50MHz，禁vendor维护/写；临时外置脚本只将dtb加载目标切为该文件并增加`e900_emmc_probe_ro=1`，其余boot参数沿用同产物脚本。[DT派生](probe-dtb.json)、[脚本文本](probe-autoscript.src)。原Image自带0053只读门禁。**尚未把此脚本写入任何引导介质。**

## 早期准备状态（已被下述明确授权和新启动覆盖）

实机仍84d46e6f/旧f718内核、内部eMMC根盘、临时25MHz、BTfaultN；没有USB/SD设备。暂存后无新增CRC观测，旧PM两次CRC仍在日志中。/flash、BL、ENV均未修改，没有新内核启动、没有重启、没有新PM或硬件测试通过结论。

已通过异步问题请用户插回救援U盘，尚无回复。依已记录eMMC控制器验收方案，先外置启动再只读探测内部盘，不能在正在使用的eMMC上热切V3或无恢复入口试换根盘布局。

## 收到U盘后的下一步

核对实际分区/COREELEC和STORAGE，保留现有启动组；从暂存配套更新外置盘，使用只读probe DTB/脚本，保留可回退入口。用户允许当前验证，但需要其插盘的步骤先等待回复。引导新内核后确认V3、实际协商50MHz/8-bit DDR，再固定区域只读CRC/摘要；新增错误立即保存首错停压测。稳定后另验文件写回、内部启动与PM，不拿主机检查或一次启动代替验收。

## 用户后续明确授权直接内部升级

用户明确“我还没回去，你直接重启吧，如果有问题我再插入救援u盘”，覆盖本轮等待外置介质的约束。已告知保留USB救援优先/失败等待回家恢复。无线102暂不响应，改用主机密钥及MAC匹配的有线11，确认仍84d46e6f，尚未因新构建启动。

内部V3 DTB生成完成，mpt-rw门禁沿用ENV现有`e900_emmc_mpt=rw`。专用升级脚本先预检新payload/DT来源、原始boot槽边界和FAT回退空间；新kernel/initrd/DTB均能装入原read长度，所以**不需要写ENV**，USB优先和其它键保持。当前配套备份到/storage/e900-validation-47076789435/backup；旧.e900-prev470组只有逐字节核对其已存/storage副本后才回收FAT空间，新回退组命名.e900-prev470767。正在执行升级，后续实际部署/启动结果以追加记录为准。

## 已实际部署、软重启并验证

授权后完成。新boot `ab350b4b-40ca-43ef-8585-be510dce41d7`，release `20261203093435`。新组原始boot区与FAT均读回一致；ENV逐字节保持不变，USB优先不变，BL/MPT/data不写。原当前配套及boot/env备份在`/storage/e900-validation-47076789435/backup`，FAT回退组`.e900-prev470767-*`；更老一组的字节一致存储副本仍在`/storage/e900-update-47032240374/backup`。[部署记录](deployment.jsonl)、[单机专用脚本](update-internal.py)。日志deployed的rebooted=false表示脚本本身不重启，之后明确执行systemctl reboot，新boot已证。

实机初始化日志controller=3/chip=2a/init_clock=1000033c。实际协商50MHz/49.8MHz、ios width3(8bit)、timing8(DDR52)、1.8V，不是仅DT能力声明。初始化与运行未出现CRC、req failed、EXT4/I/O error。V3 CLOCK1000024a、DELAY1/2与ADJUST全0、CFG00804896；未手调相位/延迟。

[固定区域短测](v3-read-write.json)：`/dev/boot`两次各32MiB O_DIRECT，摘要均等于本次实际写入raw boot组的e81a0e44…，约65.99/66.15MiB/s；1MiB普通文件写入、fsync、O_DIRECT回读一致，临时文件已删。全程错误计数0→0。不是全盘写测试，不能外推长期稳定或所有介质寿命。

Kodi/ConnMan/蓝牙均active、failed units0；有线/无线分别绑定接口对网关2/2，BTfaultN。[服务/网络](postboot.txt)、[完整新启动内核](after.dmesg.gz)、[摘要](summary.json)。HPD0，未测电视画面/播放/实体按键/蓝牙遥控，不把服务正常当显示验收。

**当前保留原厂组合，停止无依据调参。** 软启与短读写通过；断电冷启动、长稳及休眠恢复尚未验。本版仍无wireless0007及实验WoWLAN BL，不能将本次无线普通联网当无线唤醒修复。盒子当前双网在线，未做第二次重启或PM。
