# 持久ENV内部引导验收：无需现场拔U盘

2026-12-02用户回复“授权，但是我没法拔u盘”。精确范围：/dev/env相对0..65535，用户区绝对658505728起64KiB，只改变start_emmc_autoscript的值，其他每个环境变量、身份值及板级配置均保留。设备私有ENV二进制不提交、不分发。

## 实际写入

原始完整8MiB ENV备份留本机/USB及内部/storage/e900-env-phase2/original-env.bin。旧CRC、整段SHA95d4…及候选CRC/64KiB SHA30a2…先验证，再exclusive打开精确179:4分区、确认容量8MiB，pwrite仅首64KiB，fsync/BLKFLSBUF后完整8MiB回读。

新记录字节相同、尾部8323072字节不变；逻辑上只一个函数改变（CRC/重新排布涉及2069个字节，变化限于记录内0..6778）。ENV总SHA现20c564…，BL前4MiB及MPT704字节摘要保持原样。见env-write.json。没有再写boot/data/bootfiles镜像。

## 去除USB脚本依赖的软重启

三个USB引导入口先改名为*.e900-env-test，所有搜索名均不存在，完整内容SHA18a1…保留；无SD。U盘本体一直连接。

新boot **39b6af0e-1cd9-469a-b0ca-78d76accac77**：持久ENV经store read boot→booti，实际/flash=/dev/bootfiles、/storage=/dev/data、根loop=/flash/SYSTEM；USB脚本搜索名仍缺席。ENV新SHA重启后保持，原phase1 trial参数消失，loglevel=7与systemd.show_status=auto正确分离。该结果证明不需要USB脚本/USB系统文件才能引导；**物理未拔USB，不能宣称已测完全无USB硬件。** 亦不是断电冷启动。

## 用户不能拔U盘时的最终配置

给当前这只USB三个入口安装小型桥接脚本：先run start_emmc_autoscript调用持久ENV；若加载函数返回，再运行原USB297启动代码。原三个脚本保留于*.e900-env-test，USB297 payload/SYSTEM未改。

新boot **493cb627-9620-43e4-b596-91d515f023ca**再次回到真实eMMC根系统，ENV仍20c564…；启动早期Kodi先activating，稍后最终kodi/bluetooth/connman全active，详见final-state.json。插着这只U盘软重启可继续进eMMC，不会默认回旧USB297。加载函数返回的回退有源码，未注入故障实测；内核挂住不保证自动回退。SD/其他标准救援USB的上层优先级没有改变。

若需要强制原USB297，在Linux上将USB FAT挂为rw，然后用备份*.e900-env-test覆盖同名三个入口并sync，再改ro/重启；不要误改当前内部/flash。精确文件/逻辑见USB桥接源码，路径USB通常/var/media/COREELEC。

## AML与未验项目

v4完整候选离线重生成，纳入已验证bootargs尾空格/FILL零块；pack/check/unpack通过，无需重新编ARM内核。候选使用公共BL默认ENV，不携带本机私有记录。kernel/SYSTEM来自同685/run46845869682；生产默认ENV全项和实际Windows整机烧录仍须验收，不能以本机最小ENV改动测试替代完整AML线刷。

当前未验：物理拔USB/SD后的断电冷启、屏幕/播放与PM新版本回归、Windows无key导入/FILL sparse真正烧入/烧后MPT、救援及同型第二机。v4仍NOT-HARDWARE-VALIDATED，不放进新用户已验证正式固件目录。

## 用户最终选择：USB优先（覆盖前述临时桥接配置）

随后用户明确“改成u盘优先，我回去拔掉，方便救砖”。已将当前USB三个入口恢复原sha18a1bf…，去掉内部优先桥接；原备份仍保留，USB297四个payload存在，FAT已sync/ro。没有修改ENV、没有重启；当前493cb627继续eMMC运行。今后插这只U盘重启优先USB297，未插则由持久ENV启动eMMC。恢复原已知入口的内容核对通过，本轮没有再次实机启动USB；物理拔盘冷启仍待用户回家验。当前策略以usb-priority-restored.json为准。
