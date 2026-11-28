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

## build296不重编译的临时顺序修复

用户要求临时处理后，确认当前无vdec、SSH回程经wlan0。没有在线卸载共享BSP或强绑失败probe（源码失败分支也未完整注销amstream_class），避免断连和残留状态。

在USB storage增加两项可撤销配置：

- `/storage/.config/modprobe.d/90-e900-wcnlog-order-temporary.conf`：`softdep uwe5621_bsp_sdio pre: stream_input`。
- `/storage/.config/modules-load.d/e900-unisoc.conf`覆盖同名SYSTEM配置，顺序为`stream_input`、`sprdwl_ng`。

`modprobe --show-depends uwe5621_bsp_sdio`实际输出先video_framerate_adapter/media_clock/firmware/decoder_common/stream_input，最后BSP，确认kmod已识别顺序，无依赖环。此时尚未实际重载驱动；用户明确同意后已执行sync/reboot，启动结果待采集。

原有用户文件若存在已备份，回退清单在`/storage/e900-build296/wcnlog-order-workaround/rollback.json`；本次两项此前均不存在。临时配置不是永久源码修复：待动态major版本验收后删除这两个用户文件，使SYSTEM默认加载配置重新生效。删除配置本身不改变已加载的模块，下一次启动才改变顺序；不要为回退在线强拆无线。

重启验收：新boot、amstream=255、wcnlog为其它设备号、/dev/amstream_*存在，wlan0自动重连并可通信；然后另等用户同意再播放。不将配置解析成功当实机修复通过。eMMC/引导入口/SD均未修改。

### 临时顺序修复实机结果

用户同意软重启后，新boot=`680fd2d2-f77f-42d7-839b-b468889c0414`：amstream=255、wcnlog=498，/dev/amstream_vbuf和vframe均出现，mesonstream成功绑定。日志5.855s先初始化A/V stream，5.895s WCN静态号申请失败后动态分配成功；确认此前的加载顺序解释，不只是主机模型。Kodi/OSD服务active，wlan0重新获得192.168.31.102，绑定无线网关3包无丢失。证据见[新boot记录](evidence/build296/boot680fd2d2/)。

用户允许再次播放60秒H.264彩条，实际vdec为ammvdec_h264-00、1280×720/30fps，采样frame count328、drop/frame error/hw error均0，已从“无法打开解码器”恢复为实际解码。用户已确认首播“流畅”。随后用户允许重播，首播此时已自然结束（GetActivePlayers=[]），所以这是EOF后重播，并非运行中Stop对照；第二次实际硬解393帧、丢帧/错误0，用户再次确认“流畅”；首播/EOF重播通过，不能扩大到所有视频/HEVC通过。未重编/替换内核或模块，尚未验证源码动态major补丁；本轮实机是顺序workaround。
