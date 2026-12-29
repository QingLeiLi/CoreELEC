# E900V21C SD 救援系统：制作、更新与恢复

更新：2026-11-29。本文件是操作手册；当次制作证据见 [SD-RESCUE-20261129.md](SD-RESCUE-20261129.md)。

## 当前可用基准

用户已确认 SD 系统画面正常。独立启动时 boot_id 为 `d6222caf-bab8-4603-a968-e9b2af94d694`，`/flash`、`/storage` 均来自 SD；不依赖 USB 系统分区。

| 项目 | 当前值 |
|---|---|
| 系统 | build295，CoreELEC 21.3 Omega，Linux 4.9.269 |
| SD | 约 2GB，使用前 1536MiB，其余未分配 |
| 引导分区 | FAT32，256MiB，UUID `8A31-70B5` |
| 数据分区 | ext4，1279MiB，UUID `26d3d161-927d-4ad5-afec-a4b70313653e` |
| 网络 | 首轮使用有线 DHCP，当前 SSH 地址 `192.168.31.11` |
| SSH | root，当前初始密码 `coreelec`；独立 SD 有自己的主机密钥 |
| eMMC | 当前 DTB 禁用，尚不能从此卡访问/修复内部存储 |
| 启动优先级 | 只插 SD 已验证；SD、USB 同插的优先级未验证 |

保留厂商 eMMC U-Boot。此卡可启动独立系统；要成为完整 eMMC 修复介质，下一步还需启用并验证 eMMC 访问。U-Boot 损坏或 eMMC 芯片故障不保证能靠 SD 恢复，仍保留晶晨 USB 烧录途径。

## 实际引导与文件对应

```text
厂商 U-Boot（eMMC）
  → SD 上的入口脚本
  → fatload mmc 0:1：内核、initrd、DTB
  → booti
  → 按独立 UUID 挂载 SD 的 FLASH、STORAGE
  → 挂载 SYSTEM → 镜像内 OSD 补偿服务 → Kodi
```

具体由三个入口文件中的哪一个被厂商调用，尚未单独辨别。它们内容相同，不表示依次执行三次。

| FAT 文件 | 内容/约束 |
|---|---|
| `s905_autoscript`、`aml_autoscript`、`cfgload` | 带 U-Boot legacy script 头的入口，不能直接当纯文本编辑 |
| `e900-rescue-Image` | 本机适配后的原始 ARM64 Image，不是 Android boot.img |
| `e900-rescue-uInitrd` | 匹配版本的 CE initramfs，带 legacy initrd 头 |
| `dtb.img` | 本板适配 DTB；当前为50MHz非UHS无线参数、eMMC关闭 |
| `SYSTEM` | 与内核、模块配套的 SquashFS |

加载地址沿用已测布局：Image=`0x11000000`，initrd=`0x15000000`，DTB=`0x18000000`。命令行使用 `boot=UUID=… disk=UUID=…`，并指定 `SYSTEM_IMAGE=SYSTEM BOOT_IMAGE=e900-rescue-Image e900_rescue=sd295`。不要改回 USB 的公共分区标签，否则多介质同插可能挂错系统。

## 制作流程

以下工具是本次 build295 的受限工具，不是任意版本/任意卡的通用安装器。除非已确认目标和备份，不直接运行写卡命令。

1. 从已验证 USB 系统启动，确认 `/flash` 与 `/storage` 都来自 USB。核对 SD 的类型、容量、UUID，备份原文件到 USB；不能按 `mmcblk0` 名字直接判断是 SD，启用 eMMC 后编号可能变化。
2. 将仓库脚本 `e900-port/scripts/prepare-sd-rescue.py` 上传到盒子。它当前固定读取 `/flash/SYSTEM295`、`e900-Image295`、`e900-uInitrd295`、`e900-dtb295`；需要 USB `/storage` 至少3GiB余量。
3. 运行 `python3 /storage/e900-prepare-sd-rescue.py`。在 `/storage/e900-sd-rescue-20261129/` 生成镜像、manifest、入口源文本和 READY。已有目录时工具拒绝覆盖，先检查并另存旧目录；不要无条件删除。
4. 工具只格式化镜像文件的 loop 映射，创建 MBR/FAT/ext4，生成独立 UUID，复制四份匹配 payload。保留 GUI/音频/屏保/IR 偏好；不复制运行中的 Kodi 数据库、Wi-Fi密码、SSH密钥或旧运行时 Kodi 启动依赖。
5. 经用户明确同意覆盖后，使用 `write-sd-rescue.py --authorized-erase-sd`。当前写卡工具只接受本次旧卡：SD、3956736扇区、原 FAT UUID `FAAC-E128`，且 eMMC禁用、根系统来自USB。**已经写成救援卡后不能原样再次运行，也不能删除保护条件强行使用。** 换卡或重制时应重新核对目标并调整经过审查的限定值。
6. 写卡工具卸载 SD、写1536MiB、fsync/刷新块缓存、全量读回 SHA256 比较，再重新读取分区表。检查 WRITTEN.json 与两个 UUID。旧卡文件备份保留在 USB。
7. 安全关机、断电，拔 USB，保留 SD/网线/HDMI，上电。检查命令行和挂载来源，再确认菜单；不能热拔正在运行的 USB 系统。

本次原文件备份：USB `/storage/e900-sd-backup-20261129/sd-files.tar`，193159168字节。这是文件级备份，不能恢复原分区表。

## 当前副本之间的重要区别

- **实体 SD**：已修正 Kodi 冗余依赖，用户确认界面正常，是当前实测可用副本。
- **仓库制作脚本**：已移除旧依赖复制，入口命令行末尾保留空格，避免追加参数与 `loglevel=4` 粘连。
- **USB 上最初的 `.img`**：仍含旧依赖，尚未同步修正，**不要直接重刷或分发为最终可用镜像**。应先从已修正实体卡制作新归档，或用新版工具重新生成并启动验收。
- 当前实体 SD 的旧入口仍有 `loglevel=4systemd.show_status=auto` 粘连；本次可启动，但后续整理镜像时应由新版脚本重新封装入口，保留原 UUID。不是用文本编辑器直接改 autoscript。

此次停 logo 的原因是旧 drop-in：

```text
/storage/.config/system.d/kodi.service.d/30-e900-osd-rdma.conf
  Requires=e900-osd-rdma-boot.service（未复制）
```

已将它移至 `/storage/e900-sd-rescue-fix/30-e900-osd-rdma.conf.disabled`。SYSTEM 自带 `e900-osd-rdma-image.service` 及其 Kodi 依赖，已经足够；不要恢复旧 drop-in。修正后 daemon-reload/start kodi，菜单确认正常。未来制作不再带入此文件。

## 更新救援系统：保留稳定副本，离线替换

用户授权重启后，boot `2ec21c4b` 经 SD 主机密钥验证上线。发行版本 `20261229044407`，启动参数使用原 SD 的两个 UUID，`/flash=/dev/mmcblk0p1`、`/storage=/dev/mmcblk0p2`，Kodi 为 active。SD 的编号因 eMMC 禁用而变化。原始读回在 `e900-port/local/cloud-artifacts/52440686862/sd-boot-confirmation.txt`，菜单画面待确认。

2026-12-29 按用户授权从 eMMC boot `0fe19948` 更新实体 SD。核对 `/flash=/dev/bootfiles`、`/storage=/dev/data` 及 SD 两分区 UUID，取 Actions `52440686862`（`5a29538b72`，`20261229044407`）镜像的 Image、uInitrd、SYSTEM、DTB，校验归档内的镜像 SHA-256 和四个 FAT 文件摘要。新版 DTB 的 eMMC 节点已为 disabled。离线替换四个文件后重新只读挂载，四个文件与构建清单一致，三个 SD 启动脚本摘要与写入前一致。FAT 预计仍余约 52 MiB，原系统四文件保存在 SD 数据分区 `e900-update-52440686862/previous/`。设备本轮仍从 eMMC 运行，SD 新版启动待验。原始结果在 `e900-port/local/cloud-artifacts/52440686862/sd-update-run.jwPbnQ`。

救援卡不必随每次实验更新。只有新版本已经在 USB 验证、确有必要更新救援能力时才更新；暂不走 Kodi 自动更新或官方通用镜像升级，以免替换本机定制内核/DTB。

推荐离线更新：关机、取出 SD，先从 USB 启动，再插 SD。不要在 SD 自己运行时覆盖其 SYSTEM。

1. 识别 SD：用 `blkid` 与 sysfs 的 `device/type` 确认卡；记录两个 UUID及挂载点。eMMC启用后，设备名可能变化。
2. 在 USB 上备份整卡，或至少备份 FAT 全部文件、数据分区及分区表。整卡镜像会包含账号/SSH私钥等私人内容，私下保存。
3. 准备同一构建的 **Image + uInitrd + SYSTEM + 板 DTB**，且已在本机 USB 启动通过。不要混用新内核与旧SYSTEM里的模块；不能拿Android kernel.img替代原始Image。
4. 更新时仍使用上表的四个固定目标文件名。保持 SD 分区/UUID不变，保留 SD 的三个入口；不要复制 USB autoscript，因为其接口、文件名和 UUID 不同。
5. FAT目前仅余约57MiB，放不下另一整套系统。把旧文件完整备份到 **USB** 后，才离线逐个替换；此过程中不重启。复制中断时继续在 USB 下修复，不能半套启动。
6. 如果只是四个payload更新且名称/加载布局不变，无需更换入口。如果修改文件名、UUID、内存地址或启动参数，必须重新封装三个入口并检查 CRC。用制作脚本的 `uimage()` 封装函数或 `mkimage -A arm -O linux -T script -C none -n 'E900 SD rescue' -d sd-boot.cmd autoscript`；三个入口写同一生成物。不得照抄另一次生成的UUID。
7. sync、卸载 SD，再重新只读挂载，核对四个文件摘要与对应构建清单，确认启动入口选中它们。完整归档应在卸载状态制作，不对活跃文件系统打“稳定镜像”。
8. 关机，拔 USB，只留 SD启动，核对新内核、挂载 UUID、SSH、菜单。需要用户观察时先取得回复；不能只因 ping 通就宣布更新通过。

只更新数据/配置时也要备份。跨 Kodi 版本不要盲目复制完整 userdata；救援卡保持精简更容易维护。

## 验收与回退

SSH 后只读核对：

```sh
cat /proc/cmdline
mount | grep -E '/flash |/storage '
blkid
systemctl --no-pager status kodi e900-osd-rdma-image
```

应同时满足：`e900_rescue=sd295`（以后版本可改标记）、FLASH/STORAGE都是SD的UUID、Kodi运行、用户确认菜单。实际播放和eMMC维修能力需另外验证。

失败时安全关机/断电，**取出SD**，插回已验证USB启动；离线挂载SD并恢复旧payload/配置。尚未验证SD/USB优先级，不靠“USB插上就一定覆盖SD”来回退。卡住logo但SSH可达，先查挂载与systemd依赖，不反复改显示寄存器。

下一项是SD/USB同插优先级，再是SD下eMMC只读识别与备份。尚未实施eMMC安装，不运行`ceemmc -x`或整盘dd到eMMC。
