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

## 用户授权后的实际单轮结果

用户明确回复不能现场恢复、但授权先试，异常回家再恢复，故本轮继续；覆盖上文“等待回复”。仅一次mem，没有第二次或有线MAC补发。原始[事件](events.json)、[PM返回](returned.json)、[恢复核查](postcheck.json)、[零丢失统计](stats.json)、[完整内核](after.dmesg.gz)、[trace](after.trace.gz)和[摘要](summary.json)已保存。

- 有线netconsole READY与驻留锁内存程序READY/REQUEST均实收；请求后20.060秒首发无线MAC Magic，共5包。实际mem调用51.896秒，内核真实睡49.538秒；固定DT exit_reg0xc810023c只读raw0x73b01000，高四位reason7（AUTO_WAKEUP）。**WoWLAN未通过，本次由timer兜底恢复，不是无线包叫醒。**
- 当前运行wireless0005已真实执行`restore RX IRQ type irq=47 type=0x4 ret=0`；其后BTfd09/2042 ACK均收到，channel0/3/8返回0，Wi-Fi重新关联并绑定接口ping网关3/3，BTfaultN/errors0，Kodi/蓝牙/ConnMan active。只能验本轮恢复，不扩大为多次或蓝牙遥控实际控制通过。
- eMMC恢复时旧DT重新协商50MHz，CMD8出现2次DAT2 CRC，后续PM完整退出，没有本轮已观察的EXT4错误。通过原debugfs host接口恢复试前临时25MHz、实际24.9；不能将临时降频视作跨PM持久化。新V3源码未部署。
- 本轮恢复后有线UDP/netconsole没有再送到主机（只收before-network和入睡前console），**接收链不完整，原因未明**。所幸两接口SSH恢复，同boot取回tmpfs中的after.trace/returned/stats及dmesg，四CPU0 overrun/drop；不能冒称本次七份UDP已实收或永久修好日志交付。timer0/tracernop/printk1 4 1 7读回，临时WoWLAN magic保留。

## 新白盒收敛：现固件唤醒GPIO并非Wi-Fi RX脚

对与现用WOL候选匹配的固定BL301离线执行真实source callback（Unicorn）；suspend模式sources=0x3d4、无Wi-Fi bit5，两个GPIO记录为AO2/IRQ46，以及非AO输入97/IRQ8/falling。[输出](bl301-source-response.json)，[复现脚本](inspect-bl301-source.py)参数为项目根目录，私有二进制留仓库外。

继续执行**真实BL30 0x10003c90 GPIO配置分发**，非AO实际进入0x10003bcc：传入97写0xc1109884选择器0x6b、EDGE_POL0x10001/FILTER7/NVIC IRQ8；同函数传入86则写选择器0x60，其余相同。[写序列](bl30-gpio-route.json)、[复现脚本](inspect-bl30-gpio-route.py)。此为离线寄存器模型，不是实际待机电平证明。在线Wi-Fi已核对GPIOX7、IRQ hwirq96/selector0x60；因此不能把固件已有GPIO记录97当Wi-Fi脚，也不能再混用GPIO与IRQ bank编号。这里的GPIO输入97按本函数`+10`进入IRQ mux107；Linux/固件编号已获得函数级转换证据。

这也解释历史恢复GPIO类型变为falling/filter7的来源方向，但**尚未捕获运行中具体写者/BL输入到硬件的全过程**，不把模拟输出独立当实机写者证明。现wireless0005重放请求type后，本轮恢复成功。

## 修复顺序（未部署修复）

1. WCN端增加本板限定、默认关闭的Wi-Fi host-wake实验开关，走现有CP SDIO config与AP通知协议，记录实际配置和返回；先确认魔术包过滤命令真实提交/ACK，不能仅iw enabled。
2. 固件端为本机GPIOX7建立独立、可验证的唤醒描述/IRQ槽/电平判断与reason5返回；保留IR、timer、有线IRQ23及所有电源处理。必须从真实BL30注册/handler/slot、真实BL301循环建立闭环，不能只加sources bit5或只换97→86：原循环现GPIO分支还包含BT/输出脚检查，简单换针不构成Wi-Fi唤醒。
3. 先离线执行GPIO配置、IRQ发布、poll返回和清理的机器码对照；确认不会干扰现有线WOL。生成候选不等于可刷；下一固件试写需可恢复条件，当前无人值守不写BL。
4. eMMC原厂V3对齐仍单独待救援U盘/新构建。当前在线可用，不再复现已知无wake路由的睡眠失败。
