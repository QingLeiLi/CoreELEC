# build296 回归：wcnlog 与 amstream 主设备号冲突

2026-11-29，同boot `738332e0-50e5-4b59-9964-366b8a261a90`，run46177203143/source1e236f28ce，USB SYSTEM296/Image296。

## 已观察的故障链

用户确认Kodi菜单正常并允许播放60秒H.264彩条。Player.Open返回OK，但Kodi约10秒后报`Failed to open Amlogic Codec`，`/sys/class/vdec/vdec_status`始终No vdec，/dev/amstream_vbuf和amstream_vframe不存在。播放器接受请求不等于实际解码成功。

同boot内核11.286s开始Amlogic A/V streaming port init，11.289s报`Can't allocate major for amstreaming device`、mesonstream probe返回-16（EBUSY）。/proc/devices显示255已经由wcnlog占用。证据在[启动/播放日志](evidence/build296/boot738332e0/)。首播失败后保存了日志，结束本次Player会话，不自动发起重播。

## 源码确认

- pinned Linux `include/linux/fs.h`：CHRDEV_MAJOR_HASH_SIZE=255。
- `include/linux/amlogic/major.h`：AML_BASE=CHRDEV_MAJOR_HASH_SIZE；AMSTREAM_MAJOR=AML_BASE。
- pinned media_modules `drivers/stream_input/amports/amstream.c:amstream_probe`固定register_chrdev(AMSTREAM_MAJOR,"amstream",...)，失败就退出，不创建amstream节点。
- pinned [UWE源码](https://github.com/CoreELEC/uwe5631-aml/blob/c9621e32c743ed37bdb54a60f8aa8b329b4bb56f/BSP/platform/wcn_log.c)固定WCN_LOG_MAJOR=255。先尝试register_chrdev_region(255)，只有失败或major=0才走已有alloc_chrdev_region；后续cdev/device_create/清理均使用wcn_log_major。
- 下载的完整UWE源码包SHA256=`19764d9bf428fa480708a767c6bfc9ab755d2559f58e17fed0c3659aa8608b74`，与CE固定package.mk一致，不依据其它分支猜测。

因此本次是无线自动加载先占固定255，阻止amstream注册。此前先启动媒体、再手动modprobe无线时，255已被amstream占用，WCN会自然进入动态分配路径，所以单独无线验证没有暴露这个顺序回归。后半句是源码推导的顺序解释；本轮没有重载驱动现场复现反向顺序。

这是当前视频无法打开的直接原因，不能用此解释此前已成功解码后的VD1/VPP黑屏，也不代表HDR颜色问题解决。

## 最小修正与缓存

新增`wireless/0001-wcnlog-dynamic-major.patch`，只将WCN_LOG_MAJOR默认值255改0，使用驱动已有动态分配路径。设备名、minor、文件操作和注销逻辑不改，保留Amlogic解码ABI。独立patch family安装到uwe5631-aml/patches，增删/改无线补丁只使uwe5631-aml缓存失效；已有Linux0053等独立内核变化仍会重编内核，不承诺本轮最新全部源码只需编无线。

实际分配分支抽取并C编译，验证原静态路径抢255导致媒体EBUSY、新动态路径在两种加载顺序均不抢255、分配失败传播。patch安装顺序、无线构建/缓存检查通过；全部48项workflow主机检查通过，日志见[wireless-major-host-checks.txt](evidence/build296/wireless-major-host-checks.txt)。主机模型不等于ARM模块和真实共存通过。

## 下一轮实机判据

使用匹配SYSTEM/内核、包含此无线补丁的构建，先按正常自动加载启动。必须看到：

1. /proc/devices中amstream=255，wcnlog为其它动态号；/dev/amstream_*存在，mesonstream绑定成功，无EBUSY。
2. Wi-Fi仍自动加载/重连，绑定wlan0通信可用；BT仍只记录控制器识别，配对未验。
3. 用户准备好后静音H.264首播有实际decoder状态及画面，再Stop/replay；随后独立HEVC SDR对照。

本轮未卸载无线、未解绑媒体、未复位WCN、未改运行中寄存器。修正尚未编译部署；当前盒子保留build296菜单，eMMC不动。
