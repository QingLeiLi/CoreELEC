# Wi-Fi连接列表为空：AP残留/固件assert与热重载异常

用户准备IPTV双网接入时报告连接列表无Wi-Fi。实机旧boot6428952f，wlan0存在、rfkill未阻断、ConnMan WiFi Powered=true但无service。近期有tether bridge加入/移除，ConnMan Tethering=false，但iw dev仍type AP、ssid CoreELEC-AP。单次scan报告completed却仍无网络。

实际错误：uptime3818.004557 WCN Assert connect/source/wifi/hal_11ac/RF/RFHW/Marlin3E/rf_marlin.c:1155 pri20_offset==NO_OFFSET；后续WIFI_CMD_SET_IE CMD_RSP_TIMEOUT_ERROR。说明固件异常，不是漏装驱动；AP关闭到此断言的精确命令链尚未白盒证明，不认定唯一根因。

处置：经有线SSH保留连接，disable wifi；临时mask BT/attach并停止后卸载sprdbt_tty、sprdwl_ng、uwe5621_bsp_sdio，三者均返回0。重载却遇sdiohal already registered/-16，SDIO rescan超时。恢复runtime masks时系统出现kernel paging request/dev_uevent Oops和Panic，自动重启为b20a456f-67f4-4cc6-9ce1-6c7dabbd8671；**未实际执行预告中的systemctl reboot**。热重载不安全，不重复。

原pstore另有uptime3819 aml_sd_emmc_pre_dma警告、3834 dev_watchdog；必须与3953热重载后dev_uevent Oops区分，不将先后不同错误混成单一根因。raw pstore/完整dmesg私下保存项目根wifi-ap-recovery-20261205/e900-wifi-ap-20261205/。

重启后type managed，wifi初始Powered=false（前轮disable持久化），重新enable；立即scan先No carrier，随后单次scan成功，ConnMan列出附近2.4/5GHz网络，无新RF assert。Kodi/ConnMan/BT/attach active、eth0仍11。runtime masks均已移除；bluetooth disabled、attach static为原镜像的按需启动方式，未改为禁用。

用户已告知退出重进连接页并连接家庭Wi-Fi。尚未取得Wi-Fi IP/关联验收，不允许据本轮扫描成功让用户立即拔管理有线接IPTV。

待修：热点关闭后STA恢复/扫描的固件RF断言；BSP卸载未注销sdiohal导致重载失败及潜在悬挂回调。当前只记录、不改变源码无线行为；后续以原始输入/注册生命周期白盒审查，不能宣称重启恢复等于修复。
