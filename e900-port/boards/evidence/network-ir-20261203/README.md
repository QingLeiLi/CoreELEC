# 有线与原厂遥控键表遗漏（2026-12-03）

Boot cd3a32ee，eMMC685。用户确认独立重启电视恢复，之后反映路由器将.11显示WiFi且遥控无效。

## 有线事实与纠正

eth0 DHCP .11、MAC02:c9:28:d4:bc:8f、100M Full/carrier1；wlan0 DHCP .102、MAC48:7e:48:12:8e:eb。Mac最初两个IP均ARP到无线MAC，盒子到Mac两源IP回程均wlan0，各接口arp_ignore/announce0。因此此前将.11 SSH可达当作有线验证不成立。

首次绑定eth0 ping网关3包全丢，之后AF_PACKET仅绑定eth0实见ICMP出/入；再复测2包均回复，1.121/1.019ms。入包packet_type0、目的MAC02:c9:28:d4:bc:8f，源MAC44:f7:70:cd:c6:e5；物理eth0收到网关Echo Reply已证。接口CRC/fatal_bus_error等均0。本轮未修改网络配置，首次丢包的确切原因未确定；不能仅凭成功复测否认之前短时失败，也不把路由器UI归类解释成无DHCP地址。ARP混用尚未改持久策略，后续WOL必须用独立物理路径判据。

## 遥控定位

1. 现机meson-ir协议NEC/RC6与eventlircd active，原始首次采集239项、无LIRC按键，仅该计数不足以推出键码。
2. 第二轮完整时序158项保存在ir-timing.json，两个完整NEC帧均bytes b3/4c/d2/2d，地址/命令反码有效，scancode b3d2。运行表无该项，只有通用Odroid b2d2。临时仅加b3d2后，实际eventlircd收到KEY_DOWN（mapped-down.json），用户确认屏幕亮、有反应。
3. 用户指出原映射已从备份提取。核对源码及685提交确实都含原厂37键e900v21c.toml和meson-ir rc-empty加载规则；运行SYSTEM既缺该文件、默认规则又仍选libreelec_multi.toml。纠正此前“旧原厂表只有b2”的说法：b2来自通用表，原厂源码早有b3；也没有证据表明用户遥控器改变了地址。
4. 已将仓库原厂完整键表复制到/storage/.config/rc_keymaps/e900v21c.toml，创建用户rc_maps.cfg并立即ir-keytable加载37键。官方70-infrared.rules明确优先该用户文件，/etc/rc_keymaps为对应用户目录符号链接。用户后续确认“都正常了”。剩余键原始采集为0项，未用它推导键值，完整表直接复用原厂备份成果。

## 构建根因与持久源码修复

build.sh在.e900-work/CoreELEC-decoder独立克隆固定上游提交，再调用install-patches.py。开发仓库projects/下两份原厂文件虽早在5b4ed775d5提交，原image_overlay_files却没有复制它们。独立构建因此仍打包上游通用键表。这不是IR接收/硬解/CPU分支问题，也不是原厂备份映射有误。

现将原文件带到自包含e900-port/config，并把etc/rc_maps.cfg及usr/lib/udev/rc_keymaps/e900v21c.toml显式登记为decoder镜像overlay，自动进入独立checkout、缓存状态和最终SYSTEM。check-osd-image-overlay运行固定上游实际image复制函数，验证37键原表与原文件一致、选表规则唯一指向e900v21c.toml；缓存/内核与工具链保留、局部修改保护通过。

当前旧SYSTEM的用户覆盖仅是桥接，正式新镜像不能依赖它。后续源码decoder+image构建应原生带表；新SYSTEM实机部署后须比对正确系统文件，再移除本轮字节一致的用户覆盖验证默认路径。本轮未构建新SYSTEM，未重启，未按电源/再次休眠。新机器无需手工导入键表，实际新镜像验收待下一构建。
