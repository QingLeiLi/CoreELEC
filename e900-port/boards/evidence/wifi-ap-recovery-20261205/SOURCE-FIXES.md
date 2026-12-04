# Wi-Fi热点残留与SDIO卸载：源码修复与验收边界

## 问题台账

| 编号 | 已确认的问题 | 处置 | 仍待验证 |
|---|---|---|---|
| W1 | ConnMan1.43关闭热点只撤网桥、清tethering，未结束supplicant AP连接；内核仍AP时站点扫描已经获准 | connman/0001：E900专用开关启用Disconnect/RemoveNetwork；完成前保留内部扫描排斥；完成后恢复autoscan | 新ARM二进制下AP→managed、反复开关热点和真实Wi-Fi关联 |
| W2 | AML remove_card刻意保留物理SDIO卡，却被exit复用，跳过unregister后释放模块数据；后续重复注册与dev_uevent Oops吻合 | wireless/0009：记录成功注册，最终exit先停止线程/注销驱动再释放IRQ GPIO和数据；普通power-cycle保卡语义不变 | 新模块启动后的IRQ/work队列实际退出；禁止拿旧模块热重载验新修复 |
| W3 | 无线固件RF断言rf_marlin.c1155 pri20_offset==NO_OFFSET，后续SET_IE超时 | W1阻断一条源码可证的AP残留扫描路径，**尚未证明此断言唯一由该路径触发** | 新构建AP启动/关闭/扫描前后state、信道/宽度、WPA日志；固件自身RF实现未取得源码 |
| W4 | 原故障转储时已有aml_sd_emmc_pre_dma警告与dev_watchdog，早于模块重载后Oops | 原始pstore已归档，不与W2合并或谎称W2已经修复它 | 需要单独核对转储缓冲与DMA映射；不通过再崩溃来收集 |

旧实机基准：boot6428952f异常；热重载引发自动重启，新bootb20a456f扫描恢复。当前机运行旧软件，没有部署本轮补丁。

## W1具体顺序

补丁保持原逻辑为默认；仅decoder镜像带connman.service.d/30-e900-tether-recovery.conf的E900_WIFI_TETHER_RECOVERY=1启用。变量缺失、0、yes、2均走上游原路径。保留关闭开关便于对照，不全局修改其他profile。

关热点：先保留wifi->tethering=true（现有throw_wifi_scan/wifi_scan会拒绝扫描），提交GSupplicant Disconnect，再撤网桥。等待Disconnect/RemoveNetwork回调成功且接口匹配，才清tethering并启动autoscan。这个动作不卸载内核模块、不重启ConnMan、不碰有线网络。

固定wpa_supplicant2.10源码实际链：DBus Disconnect→wpas_request_disconnection→wpa_supplicant_deauthenticate→wpa_supplicant_clear_connection→wpa_supplicant_mark_disassoc(events.c)→wpa_supplicant_ap_deinit→wpa_drv_deinit_ap→driver_nl80211_deinit_ap→set_mode(STATION)。驱动实际执行是否成功仍需iw dev/码流和错误日志，不能把DBus完成当硬件模式验收。

异步错误与边界：立即失败保持原状态且不泄漏device引用；回调失败/接口变化不放行站点扫描；15秒回调丢失看门狗取消请求并报错，同样不放行；显式Wi-Fi断电/设备移除同步取消请求和timer、释放本轮引用；重复关闭不创建第二请求；等待关闭期间拒绝重新开AP；AP创建尚未完成（tethering_param存在）时拒绝与之竞态，而非偷偷把待创建AP当作已关闭。

补丁不自动重启无线芯片；固件已assert时仍需受控恢复，不将普通scan返回completed视为收到AP列表。

## W2具体顺序

普通AML remove_card仍保留原早返回，不能为了卸载修复破坏休眠/普通无线电开关。新增注册/注销wrapper：只成功注册才记owner；scan超时与host缺失解除注册并清owner；重复/失败注册不会覆盖已持有的owner。register错误分支补原先漏掉的scan wake lock释放。

最终AML exit：flag_init=false，停止RX/TX线程，若本模块成功注册过则同步sdio_unregister_driver（执行remove/free_irq），之后释放GPIO、misc资源、p_data。非AML正常退出保留原顺序。没有注册或已在失败路径注销时不重复unregister。

## 验证

- check-sdio-driver-lifetime：执行真实旧exit复现悬挂注册；真实新exit验证清理顺序/重复周期/no-card/失败注册/重复注册/错误清理/非AML对照；GNU89与GNU99严格编译。
- check-wifi-tether-recovery：执行真实tech_set_tethering和throw_wifi_scan，验证旧版不停止AP仍放行scan；新路径的提交/成功/失败/重试/超时/取消/引用/快速切换/创建中状态/空接口/内存错误/开关隔离；GNU89/99。网络与radio是mock，不能写成PHY/固件已修。
- check-local：全补丁含新ConnMan按顺序应用固定源；新增类别纳入检查。使用tests/source-fixtures.json作为来源，避免本地旧source-manifest漏文件。
- check-wireless、check-build-cache、check-osd-image-overlay、check-wcn-irq-restore、check-pm-radio-errors通过，旧接口/镜像/缓存保护保留。新测试已接入Actions构建前检查。
- ConnMan补丁仅失效connman；无线补丁失效uwe5631-aml；工具链保持兼容复用。**本轮未运行完整ARM编译、未推送/触发云构建、未部署、未再做热点或模块热重载实测。**

## 下一轮验收顺序

1. 从包含本轮源码的完整image启动，保存boot/构建版本，先确认菜单、有线管理、WLAN managed、蓝牙与IR正常。
2. 普通STA扫描/关联家庭Wi-Fi，确认DHCP/路由与稳定数据收发，保存参考。不能先开热点破坏初态。
3. 保留有线SSH，记录ConnMan/WPA日志和iw类型，再开AP→关AP；以实际type managed、扫描列表与再次关联成功作为判据。若RF断言，停止重复、保留首次错误；不热重载旧模块。
4. 至少重复三轮，覆盖AP创建未完成快速关闭（应明确busy、随后可重试）、正常热点关闭、Wi-Fi关闭/开启；不能把被拒绝操作写成通过。
5. 新源码模块的卸载/重载另轮、有物理恢复保障时才测试；关注sdiohal注册状态、IRQ/线程注销、内核错误以及BT恢复。不能通过只编译通过宣称热重载安全。
6. WOL/PM属于回归项，不能混在热点问题未收敛时同时操作。W3/W4不因W1/W2主机测试通过而勾选解决。
