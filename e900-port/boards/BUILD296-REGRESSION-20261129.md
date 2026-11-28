# build296：先回归旧版已构建功能

用户要求“构建好了一版老款，先验证之前功能”。2026-11-29只先处理已成功构建的版本，不混入本地刚新增0053的eMMC工作。

## 产物与当前状态

- GitHub run `46177203143`，success，源码`1e236f28ce40f0a1211786dcc1253dba6a8fe2cf`。
- 构建版本`21.3-Omega_devel_20261128184455`，decoder/image，VDIN capture已编；包含0048早期OSD、hwdb、0049WOL配置、0050无线自动加载/普通50MHz及0051/0052调谐；不包含0053，不做eMMC探测。
- 本地`../trial-build296/`、`../cloud-artifacts/46177203143/`；FAT文件摘要与构建readback清单一致；仅派生版本化文件名及USB入口，未二进制修改内核。
- 部署目标USB FAT，当前SD仍运行；SD救援卡不改。USB现有build295四文件保留，build294归档到USB数据区，不写eMMC/env。

## 本轮进入时的实际故障

boot=`60d9258b-0449-4b28-bb44-a5720c819f79`，旧SD295：cmdline sd295，/flash=/dev/mmcblk0p1、/storage=/dev/mmcblk0p2；USB两分区均在/var/media挂载。Kodi inactive，image OSD service失败：AUTO=0x0，START=0x34e10000，END=0x34e1010f，`Unexpected AUTO configuration`，所以Kodi依赖失败。旧runtime drop-in已移除，没有再出现上轮同名旧依赖问题。本轮不盲改旧SD的寄存器。

用户问USB接入为何没有USB启动：运行中插USB不会切根；当前只能证明SD在运行且USB已接入。未确认两者是否都在上电前接好，不把这一事实扩大成优先级验收。USB回归需先安全关机，取出SD再上电。

## 部署与回退约定

USB数据区`e900-build296/`包含payload、provenance、部署脚本和`rollback-from-sd.py`；previous保存原三个USB入口及旧Kodi drop-in。新版本用SYSTEM内置OSD service，将USB旧runtime drop-in备份后移除，避免重复依赖。build295四文件保留在USB FAT；回退时先SD启动、USB接入，再执行受限rollback脚本恢复旧USB入口/依赖，不自动重启。

USB空间不足以放三套系统，所以build294归档至USB数据区后才放296。没有格式化分区、改UUID、覆盖SD或修改eMMC启动环境。

## 验证顺序与停止条件

1. 部署完成后记录USB剩余空间及入口，等待用户明确方便；安全关机后用户取SD、保留USB/有线/HDMI再上电。
2. 新boot必须选择SYSTEM296/Image296。取完整dmesg、OSD rearm状态/完成数、image补偿结果、kodi状态；菜单要用户确认，不靠进程替代。若失败/黑屏，保留现场，不自动复位/改寄存器。
3. 核对hwdb预生成及服务skip条件、启动关键链；分别量化，不凭logo停留猜U-Boot耗时。
4. 核对UWE主动加载、wlan0/hci0、无线扫描、已存Wi-Fi重连、有线、时间/NTP。蓝牙配对未验且本轮不做；不做WOL休眠或UHS切换。
5. 用户确认可观察后，静音H.264 SDR首播/Stop/replay、菜单返回，再HEVC SDR相同对照。若缺少HEVC SDR固定片源，先准备再请求观察；不拿HDR/HLG偏灰片源替代SDR通过。
6. TF热插/基础读写与遥控按键需用户配合另等回复；不自动动救援卡。冷启动、重启、HDMI热插拔另逐轮确认，不连续盲测。

部署中/已部署不等于启动通过。完成后更新本页与当前台账。

## USB部署完成

部署结果见[deployed.json](evidence/build296/deployed.json)。USB入口已选SYSTEM296/Image296，剩余100851712字节（96.2MiB）；build295四文件原位保留、build294已归档。旧USB runtime OSD drop-in已备份移除。当前仍为SD boot60d9258b，未重启、未写SD/eMMC/env。正在等待用户确认可安全关机取SD，尚未进行新镜像启动或播放验证。

用户回复“执行吧”后，已执行`sync && systemctl poweroff`，SSH由远端断开。等待用户关机后断电、取SD、保留USB/有线/HDMI重新上电；尚无新USB启动结果。

## USB启动及首次播放结果

用户取SD重新上电后，boot738332e0确认SYSTEM296/Image296、/flash与/storage来自USB。内核1.394s OSD重放status2、AUTO=0x1000080；开机HDMI报告plugout，19.99s补偿因完成数0且AUTO非旧缺陷状态而拒绝，Kodi依赖失败。62.22s出现HDMI plugin，自带aml-hdmimonitor.sh检测到插入后restart kodi，62.95s补偿already-completing、随后Kodi启动，用户确认菜单正常。监视脚本与同boot时序吻合，不能把这轮当成“HDMI一直连接时早期OSD修正仍失败”。未由本助手手工重启OSD/Kodi，只有只读--check；之前“被再次启动但来源未明”已在此收敛。

hwdb预生成11.7MiB存在，systemd-hwdb-update按条件跳过；wlan0自动出现且连接192.168.31.102，绑定无线接口的网关3包无丢失；hci0出现但配对仍未验；WOL服务success但未休眠唤醒；NTP跳时后日期/上海时区正确，timedatectl因CE没有timedated不可用，不能据此称NTP缺失。TF卡取出尚未回归。不以systemd总耗时代替实际菜单时间。

用户允许H.264首播后，底层解码器打开失败。已定位wcnlog固定major255抢先注册，amstream probe -EBUSY导致设备节点缺失；不是本轮已确认的VD1输出故障。已写最小动态major源码修正，未部署，详见[根因与回归判据](WCNLOG-AMSTREAM-MAJOR-20261129.md)。保存日志后结束失败播放，无第二次重播/HEVC实验。

用户要求临时处理后，已采用可撤销的先stream_input后WCN加载顺序；经允许软重启为boot680fd2d2，设备号/节点/无线共存恢复。经允许H.264首播实际硬解720p30，328帧且丢帧/错误0，画面反馈待回、重播未做。源码修复未编译，不能混淆两个验证对象。见[临时修复结果](WCNLOG-AMSTREAM-MAJOR-20261129.md)。

用户确认临时修复后的H.264首播流畅；允许重播时首播已自然结束（active player为空），故实际为EOF重播。第二次硬解采样393帧、丢帧/错误0，目视反馈待回，不记作Stop/replay通过。

用户随后确认EOF重播也“流畅”。临时加载顺序下H.264 SDR首播和EOF重播验收通过；硬解快照两次均错误0。保持原build296及临时配置，无进一步播放/重启；活跃Stop、HEVC、源码动态major构建仍待验。
