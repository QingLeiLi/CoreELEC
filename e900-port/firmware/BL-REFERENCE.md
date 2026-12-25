# E900V21C 启动固件材料

适用对象是已核对的创维 E900V21C，P291、S905L3-B／GXLX2、1 GiB DDR3、8 GB eMMC。以板号、内存与整盘备份身份核对机器。E900 外壳型号相同也可能使用不同主板。

## 文件与来源

Git 中的 [`bl-reference/`](bl-reference/) 保留两个互相独立的 BL 参考集。[逐文件来源清单](bl-reference/manifest.json)记录原始来源、用途、大小和 SHA-256。进入该目录后运行 `shasum -a 256 -c SHA256SUMS` 即可校验。

| 目录 | 来源与用途 |
|---|---|
| `bl-reference/factory/` | 2026-05-04 旧盒原厂 eMMC 用户区备份中提取的启动容器与组件，供原厂对照。完整备份位于本机 `IPTV/backup/1055E4A92BD1（旧）/emmc_image/`。 |
| `bl-reference/borrowed/` | 成功启动的 `E900V22E-YYFROM` 过渡 Android 固件，源归档为 `android_tv_e900v22e_e900v22d_s905l3b.tar.xz`。其中 `bootloader.PARTITION` 与当前本地 AML 打包使用的底包组件一致。 |
| `e900-port/private-extensions/bootloader-reference/` | 本机设备分区采样、完整提取过程记录和 `sprdbt_tty.original.ko` 无线对照附件。这里仍由 Git 忽略，与设备预设同属本机资料。 |

两个参考集用于比对来源和行为。实际 AML 打包仍按配套底包和构建产物选择组件；对照样本不能替代对应设备的完整恢复备份。

## 可维护部分与验收边界

- BL2 涉及 DDR 初始化，BL31 涉及固件接口，BL33 是厂商 U-Boot。不同基底的这些组件必须配套；原厂与借用固件有差异。见 [原厂对照](../boards/FACTORY-BOOTLOADER-WAKE-20261201.md)及 [启动链记录](../boards/BOOT-CHAIN-20261203.md)。
- 本项目可维护的 BL30／BL301 唤醒改动保存在 [`wol/`](wol/)；构建入口为 [prepare-wol-firmware.py](../scripts/prepare-wol-firmware.py) 和 [pack-wol-offline.py](../scripts/pack-wol-offline.py)。完整 AML 使用 [受控打包流程](aml/README.md)。离线对照和容器读回只是主机验证，完整线刷、冷启动和实际唤醒仍按对应状态验收。
- 救援先按 [SD 救援说明](../boards/SD-RESCUE-GUIDE.md) 或[同型号恢复与交付](../device-guides/E900V21C-GXLX2/README.md)执行。这个目录的研究样本没有成套线刷包资格，按原厂恢复时使用对应设备的整盘备份。
- 板级配置和后续 DTB 构建以 [唯一维护 DTS](../boards/gxlx2_p291_1g_e900v21c.dts) 和 [DTB 校验约定](../boards/BOARD-SOURCE-POLICY.md) 为准。
