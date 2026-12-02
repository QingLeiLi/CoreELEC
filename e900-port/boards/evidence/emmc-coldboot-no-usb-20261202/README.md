# 真实拔USB冷启动与无线自动关联

用户报告“u盘拔掉了，冷启动了”，新boot2d70637d-35c9-4315-80ed-9360fcc8983e。

在线证据确认无sda/其他USB盘及mmcblk1/SD盘；/flash=/dev/bootfiles FAT ro、/storage=/dev/data ext4 rw，根loop0 backing_file=/flash/SYSTEM；cmdline为持久ENV内部启动，未注入临时引导。之前“物理拔盘冷启未验”这项现已通过（本机本ENV/本BL），不代表完整AML新烧录已验。

没有重启服务、改模块或触发扫描/挂起。Wi-Fi自动恢复原网络：supplicant completed/Scanning=false、wlan0 .102关联，绑定wlan0网关ping通过；内部profile1、外置USB参考不存在。BT UP RUNNING、RX/TX errors0/sync_fault=N。有线Wake-on g/链路正常。PMtimeout0/tracer nop，无POWER_SAVE/WCN ASSERT。首采Kodi为activating，画面/视频未取得用户反馈，不把服务当画面验收。

此轮说明已配置网络的冷启动自动关联有效，前次未配置网络时扫描状态挂住未重现；不能宣称首启空配置/PM恢复根因永久解决。下一新PM/WOL对照需用户明确能协助断电恢复，拔USB冷启动本身不自动授权挂起。
