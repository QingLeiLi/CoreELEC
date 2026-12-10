# A10-01 板级 DT、eMMC 和 SD 启动

2026-12-10，仓库基准 `02472a4674`。证据来自归档 DTB、已读回启动环境及不同 boot 的原始记录，本批未重新读取当前盒子。

| 场景 | 配置与已观察结果 |
| --- | --- |
| USB 调试基线 | 板级 DTS 基于 `gxl_p212_1g.dts`，显式使用 E900/2a 身份、旧 GXL 图形匹配、P291 板级供电与 PSCI。默认 DTB 禁用 eMMC C，启用 TF/SD B 和无线 SDIO A。历史 USB 工作镜像可独立启动，`boot=LABEL=COREELEC disk=LABEL=STORAGE` 指向外置文件系统。 |
| 内部 CoreELEC | 同构建 USB DTB 经 `make-emmc-probe-dtb.py` 派生。run47465732933 两份实际 DTB 节点集合相同，只有 eMMC C 的 `status: disabled→okay` 和新增子节点 `save_para=0`。boot 分区裸槽提供 Image、uInitrd、DTB；initramfs 挂载 `CE_E900BOOT/CE_E900DATA`，归档对应 `/dev/bootfiles` 和 `/dev/data`，SYSTEM 从 FLASH 挂载。FAT 的备用内核组不是内部默认 raw boot 入口。 |
| SD 救援 | build295 独立 FAT/ext4 UUID，三个启动文件为同一脚本，镜像从 `mmc 0:1` 读入。历史只插卡 boot `d6222caf` 实测 FLASH/STORAGE 均来自 SD，修正卡上 Kodi 依赖后菜单正常。该卡 DTB 禁用 eMMC，未验证从该卡直接维护内部文件系统。 |
| 再插 TF | 12-04 的 2GB 卡在内部系统识别为 4-bit SD High Speed、49.8 MHz，双分区挂载，两次 16 MiB 直接读与一次 1 MiB fsync/direct 回读通过。该次无 SD 引导，也不能作为后续 BL 的介质优先级证据。 |
| 内部存储实测 | run47465732933 归档启动读到 V3、chip2a、8-bit/49.8 MHz、既有 17 项 MPT rw。更早的 12-04 断电冷启动同样为 DDR52、8 位、1.8 V/49.8 MHz，CRC/I/O 计数为零，两次 32 MiB 直接读约 66 MiB/s，1 MiB 受控写回一致。另一轮真实挂起后保持相同接口及读回。样本覆盖既有镜像，长期稳定性单列。 |

[SD 独立启动](../SD-RESCUE-20261129.md) · [TF 读写](../evidence/todo-onsite-20261204/tf-validation.json) · [eMMC 冷启动](../evidence/todo-onsite-20261204/emmc-cold-result.json) · [eMMC 恢复](../evidence/emmc-v3-resume-20261203/README.md) · [47465732933 部署](../evidence/firmware-47465732933-20261206/README.md)

## 启动合同与剩余边界

- **搜索顺序。** 备份环境的 `bootcmd` 先跑 MMC/SD 的 autoscript，再枚举 USB 0–3，最后走 eMMC 裸槽。启动脚本返回时才继续下一个入口。八组模拟覆盖两种介质可见、SD 文件缺失、SD 脚本返回、USB/eMMC 单独、裸槽 initrd/DTB 读取失败以及 Android `storeboot` 回退。若 `booti` 已交接，后续内核或 SYSTEM 挂载失败不会自动回到这个 U-Boot 分支。已知最早的 SD-only 与后续 eMMC-only 各自有阳性证据，SD/USB 同插和当前引导件的 SD-only 仍待物理对照。用户此前暂缓，保留此状态。
- **eMMC 启用与 MPT。** 专用 compatible 选择 V3 寄存器、IRQ thread 和 set_ios，明确与显示 legacy 策略分开。父/子 50 MHz 同源，厂商子节点保留 8-bit DDR 能力而无 HS200/HS400。raw-ro 先于 MPT；`mpt-ro/rw` 读既有 MPT，验证格式/边界/重叠与重复项，再发布分区，错误分支不进入旧厂商维护。成功后全局 `pt_fmt` 保留，重复进入 controlled-open 会返回 `-EBUSY` 并保持只读，现有测试覆盖该失败策略；当前没有绑卸重入的实机证据。启动配置和 DTB 要成套，不能用只有 `status=okay` 的卡代表受控探测。
- **固件与系统文件独立。** 做过内部配套更新及独立媒体启动，不能把这些记录计为 Windows 完整 AML 烧录验收。归档仍有 USB 早期阶段报错及分区阶段报错。旧版 SD 写盘底稿含已移除的 Kodi 依赖，实体卡修正与原镜像应继续分别标记。恢复优先级依赖 U-Boot 可执行，当前无 SD 对坏 BL 救援的验证。

复跑 `check-emmc-mpt.py`、`check-emmc-v3.py`、`check-emmc-boot-plan.py` 均通过。实际归档外置 DTB 通过当前 validator，内部 DTB 差异按节点比较。下一 A10-02 核 SDIO、UHS 与 Wi-Fi 供电/中断，0067 独立验收。启动证据来源为[实读 ENV](../evidence/boot-chain-20261203/environment-public.json)与[配套 DTB 派生](../evidence/firmware-47465732933-20261206/internal.dtb.json)。
