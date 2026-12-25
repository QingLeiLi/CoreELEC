# 本地构建产物保留说明

`cloud-artifacts/<run>/` 存放 GitHub Actions 下载件、解包后的 USB 镜像与构建元数据。过去也在这些目录内放过部署临时文件和实机采集。新的原始实验采集完成结论后可清理。需要重跑旧构建时按记录的提交和选项重建，GitHub 的原始 artifact 有保留时限。

## 2026-12-25 清理基准

| 本地保留 | 用途 |
|---|---|
| `49114068739` | 当前无参数 AML 脚本能找到的最新完整、已解包 `decoder / image` 输入，同时保留现有成套回退文件。 |
| `50529545185` | 最新已记录的 USB 实机基准，留待 Jellyfin、IPTV 和 HDMI 对照。此目录现有布局用于现场验证，若要给 AML 脚本用，须把完整 Actions 包解压成规定的 `unpacked/export/decoder` 布局。 |
| `50504106642/bl33-8bit-trial/` | 尚待实机验证的 HDMI 接管单变量脚本、原件和摘要。该 run 其余产物可由源码重建。 |

进入正常流程的镜像按 [AML 打包](../firmware/aml/README.md) 和 [USB 部署](ARTIFACTS-AND-MANUAL-USB-DEPLOY.md) 保存。原厂 eMMC 备份、成功 Android 恢复底包、当前打包工具及 CI 使用的检验夹具按各自入口管理。

## 只保留文档的历史试验

- 早期 USB 启动与黑屏实验的构建和结论可从 [Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md) 回查。
- `48918901401`、`49074745883` 等 DI 试验保留源码对照和采样结论。直织能出运动彩条。单独增加 hold 行未恢复多场输出，mode 2 的对照恢复了多场彩条和 CCTV-1 高清播放。停播紫闪有闪现记录，固定模式下仍可能短闪，无法单独归因于刷新率切换。见 [DI 白盒](DI-FACTORY-WHITEBOX-20261213.md)。
- `50193322269` 和 `50504106642` 的 IPTV 起播与色深对照已收敛到当前待办。零 UDP 溢出的对照仍有探测耗时，关键帧对齐有独立收益。1080p50 的 HDMI 接管曾因 BL33 8 位与 Linux 目标 12 位不匹配而重配。见 [当前状态](VD1-VPP-CONVERGENCE.md) 和 [引导链](BOOT-CHAIN-20261203.md)。
- 被清理的旧云端实验目录及两批待清理材料的项目名、数量和大小记录在本地文件索引关联的清理清单。历史文档中的原始文件路径属于当时的取证记录。

## AML 工作目录精简

`aml-burn-work` 长期保留 `android-base/` 和 `tools/`。原厂整盘备份、成功 Android 底包原镜像和独立输出的线刷包在工作目录之外。已有 `inputs-*` 缓存可以从配套构建重提取，`candidate-*`、`integration-*` 和组件测试目录均为工作副本。2026-12-25 已从 run `49114068739` 重新提取 4 个输入并对齐所有摘要，5 份整合目录中的 AML 镜像也与独立输出逐字节一致。

历史 AML 测试结论保留在[打包说明](../firmware/aml/README.md)与[线刷验收说明](../firmware/aml/线刷测试说明.md)。安卓容器往返读回已验证。早期线刷日志出现过 env 分区初始化错误，后续修正 env 布局与烧录结束后的覆盖行为，并保留 USB 加载器原 LZ4C 封装。离线校验与完整 Windows 线刷验收是不同阶段。

## 安卓候选固件

早期候选固件目录已清理。V21D ATV9 与 CM211 系列包仅用于对照，包完整性和同系列 DTB 无法证明本板 DDR 初始化或烧录兼容。相关分析仍在本地 `research/`。成功线刷并启动的 `E900V22E-YYFROM.img` 及其 `.tar.xz` 与交付归档副本逐字节一致，恢复文件入口已更新到[材料索引](../device-guides/E900V21C-GXLX2/06-材料索引.md)。

## build297、IPTV 与私有预设

build297 的七个配套运行文件和三组已归档恢复材料已核对。`archive-delivery.py` 从既有交付快照读取它们，旧试验镜像和重复中间件已删除。剩余唯一的原厂 BL 对照、关机唤醒试验与回退数据放在本地私有归档。

本地 Sniffer 抓包副本与 `~/Downloads/iptv.pcapng` 逐字节一致，旧 IPTV 静态导出可用[导出工具](../tools/iptv-kodi-bridge/README.md)重建。飞牛部署使用 Compose 配置和自己的数据目录。旧私有设备镜像可用保留的 `private-extensions/radio-preset.tar.gz` 和对应构建重新生成。

## 早期本地移植目录

`coreelec-port` 是正式迁入 `github-CoreELEC/e900-port` 前的本地工作区，包含旧 Docker／云构建配置、USB 探针、早期显示实验记录和上游参考树。早期结果确认了从外置 USB 启动 Linux 4.9、GXLX2 CPU 识别及媒体路径进展。早期阶段的离屏 Kodi 和解码器状态只覆盖当时验证范围。历次记录见 [Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md)，现行补丁、构建与实机基准统一从[项目入口](../README.md)查阅。旧目录已移除；需要上游临时树时，按[本地参考树重建](CACHE-RECOVERY.md#在本机重建参考树)操作。

早期 `coreelec-audit` 已清理。USB 对照、原厂遥控、显示链路、启动器和本地夹具入口已集中在[审查结论与复核方法](AUDIT-SUMMARY.md)。

## 历史实验归档精简

旧 USB 二分探针、临时内核与画面对照、离线插件包和早期皮肤的生成产物已清理。历史目录保留小型配置、来源、诊断记录与本机回退材料。启动和显示试验的最终结论见[早期审查纪要](AUDIT-SUMMARY.md)、[Git 历史索引](VD1-VPP-CONVERGENCE-HISTORY.md)和[当前状态](VD1-VPP-CONVERGENCE.md)。

恢复 U 盘格式化前的备份已单独精简。保留 FAT 启动分区、Kodi／系统配置、SD 卡文件备份与原成功的救援镜像。仅剔除了 33 个旧构建和失败的试验产物。全部 2,430 个保留条目已验证归档元数据，普通文件的 SHA-256 一致。精简包仍保存在本地私有归档。

旧 CoreELEC 685 回退包和实验期本机 eMMC／ENV 中间态已删除。恢复路线使用原厂整盘与 boot0／boot1 备份，再部署新版 CoreELEC；既有试验结论和私有设置另存。
