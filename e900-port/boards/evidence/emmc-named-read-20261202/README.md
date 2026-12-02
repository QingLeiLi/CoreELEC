# U-Boot按分区名读取：四处实测逐字节通过

2026-12-02。继备份离线分析后，只在备份无法证明的实际命令执行处做一次最小启动。用户此前已授权直接操作、异常等其回家协助。

新boot e027c22f-2979-44a4-a998-9520e9a21818，trial6940172d1bce；kernel cmdline四项reserved/boot/system/bootfiles均match。

脚本从备份生成16KiB参考文件放USB。每次先从USB加载对应4KiB参考，再将另一个DRAM缓冲填0xa5，store read <partition> <RAM> 0 0x1000成功后cmp.b全部4096字节，只有完全一致才写match。四条比较均执行于实际U-Boot，在正常USB booti之前；结果从本次Linux cmdline取回，不靠串口或看屏幕。

说明：证明当前BL命名分区读取的字节偏移0及4KiB长度路径可用，并确认读的是实盘对应内容。**未验证几十MiB长读/非零offset、内部新kernel和脱USB启动，更未测试eMMC写入。** 实际执行源码见../emmc-offline-20261202/read-probe-source.txt；bootloader注册表与参考摘要在前一阶段证据。

备份在/storage/e900-emmc-named-read-20261202/previous。对照后原三USB入口恢复到18a1bf7081a238fb0ed1893f30548bf556bf76f86ba940e14bd4b66994da7e53，flash只读，当前DT emmc disabled。没有追加第二次重启。参考数据仅在USB/本机保留，没有store init/saveenv/格式化/写eMMC指令。

Kodi最初activating，日志显示等待disp_cap约62秒超时后正常active/running，蓝牙active。没有显示器目视反馈；不能将后台服务active当视频画面验收。此为既有显示等待，不混入命名读取结果。

下一阶段不更换BL：正常受控eMMC枚举/可用DT、internal boot分区/环境/FAT storage制作、长读与非零offset验证及更新策略。实际写入仍需具体范围/回退审阅与授权。
