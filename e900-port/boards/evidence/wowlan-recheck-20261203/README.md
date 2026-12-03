# WoWLAN重新验证：配置通过，实际休眠待恢复条件确认

2026-12-03，用户要求重新验证，不通过则修复。仅配置检查；**未休眠、未重启、未发Magic、未改BL或eMMC**。同boot84d46e6f，当前内核f718/4.9.269。原始结果见[config-only.json](config-only.json)。

## 实测

- Wi-Fi关联正常，HCI fault=N，tracer=nop，固件time_out0，PM诊断30；有线carrier1/WOL g，可用作独立日志路径。
- WoWLAN原disabled，`iw phy phy0 wowlan enable magic-packet`返回0；读回enabled/magic packet。目前保留该临时设置，未加入启动持久化。
- 启动WCN配置仍0x8c7931；真实union定义bit15是wl_wake_host_en，当前0。普通SDIO IRQ复用esmd3不等于启用Wi-Fi唤醒输出。
- 当前根盘只有eMMC，历史7次CRC/同boot记录保留；尚无外置救援介质，不能将本轮配置成功当存储恢复安全证明。

已询问用户本次异常后能否断电恢复，尚未获得回复；依仓库实机协作规则先停在休眠之前，不把历史允许恢复当本次物理可用确认。

## 源码边界

固定无线源c9621e32：BSP/platform/wcn_boot.c的AML分支在启用WL_WAKE_HOST_EN时才加入WL_WAKE_HOST；发送SDIO config时据此设置bit15及触发极性。现有BT_WAKE_HOST已启用，所以BSP/sdio/sdiohal_main.c中`if (marlin_get_bt_wl_wake_host_en())`的AP_SUSPEND/AP_RESUME并非必然没执行；**不能靠新增AP通知当作修复Wi-Fi缺口**。

WIFI/cfg80211.c声明WoWLAN并提供set_wakeup，WIFI/cmdevt.c通过WIFI_CMD_SET_WOWLAN发送过滤命令。iw返回0/配置读回不证明CP ACK或深睡唤醒；set_wakeup是void且原实现不检查sprdwl_set_wowlan返回值。需对照实际驱动命令/ACK，而非据iw输出宣布固件已配置。

现移植BL301 source callback仅新增有线PHY bit9，BL30 IRQ23/slot10/返回reason10处理有线；这不构成无线GPIO到M3的完整路由。历史旧BL301未找到Wi-Fi专用分支，只能称尚未证实覆盖，不能以局部扫描绝对断言硬件不支持。

## 一轮实验与判据（待用户确认可恢复）

1. 重取当前boot、无线关联/真实通信、HCI无故障、eMMC新错误数，确认独立有线接收端实际收到READY。保留原WoWLAN、timer、trace设置并预置清理；锁内存采集，恢复后先通过有线UDP送日志，不能依赖无线SSH拿证据。
2. 仅一次`mem`，使用既有单os.write机制；固件45秒兜底。先留安静窗口，REQUEST握手后20秒只发无线MAC48:7e:48:12:8e:eb对应Magic。记录实际发送时间，不能复用有线MAC02:c9:28:d4:bc:8f。有线保留用于日志；读取真实wake reason区分Wi-Fi、PHY、timer、IR。
3. 同一轮保存PM实际进入/退出、固件reason/睡眠时长、WCN首命令/ACK、SDIO IRQ/RX与GPIO触发配置、接口carrier/路由及存储首错。单凭LED、IP地址还在、PM命令提交返回均不算唤醒通过。
4. 通过需要：真实睡眠，包后且兜底前恢复，并有无线唤醒原因佐证；随后Wi-Fi无需手工重启自动关联并实际通信。仅timer恢复、有线可达或显示恢复均不能代替无线端到端成功。
5. 无线包无唤醒、timer恢复：优先WCN host-wake输出→物理GPIO→M3/BL路由，不能先猜DHCP。已唤醒而Wi-Fi失效：按最早缺失的TX/IRQ/RX/ACK查恢复，不能和wake入口混为一项。CRC/IO恶化或日志缺失立即停止，先取证/恢复，不叠加第二轮。
6. 修复按证据分别处理WCN配置/协议、低功耗路由或恢复IRQ；不能直接默认打开WL宏或写猜测GPIO。已有wireless0005恢复IRQ类型补丁与其验证范围单独核对；新eMMC V3源码尚未部署，不能冒称已排除存储因素。
