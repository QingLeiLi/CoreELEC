# AML完整候选：当前构建结果与复现入口

2026-12-02。这里属于开发/发布维护流程，新用户仅取得已验源码＋完整AML＋简短线刷说明。完整AML尚未实际线刷验收，不把候选当正式发布。

## 已完成

- 68570169 / Actions46845869682成套Image/uInitrd/SYSTEM/板级DT，0059已ARM构建、真实MPT只读枚举17项通过。
- 固化型号E900V21C-GXLX2-P291-1G/1GB/7818182656字节及固定底包摘要。正常打包无需私有eMMC备份。
- raw boot＋干净公开ENV＋FAT/SYSTEM＋空ext4 storage完整候选v4生成，真实pack/check/unpack逐组件比对一致；零块显式FILL(0)，无DONT_CARE。
- 用户授权后仅boot/bootfiles/data共5196742656字节完整写入及读回；BL/MPT/ENV保持原样。
- 1fc63a45实际eMMC内核、FAT/SYSTEM和ext4/storage首启，根盘/数据读写及Kodi/BT/ConnMan active有证据。

持久ENV已改（仅一个函数，其他每个变量不变），USB脚本缺席的软引导已通过；物理无USB冷启动仍未验证。屏幕/播放未在新内部系统验收；Windows真正线刷、烧后MPT和救援仍未验。

## 正确复现入口

使用[AML维护者构建说明](../../../firmware/aml/README.md)。顺序是extract-aml-inputs.py从同一次成功USB产物取四文件，extract-aml-uboot.py从固定通用BL提取默认环境，再由build-aml-image.py生成完整组件及AML。

prepare-aml-workspace.py只作为旧Android容器研究/输入暂存工具；不能继续把其NOT-FLASHABLE输出当最新完整CE生成流程。不能给297旧内核配0059 MPT DT。

## 组件设计

| 条目 | 当前方案 |
| --- | --- |
| DDR.USB / UBOOT.USB | 固定已工作的Android底包，摘要钉住 |
| bootloader | 保留匹配DDR/BL2/31/33；WOL前缀只能选确切审阅版本，最终支持级别仍需验收 |
| meson1.dtb | 原13板多DT容器，目标gxlx2_p291_1g的14项声明尺寸已核对；不能以USB运行DT替代 |
| boot | 32MiB raw Image/uInitrd/内部DT槽，store read按字节偏移到既有RAM后booti；容量余520192字节 |
| bootfiles | 512MiB FAT，CE_E900BOOT，SYSTEM及配套文件/钩子 |
| data | 4626317312字节新ext4，CE_E900DATA，root:root，不克隆用户/storage |
| ENV（整机包） | 固定公开BL33默认项＋SD/USB/内部选择，不携带设备身份；待真实线刷验收 |
| ENV（本开发机后续独立引导） | 只修改现有start_emmc_autoscript，保留其余每个现有值；私有记录不分发，本机最小ENV已授权、写入和软件引导验证通过 |
| recovery/logo/platform | 固定底包组件，保持明确来源 |
| Android system、keys.conf、license | 不混入新包；不复制开发机MAC/密钥/账号 |

上游通用OTA已禁用，避免只更新FAT副本而遗漏raw boot。安全配套更新流程尚未交付，不能宣称自动OTA支持。

## 仍需验收

持久ENV独立引导→无USB/SD启动、冷/热启动及救援→Windows无key导入/实际FILL sparse烧写→烧后MPT尺寸/内部启动→功能矩阵与另一同型板复现。逐项取得证据后才发布正式包，不把离线成功或USB触发首启替代线刷完成。

[候选构造证据](../../../boards/evidence/aml-candidate-20261202/README.md) / [授权写入及内部首启](../../../boards/evidence/emmc-internal-install-20261202/README.md) / [分阶段写入与回退](../../../boards/AML-INTERNAL-INSTALL-PLAN.md)。

[ENV验收及当前USB内部优先桥接](../../../boards/evidence/emmc-env-phase2-20261202/README.md)：本机私有最小改动ENV不能作为公共记录分发，公共默认ENV的完整AML仍须线刷验收。

## 新eMMC保守频率策略（2026-12-03后）

新源码DTS单宏E900_EMMC_MAX_HZ设25MHz；内部DTB转换工具从编译产物读取父子一致cap，AML构建沿用该helper，metadata记录frequency=25000000/frequency_source=compiled-board-parent-and-vendor。不要再手填50MHz覆盖新DTB，不只改generic parent而漏vendor child。三种派生/真实DTB负例在ARM长编译前检查。

旧685产物仍带原200/100MHz继承对，转换器为其保留显式历史50MHz兼容，不会自动变新策略；本目录v4旧AML候选不因源码改动变成已验证25MHz包。必须以新commit成功image为输入重建。热态25MHz读写无新CRC、50MHz复现失败已有对照，但新25MHz冷启动/PM/完整线刷尚待，不能先标最终交付。
