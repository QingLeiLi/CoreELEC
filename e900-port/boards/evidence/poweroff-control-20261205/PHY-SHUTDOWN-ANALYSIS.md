# 关机PHY保留guard拒绝：白盒核对

## 结论与边界

最有力的解释是**检查时机晚于正常网卡关闭**，不是硬件不支持WOL。源码直接证明：正常ndo_stop会清空priv->phydev，且关机hook仍要求该指针存在、netif_running为真。现场有PHY suspend保电日志，后续没有PHY remove日志，符合该顺序；但旧日志没有打印guard各字段，不声称已经直接采到最终指针/运行位，其他guard条件不能从当前启动值反推关机瞬间。

这也说明0064实验helper并非本轮发Magic后重新启动的已证实必要条件；不能为了让它命中而删除安全guard、重新拉起已关闭网卡或跳过资源释放。

## 固定版本源码链

内核CoreELEC/linux-amlogic，50c8e8154c5aba3c7cd8438d04dd5fdd51733e41。dwmac-meson/stmmac_main/amlogic PHY均为tests/source-fixtures.json固定哈希的本地sources。额外phy_device.c取同一revision，压缩原文与URL/SHA并存本目录。

1. stmmac_main.c:1982 `stmmac_release()`：phy_stop → phy_disconnect → priv->phydev=NULL；随后停止队列、DMA，释放IRQ和描述符。
2. phy_device.c:794/1055/1094：phy_disconnect → phy_detach → attached_dev->phydev=NULL、phy_suspend；PHY核心get_wol若非0会直接拒绝PHY suspend，否则调用驱动suspend。本机amlogic驱动无get_wol实现，对应internal_phy_suspend分支有现场日志。
3. drivers/amlogic/ethernet/phy/amlogic.c:334 `internal_phy_suspend()`：support_internal_phy_wol为真即打印don't power down phy并返回，跳过genphy_suspend。
4. 同文件:53/320 `internal_config_init`先internal_wol_init；WOL init预先写Magic目标MAC、WOL使能和中断。不能把后续MAC PMT初始化当成PHY检测Magic的唯一入口。
5. dwmac-meson.c:616原shutdown：只有is_internal_phy非0才执行G12 analog关闭；该全局静态变量在legacy network_interface_setup中没有赋值，仅g12a setup赋值。本机compatible走legacy，因此**不能把DT internal_phy=1与此全局变量混为一谈**，也不能泛称原关机一定关闭analog。
6. 原shutdown只有priv->phydev非空才执行PHY remove；最后stmmac_pltfr_suspend → stmmac_suspend，后者遇!netif_running直接return0。因此正常先close的场景可跳过PHY remove和MAC再次挂起，保留早前PHY WOL状态。原remove若真执行，会打印internal phy shutdown并写PHY0x18 bit0，本轮没有该日志。
7. 0064新增guard却要求priv->phydev/driver存在、netif_running为真，因而先close场景必拒绝。它覆盖的只是关机时网卡仍在运行的另一种状态，不能自动推广为所有关机路径必要修复。

## 本轮现场

pstore内核uptime886.674609：don't power down phy；887.567592：guard rejected；888.076848：Power down。internal phy shutdown/gen_suspend均无。关机前PHY ID01814400、DT internal_phy1/wol1，网口UP、wake enabled/WOLg；当前新boot只读再确认同硬件ID/DT，不能替代上轮最终状态。

ConnMan unit Conflicts shutdown.target、Before shutdown.target，说明用户态服务停止先于最终设备关机；尚无当时调用栈证明具体由ConnMan还是systemd后续netdev清理发起close，不锁定某个用户态调用者。

## 已落实 / 未落实

- 0064拒绝日志补state/cpu/running/phy-present/driver-present/wake/wol/internal_wol/platform callbacks，不输出任意地址、不改guard或关机行为。
- host测试新增legacy is_internal_phy0、netif已停、PHY指针清空的生命周期场景，确认空指针安全与字段可见。4096组合、baseline保持、GNU89/99通过。
- 新诊断尚未ARM构建/部署；实机仍旧版。未再关机、未改持久参数/BL。
- 下一如需要严格确认，只需下一次现有构建带这些字段后取最终guard状态；若仍要零重编观测，可设计现场function trace，但不能用单纯历史日志冒称已读出指针。
- 关机WOL稳定性仍需重复/默认参数N对照和独立固件原因；板级供电轨及功耗不在本轮证据内。
