# E900V21C AML 线刷包维护手册

适用板为创维 E900V21C、P291、S905L3-B／GXLX2、1 GiB 内存，eMMC 用户区固定容量为 7,818,182,656 字节。核对板号、内存和容量后再选包。同型号外壳可能有其他主板。布局和摘要以[型号清单](E900V21C-GXLX2.json)为准。

本手册覆盖从已下载的 CoreELEC 构建生成晶晨 AML `.img`。打包在电脑上离线进行。盒子现状、主机验证和现场验收分别见[当前状态](../../boards/VD1-VPP-CONVERGENCE.md)和[线刷测试说明](线刷测试说明.md)。目前生成的 AML 仍是测试候选。USB 实机运行、本机 eMMC 内部启动、AML 离线读回与 Windows 完整线刷是四项独立验收。

## 目录与输入

以下命令从 `github-CoreELEC` 仓库根目录运行。E900 源码和本机材料都从 `e900-port/` 进入。

| 位置 | 来源和作用 |
|---|---|
| 仓库根目录 | 当前维护仓库。CoreELEC、Linux 和媒体模块基线见 [pins.json](../../pins.json)，修改从仓库补丁和 DTS 进入。 |
| `e900-port/local/cloud-artifacts/<run>/unpacked/export/decoder/` | [GitHub Actions](../../CLOUD.md) 的 `profile=decoder`、`target=image` 产物。同一 run 保留 `build-metadata.json`、`target/` 中的 `.img.gz` 和伴随元数据。 |
| `e900-port/aml-burn-work/android-base/` | 本机成功线刷并启动的 `E900V22E-YYFROM.img` 解包结果。原 `.img` 及 `android_tv_e900v22e_e900v22d_s905l3b.tar.xz` 存在 `e900-port/local/E900V21C-交付归档/` 的 `04-已用工具和底包/`。 |
| `e900-port/aml-burn-work/tools/`、`e900-port/local/tools/aml-native/`、`e900-port/local/tools/aml-python/` | 打包器和 FAT 工具来源、本机工具副本、Python 环境。见[工具与重建](WORKSPACE-TOOLS.md)。 |
| `e900-port/private-extensions/` | 可选本机 Wi-Fi 和蓝牙预设及其私有成品。整个目录受 Git 忽略。 |
| 外层 `IPTV/backup/` | 原厂旧盒整盘、`boot0` 和 `boot1` 单独备份，只用于恢复或原厂比对。当前生成流程使用过渡底包和固定型号清单，可以离线打包。 |

## 从云端构建出一份候选

1. 下载同一 run 的 `e900-decoder-image-<run>` 压缩件，核对 Actions 的源码提交。在新目录解包，保留 ZIP 内部结构。

   ```sh
   run=50529545185
   artifact_zip="e900-port/local/cloud-artifacts/$run/e900-decoder-image-$run.zip"
   unpack_dir="e900-port/local/cloud-artifacts/$run/unpacked"
   mkdir "$unpack_dir" && unzip -q "$artifact_zip" -d "$unpack_dir"
   test -f "$unpack_dir/export/decoder/build-metadata.json"
   ```

   `run` 和文件名按所选构建修改。已有完整 `unpacked/` 可直接复用。若已有残缺目录，先移到其他位置再解包。只把镜像放在 `e900-port/local/cloud-artifacts/<run>/` 不会被自动入口发现。

2. 从外层运行打包。建议使用已准备好的 Python 环境和至少 10 GiB 可用空间；程序的最低检查是 3 GiB，两者分别是操作余量和程序门槛。

   ```sh
   e900-port/local/tools/aml-python/bin/python e900-port/scripts/build-aml-image.py
   ```

   无参数模式选择本机 run 编号最大的完整可读产物。要求 `last_action=image`、`last_action_exit_code=0`、`usb_image_prepared=true`，还会核对元数据中的 run 和镜像内容。终端先打印选中的 run 和构建提交。不要用尚未解包的新任务覆盖对实际选中 run 的判断。

3. 查看打包输出目录。通用成品由脚本复制到 `~/Downloads/E900V21C-CoreELEC-AML-<run>-<时间>/`。检测到私有预设时输出到 `e900-port/private-extensions/aml-output/…-PRIVATE/`。每份成品保留 `先读说明.md`、`build-manifest.json`、`delivery-manifest.json`、AML 镜像、配套 Windows 工具与安卓恢复底包。

   ```sh
   cd "$OUTPUT_DIR"
   shasum -a 256 -c SHA256SUMS
   ```

`source.commit` 是系统构建提交，随包 `CoreELEC-source-*.tar.gz` 归档该提交。若本地仓库缺少该提交，打包会提前停止。`packager_commit` 单独记录本地打包时的 `HEAD`。打包前提交打包器改动，便于按清单复核或重建。

## 工作目录与生成流程

```mermaid
flowchart LR
    A[Actions USB TEST 与元数据] --> B[提取同次 Image uInitrd DTB SYSTEM]
    B --> D[生成 raw boot FAT ext4]
    C[固定 Android 底包与型号清单] --> E[烧录器组件和持久启动组件]
    E --> F[AML 容器]
    D --> F
    F --> G[本机容器校验和逐组件读回]
    G --> H[测试包与摘要清单]
```

- `e900-port/aml-burn-work/inputs-<run>/` 缓存从 USB 镜像 FAT 分区提取的 `e900-Image`、`e900-uInitrd`、`dtb.img` 与 `SYSTEM`。`inputs.json` 绑定四文件、run、提交和 USB 哈希，重复打包时复用同一组。缓存对不上时可先移开整个对应目录，再从原 run 重提取。
- `integration-<run>-<时间>/` 是每次的工作目录。`aml/components/` 是封装输入，`aml/readback/` 是封装读回。`aml/tools.log` 查外部工具报错，`aml/manifest.json` 记录工具和原始输入摘要。成品在末尾复制出去。尚未完成的目录不能充当验证成功的交付包。
- 两种打包入口都复制固定底包中的 DDR、USB U-Boot、持久启动容器、烧录 DTB、平台配置、logo 与 recovery 源组件，再按本项目规则派生。Android 的原 boot、system 和 `keys.conf` 不写入新 AML。输出里的独立安卓恢复压缩包保留原包内容和说明，按恢复材料管理。

## 两条引导路径和分区原理

**Windows 烧录阶段**由晶晨 ROM 接收 `DDR.USB` 和临时 `UBOOT.USB`。随后临时烧录器使用 `meson1.dtb` 的烧录分区描述来写入组件。打包器从固定底包提取 P291 的烧录 DTB，补充 `env` 分区声明，并保持临时 USB 加载器的 LZ4C 封装。烧录完成时使用该包的环境设置。此路径与写入 eMMC 后正常开机使用的持久 BL33 分开。[派生入口](../../scripts/prepare-aml-burner.py)记录每次输出的摘要。

**正常开机阶段**由持久引导组件进入 U-Boot。新环境按 SD、USB、内部 eMMC 的次序试启动。内部路径从 `boot` 分区按偏移加载内核、initramfs 和板级 DTB，再调用 `booti`。内部路径失败时恢复原 bootargs，随后交回原 `storeboot`。Linux 的 initramfs 接着通过卷标找到系统和数据。

| 组件 | 格式及用途 |
|---|---|
| `boot.PARTITION` | 32 MiB raw。按 4 KiB 对齐放入 Image、uInitrd、Linux 板级 DTB，分别装载到 `0x11000000`、`0x15000000`、`0x18000000`。偏移由实际输入生成并记录。 |
| `bootfiles.PARTITION` | 512 MiB FAT，标记 `CE_E900BOOT`，包含 SYSTEM、引导文件副本和 `post-sysroot.sh`。 |
| `data.PARTITION` | 约 4.31 GiB ext4，标记 `CE_E900DATA`。使用 BSP 4.9 兼容特性，生成空白用户区。有私有预设时只注入它规定的配置。 |
| `env.PARTITION` | 8 MiB，其中 64 KiB 是带 CRC32 的 U-Boot 环境记录，其余填 `0xff`。从固定 BL33 的通用默认项派生，过滤串号、MAC 等设备类字段。 |
| `bootloader.PARTITION` | 持久 BL。无参数模式加入关机 WOL 候选，保留配套基底；内核开关默认关闭。BL 材料来源见 [启动固件说明](../BL-REFERENCE.md)。 |
| `logo.PARTITION` | 保留原资源布局，用仓库开机图替换 `bootup`、`bootup_1080`、`bootup_720`，环境与 Linux 启动参数都设为 1080p50。播放时刷新率由同次 Kodi 构建管理。 |

`bootfiles` 和 `data` 用 Android sparse 容器封装，零块用 FILL(0) 表示，不能把 sparse 组件当 raw 直写。内核用受控 MPT 模式识别 17 个分区，内部命令行启用 `e900_emmc_mpt=rw`。烧录 DTB 与 Linux 运行板级 DTB 各有用途；运行 DTB 从 USB 版的 eMMC-disabled 基准派生。如果输入具备原厂 V3 合约，派生保留 `50 MHz / 8-bit DDR`；旧基准走兼容派生。实际取值看本次 `dtb_derivation`。[现用 DTS](../../boards/gxlx2_p291_1g_e900v21c.dts)是维护入口。

内部启动依赖 raw `boot` 和 FAT 副本同步，`post-sysroot.sh` 在内部模式禁用上游通用 OTA。`install-internal-emmc.py` 是独立开发工具，默认只读，见[内部安装与回退](../../boards/AML-INTERNAL-INSTALL-PLAN.md)。

## 一次性启动选择

包含新版引导环境且当前 Linux 已识别内部 ENV 时，可用 `sh /usr/lib/e900-boot/e900-boot-next.sh emmc` 设置下一次优先从 eMMC 启动。也可指定 `usb`、`sd` 或用 `default` 清除请求。命令只设置下一次选择，重启仍由用户发起。

引导器先保存已清除的参数，再按本次请求试启动。无请求或保存失败时走 SD、USB、eMMC 默认顺序。目标在 U-Boot 阶段返回时继续试其他介质。当前救援 SD 的设备树隐藏内部 ENV，因此不能从该环境设置。主机已验证设置和消费流程，实际引导与跨介质设置仍待验收。

## 私有预设

默认查找 `e900-port/private-extensions/radio-preset.tar.gz`。存在时自动注入私有 Wi-Fi 和蓝牙配置；也可用 `--private-radio PATH` 显式指定。构建通用包时，确保默认位置没有预设并且未传入 `--private-radio`。脚本对公开 GitHub Actions 仓库拒绝私有打包。私有 AML、其工作目录与预设可能包含设备凭据，按私有数据保管。通用包中另附的安卓恢复原包可能包含原 license，同型号交付时也要检查分发范围。

## 验证和使用边界

1. **主机校验**确认输入哈希、分区合约、FAT 文件读回、sparse 往返、ext4 签名与卷标，以及最终 AML 组件哈希。UUID、FAT 序号与时间可变，重复生成包未必字节相同。验收以本次清单为准。
2. **烧录验收**按 [Windows 线刷测试说明](线刷测试说明.md)，保留测试日志。出现 DDR、设备识别或 env 分区错误时先定位阶段。不要靠强制擦除或导入来源不明的 key 文件试错。
3. **实机验收**检查一次无外置介质冷启动、MPT 几何、系统与数据挂载、SD／USB 救援，以及播放、网络、遥控；关机 WOL 独立验证。发布前补过渡底包救援和另一台同板机器验收。

工具还原、底包重解和命令级故障排查见[工具与重建](WORKSPACE-TOOLS.md)。
