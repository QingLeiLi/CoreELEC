# E900V21C 启动固件材料

适用对象是已核对的创维 E900V21C，P291、S905L3-B／GXLX2、1 GiB DDR3、8 GB eMMC。以板号、内存与整盘备份身份核对机器。E900 外壳型号相同也可能使用不同主板。

## 本机文件与用途

二进制及设备备份样本存在仓库根目录的 `private-extensions/bootloader-reference/`，已由 Git 忽略。提交仅保存文档、可维护的源码和构建脚本。

| 本机目录或文件 | 来源与用途 |
|---|---|
| `factory-bootloader-offline/` | 2026-05-04 旧盒原厂 eMMC 备份的用户区前 4 MiB 和 boot0／boot1 采样、启动容器与离线分析结果。用于核对原厂来源及与过渡底包的差别。原厂恢复以 `IPTV/backup/1055E4A92BD1（旧）/emmc_image/` 中三份完整备份为准。 |
| `bootloader-offline/` | 早期 build297 研究使用的借用基准，来自曾成功启动的 `E900V22E-YYFROM` 过渡 Android 固件。与当前设备 BL 版本的关系须现场核对。当前 AML 打包仍由 `aml-burn-work/android-base/bootloader.PARTITION` 取配套组件。 |
| `sprdbt_tty.original.ko` | 当时无线模块对照的单独附件，位于 BL 引导范围之外。仅用于该次内核版本的对照，不装入其他构建。 |
| `SHA256SUMS` | 保留的本地分析样本摘要。进入 `private-extensions/bootloader-reference` 后可运行 `shasum -a 256 -c SHA256SUMS` 校验。 |

## 可维护部分与验收边界

- BL2 涉及 DDR 初始化，BL31 涉及固件接口，BL33 是厂商 U-Boot。不同基底的这些组件必须配套；原厂与借用固件有差异。见 [原厂对照](../boards/FACTORY-BOOTLOADER-WAKE-20261201.md)及 [启动链记录](../boards/BOOT-CHAIN-20261203.md)。
- 本项目可维护的 BL30／BL301 唤醒改动保存在 [`wol/`](wol/)；构建入口为 [prepare-wol-firmware.py](../scripts/prepare-wol-firmware.py) 和 [pack-wol-offline.py](../scripts/pack-wol-offline.py)。完整 AML 使用 [受控打包流程](aml/README.md)。离线对照和容器读回只是主机验证，完整线刷、冷启动和实际唤醒仍按对应状态验收。
- 救援先按 [SD 救援说明](../boards/SD-RESCUE-GUIDE.md) 或[同型号恢复与交付](../device-guides/E900V21C-GXLX2/README.md)执行。这个目录的研究样本没有成套线刷包资格，按原厂恢复时使用对应设备的整盘备份。
- 板级配置和后续 DTB 构建以 [唯一维护 DTS](../boards/gxlx2_p291_1g_e900v21c.dts) 和 [DTB 校验约定](../boards/BOARD-SOURCE-POLICY.md) 为准。
