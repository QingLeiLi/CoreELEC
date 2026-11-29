# systemctl suspend 与 restart kodi 白盒核查

核查2026-11-29；盒子USB build296，原始内核参考50c8e8154c5aba3c7cd8438d04dd5fdd51733e41。仅只读核查，没有再次休眠或修改输出。

## suspend

现场systemd-suspend.service运行/usr/lib/systemd/systemd-sleep suspend。串行pre钩子按升序、post倒序运行；插件sleep钩子和用户sleep目录当前没有匹配文件。99-suspend-modules.sh只处理配置名单（jme/asix等，不含本机amstream/WCN），不等于卸载所有媒体驱动。reset_usb_hub.sh仅odroid_n2plus命中；wifi.power无执行权限，不能因存在便声称执行。disk-park.sh受/run/disk-park.dat与PARK_HDD控制。

内核执行进程冻结、设备suspend/late/noirq、非启动CPU离线、syscore suspend，再进入gx_pm.c:meson_gx_enter→meson_gx_suspend→arm_cpuidle_suspend(max_idle_lvl)。现版丢弃该返回值，外层返回0，故服务success不能证明实际睡眠成功。现场Suspended for 0.000 seconds，晚于返回才发送Magic Packet，不能判WOL通过。

实际显示还有legacy early_suspend/late_resume链，不能只看普通platform PM：日志确有osd_suspended/osd_resumed以及hdmitx_late_resume。osd_hw.c:osd_suspend_hw对OSD_NORMAL及以下保存/清除VPP_MISC的OSD相关混合位，恢复时写回并notify_to_amvideo；不是停止Kodi进程这么简单。其它OSD版本另有blend/arbiter/AFBC保存恢复，不能套本板。

hdmi_tx_main.c:hdmitx_early_suspend设置AVMUTE、清ready/VIC/EDID及HDR/AVI包，关闭相关时钟，并调用硬件early-suspend控制；hdmitx_late_resume开时钟、重读HPD/EDID、set_disp_mode_auto并发事件，再调用硬件late-resume控制。普通amhdmitx_suspend/reset HDCP和amhdmitx_resume/I2C_REACTIVE只是另一组回调，不能据普通resume没有mode-set就说整个恢复链没有mode-set。

因此候选对照应包含OSD混合保存/恢复、HDMI实际mode-set/AVMUTE/PHY与CEC接收端事件；尚无证据将某一个定为根因。完全断电后仍黑不能只用RAM里的resume状态解释，也不能据此宣称永久写坏。

## restart kodi

现场unit ExecStop=kill -TERM MAINPID，等待kodi.sh及kodi.bin退出（TimeoutStopSec=30）；ExecStopPost=kodi-safe-mode读取boot.status。现场boot.status=OK，无SAFE迁移分支证据。启动依次aml-wait-for-dispcap.sh、kodi-config、kodi.sh→kodi.bin --standalone -fs；应用重新打开图形/音频/CEC设备，非硬件整链复位。

kodi-config会确保sources/guisettings存在、生成/run/libreelec/kodi.conf及临时库链接等；不能说命令完全不写文件。Kodi退出也可能保存用户设置。kodi-safe-mode常规写boot.status=OK，SAFE分支才会迁移配置/重启，本次不应套用。

e900-osd-rdma-image.service是Type=oneshot、RemainAfterExit=yes；Kodi只Requires/After它。restart kodi不会重新执行已active(exited)的开机OSD恢复。此次08:11:29停止、08:11:34成功退出、08:11:35重新启动，用户确认仍全黑。

## 边界

上述命令没有直接烧录eMMC、修改bootloader或持久环境。休眠会改硬件状态；重启Kodi会经过正常配置读写，不能概括成毫无副作用。当前SSH/Kodi/OSD计数正常不代表有效HDMI像素，黑屏根因未定。下一步只做正常/异常显示配置与驱动状态对照，不再重复休眠。
