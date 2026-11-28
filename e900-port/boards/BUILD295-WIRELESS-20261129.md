# build295无线首次部署与阻塞

2026-11-29，用户“wifi和蓝牙构建完了，先测下”，确认方便重启观察，后续“继续”。使用成功run46154210925，源57e63a7f174da2581b2f59f90b3b8e9803d58fe4，CE21.3-Omega_devel_20261128142456；含无线接入和SYSTEM内OSD补偿，不含后续hwdb/OSD0048/WOL0049。GitHub匿名API限流后经公开网页及nightly.link取得产物。

从同一USB-TEST镜像读取Image/initrd/SYSTEM/DTB，文件提取记录在[evidence](evidence/build295/extracted.json)，确认SYSTEM有三UWE模块、wcnmodem.bin及sprd服务。没有二进制修改内核；引导脚本只改文件名和SYSTEM_IMAGE/BOOT_IMAGE选择295组，保持wait0/log4。

当前294活动组保留在FLASH供回退，293闲置组先归档到/storage/e900-build295/archived293后移出FLASH；旧入口备份在previous/，回退脚本/storage/e900-build295/rollback.sh。新组上传到STORAGE再写FLASH，入口最后切换，写完sync，余99.4MiB。不写eMMC。用户已确认观察窗口后重启，新bootfc9a3767-c721-449f-b06e-cdc3ff8d7f1c，cmdline选择SYSTEM295/Image295。有线SSH正常，镜像OSD补偿service success/recovered；用户可见菜单反馈仍待回复，不能以服务结果替代画面。

## 首个故障点：SDIO枚举/调谐

启动后sdio和sd两个host存在，TF卡mmcblk0枚举，但/sys/bus/sdio/devices为空、无ttyBT0/hci0、sprd服务未触发，ConnMan只有有线。三个无线模块文件确实存在，非打包遗漏。

手动modprobe sprdwl_ng触发BSP供电和sdio_reinit，内核反复打印200MHz tuning/all window 0..4/window is not sharp；modprobe阻塞在sdio_reinit→flush_work，未进入已确认的WCN固件下载/芯片ID阶段。sprdwl_ng与uwe5621_bsp_sdio在lsmod出现不代表初始化完成。后续sprdbt_tty/hci_uart命令排在同一shell首条后面，尚未报告完成，不当成蓝牙驱动失败。

[原始保存的日志](evidence/build295/wireless-first-load.log)因高频循环覆盖ring，仅保留故障稳态，不含完整首次供电前缀；不将该文件当作初始全过程。没有卸载正在初始化的模块、共享复位、改显示、关机或WOL实验。

源码明确两点：

1. P212继承父节点max-frequency100MHz，但旧驱动实际从子节点sdio/f_max读取200MHz并赋mmc->f_max；只改父属性不能限制本驱动。
2. aml_sd_emmc_execute_tuning_在best_win_size==clk_div时，d1_dly从寄存器4位读出，条件d1_dly<16永真；15加到16写回4位字段后可回绕，再goto tunning。现场全窗反复命中与该路径一致。尚未修改此内核代码，不据此宣称所有硬件错误均来自这里。

## 下一项已准备但未部署

单变量将SDIO上限降至50MHz，同时一致修改父max-frequency和旧子f_max；保持其它caps/供电脚/驱动不变，计划在[sdio-50m-plan.json](evidence/build295/sdio-50m-plan.json)。派生DTB位于本机trial-build295/e900-dtb295-50m，尚未上传/切换，不需全量编译。

已询问用户菜单状态及能否继续一次重启，**等明确回复**后才执行：若菜单正常且方便，保存原DT，部署派生DT并重启，先看实际SDIO频率、是否仍调谐循环；然后加载驱动，确认枚举/芯片ID/固件下载，再扫Wi-Fi/BT。若仍失败，保存新boot日志并停止，不能叠加PWM/电源猜测。驱动init卡住可能令普通软重启不完成，如需用户断电仍先等回复。

当前未验Wi-Fi扫描/连接、蓝牙扫描/配对、射频能力/地址唯一性。下一次要修源代码的调谐边界并补有限失败机制，但本轮先用对照判定低速路径可否使芯片初始化推进；不把50MHz临时方案直接当正式高速适配。

## 50MHz对照已部署，启动结果待回

用户确认“菜单正常，可以重启”，证明首个295启动菜单可用。已将只改SDIO父/子时钟上限的50MHz DTB写入/flash/e900-dtb295，原DTB备份/storage/e900-build295/e900-dtb295-before50m，sync并回只读后收到DEPLOYED_SDIO_50M。内核/SYSTEM和引导脚本不变。随后systemctl reboot，SSH正常断开，但观察窗口内ping/22端口未恢复，尚无新boot证据。原调谐线程可能阻塞关机只是候选，不能认定新DTB导致启动失败；已询问用户电视状态，等待回复，不重复重启或要求直接断电。

## 50MHz对照结果

用户报告HDMI无信号，询问后用户重启，再获新boot `f160f93f-7501-4a22-a660-7e6aff6d4595`。用户只说“重启了”，不将本次确定标为真实断电启动。SSH有线恢复，运行时子f_max=50000000，源日志也报告实际49.8MHz、请求50MHz。先保存before-load，后台单次modprobe sprdwl_ng并记录退出码，避免交互shell继续排队其它动作。

约77.07s供电请求，77.48s开始50MHz调谐，两次全窗0..19后出现空窗，77.522s明确tuning failed/error -1；sdio_reinit返回后，83.216s WCN报rescan timeout/chip power on fail。modprobe退出0但未出现SDIO设备、ttyBT0或hci0，不算功能成功。有线和No vdec保持，未再改显示/重启/加载BT。完整本次内核记录在[sdio-50m-after-load.log](evidence/build295/sdio-50m-after-load.log)。

结论：只降频可以使本次调谐有限失败，不足以建立通信。继承caps仍包括UHS_SDR104，50MHz上限并未关闭高速模式选择/调谐。下一单变量应保持50MHz上限和供电脚不变，关闭SDIO子节点UHS caps以走普通SD high-speed，先核对实际路径和是否枚举，不能同时改PWM/复位等。再次需要重启，必须先获用户确认；本轮停在日志保存，尚未部署该下一DTB。

## 50MHz普通SD高速模式：枚举/固件/扫描通过

用户授权直接软重启后，仅从50MHz派生DT的子sdio/caps去除SDR12/25/50/104四个UHS能力，保留其它属性、父子50MHz上限和内核/SYSTEM。备份/storage/e900-build295/e900-dtb295-before-hs后替换同名DT，软重启完成，新boot `b32af6c0-62cb-45d9-b4af-5b3e4b01595f`。运行时caps确认不含UHS。单次手动modprobe sprdwl_ng成功完成，SDIO设备sdio:8800:1出现，WCN固件ready并报告MARLIN3E_20A_W22.47.2，读取three_ant并使用wifi_56630001_3ant.ini；wlan0创建，udev自动加载BT tty/hci_uart，hciattach服务正常，蓝牙控制器48:7E:48:12:8E:EC powered=yes。原始日志见[sdio-hs-after-load.log](evidence/build295/sdio-hs-after-load.log)。

ConnMan Wi-Fi扫描成功，能发现多个2.4/5GHz网络；未将周边SSID完整写入正式文档。Wi-Fi MAC为48:7e:48:12:8e:eb；是否出厂唯一仍待核实，不能批量复制默认地址。当前用户要求先不配对蓝牙，改验Wi-Fi连接。已请求用户通过电视连接或提供SSID/凭据；暂未取得IPv4，没有把扫描通过当作联网通过。没有发起蓝牙配对或切断有线连接。

下一步：收到已连接反馈后核对关联/BSSID、DHCP、经wlan0绑定的网关/外网通信及稳定性；保持eth0 SSH。随后将已验证的SDIO配置和必要的主动驱动加载入口落地源码；仅靠SDIO枚举后的udev加载会在本板形成启动依赖环，需要启动前主动加载BSP/Wi-Fi，但具体持久入口尚未安装。

## Wi-Fi连接与实际通信通过

用户在电视连接并回复done。同boot b32af6c0，wlan0关联5GHz/5825MHz，DHCP地址192.168.31.102/24，信号约-28～-29dBm；eth0保持192.168.31.11以保留SSH。所有以下测试明确绑定wlan0而非使用默认有线路由：

- 两组各10次ping网关192.168.31.1，均0%丢包，第二组平均4.290ms。
- 外网HTTP连接探测返回204，curl报告local_ip=192.168.31.102。
- 从Mac临时HTTP服务下载16MiB到/dev/null，HTTP200，1.803618s，9,301,978B/s（约8.87MiB/s、74.4Mbps）；服务端也记录来源192.168.31.102。不等于最大吞吐，未测上传/长期并发。
- wlan0 RX计数13770→17395500，TX15798→175951，RX/TX错误计数均保持0，测试后仍关联。临时HTTP服务已停止。

[原始测试](evidence/build295/wifi-connected.txt)。当前确认5GHz连接、DHCP、局域网/外网基础通信及单次吞吐。2.4GHz仅扫描通过，长期稳定、断线重连、自动加载后跨重启连接、吞吐上限和BT共存未验。普通高速/50MHz DT仍是临时对照，启动需主动加载驱动，尚未落地自动加载及源码配置；不能据本次成功宣称新烧U盘自动具备同功能。按用户要求没有配对蓝牙，没有断开有线。
