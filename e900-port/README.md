# 创维 E900V21C CoreELEC 适配

适用于已核对的 P291 主板，S905L3-B / GXLX2、1 GB DDR3L、8 GB eMMC。相同外壳型号可能使用不同主板。项目基于 CoreELEC 21.3 NG、Linux 4.9 和 CoreELEC 的 Kodi 21.3 分叉。

| 要做什么 | 入口 |
|---|---|
| 看现在可用到什么程度 | [验证状态与证据](boards/VD1-VPP-CONVERGENCE.md) |
| 找下一轮该做的事 | [TODO](boards/TODO.md) |
| 构建 USB 固件 | [GitHub Actions 构建](CLOUD.md) |
| 写新 U 盘或更新现有 U 盘 | [手动部署与回退](boards/ARTIFACTS-AND-MANUAL-USB-DEPLOY.md) |
| 制作 AML、准备同型号交付 | [交付入口](device-guides/E900V21C-GXLX2/README.md) · [AML 打包](firmware/aml/README.md) |
| 查看源码、硬件链路和诊断 | [源码基线](BASELINE-AND-PLAYBACK.md) · [板级资料](boards/README.md) · [诊断工具](boards/DEBUG-FOUNDATION.md) |

日常开发用 `decoder / image` 生成 E900 USB 测试镜像。使用 USB 优先引导保留回退能力。正式 AML 包仍需用对应 Windows 工具完成线刷、纯 eMMC 冷启动、回归及救援验收。

## Kodi 大字桌面

全新配置默认用 E900 大字桌面，并沿用 IPTV 自动播放设置。升级保留用户当前皮肤和既有配置。已有盒子可以在「设置 → 界面 → 皮肤」选择「E900 大字桌面」。

极简首页默认落在「看电视」，同时显示 JellyCon 最近添加的最多 12 个电影或剧集。「全部影片」进入 JellyCon。「完整模式」和「极简模式」在同一皮肤内切换，使用既有 JellyCon 服务器和账户配置。双向切换及重启后记忆的实机验收见 [TODO](boards/TODO.md)。

## 本地构建

准备 Docker 的 Linux 容器环境，从本目录执行以下命令。构建脚本会按 [pins.json](pins.json) 使用独立源码、编译产物和下载缓存。

```sh
bash scripts/docker.sh build-env
bash scripts/docker.sh image decoder
bash scripts/docker.sh export decoder
```

旧测试轮次和已退役的单轮文档可从 [Git 历史索引](boards/VD1-VPP-CONVERGENCE-HISTORY.md) 取回。

## 提交前补丁门控

从仓库根目录执行。需要 Python 3、Git、GNU GCC 和 `dtc`。Actions 用 GCC 12。若本机 GCC 不在默认路径，可将 `E900_TEST_CC` 设为编译器的绝对路径，或提供可执行的 `e900-port/local/test-patches/cc`。

```sh
bash e900-port/scripts/test-patches.sh --prepare
bash e900-port/scripts/test-patches.sh --install-hook
bash e900-port/scripts/test-patches.sh
```

准备步骤缓存校验过的测试夹具和固定 CoreELEC 源码。已有缓存可用 `E900_AUDIT_ROOT` 和 `E900_CE_REFERENCE` 指定。安装后 Git 钩子用暂存区快照执行与 Actions 相同的检查，任一失败即阻止提交。已有自定义钩子的检出可把 `e900-port/hooks/pre-commit` 接入原钩子。

## 工作区布局

E900 适配源码、文档、测试和配置统一维护在本目录。`aml-burn-work/` 放 AML 打包入口和本机工作数据；`local/` 放已下载的 Actions 产物、工具及交付快照；`private-extensions/` 放设备私有预设。Git 追踪源码、文档和 AML 资源清单，忽略本机工具、生成镜像及私有数据。

`.github/workflows/e900-coreelec.yml` 由 GitHub 从仓库根发现，根 `AGENTS.md` 提供仓库级操作约定。红外键表和映射从 `config/` 由 E900 构建注入镜像。原厂设备备份和独立的家庭媒体项目仍在原工作区。
