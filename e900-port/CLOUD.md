# E900 GitHub Actions 构建

在 fork 的 Actions 中选择 [E900 CoreELEC experimental build](../.github/workflows/e900-coreelec.yml) 和要构建的分支。工作流手动触发，从 [pins.json](pins.json) 下载固定基线并应用本项目补丁。日常完整 USB 构建用以下设置。

| 选项 | 值 |
|---|---|
| profile | decoder |
| target | image |
| source_trace | false。仅做 Linux 早启动诊断时开启。 |
| vdin_capture | 需要 VDIN 像素回采时开启，常规播放与 HDMI、Kodi、缓冲复测可关闭。开启只将能力编入镜像，实际回采需在运行时启用。 |

`linux` 和 `media` 只生成对应编译产物，`baseline`、`identify`、`hdmi` 用于隔离构建问题。

## 下载与部署

下载 `e900-decoder-image-<run_id>` artifact。在 `export/decoder` 找 `build-metadata.json`，确认 `last_action=image`、`last_action_exit_code=0`、`usb_image_prepared=true`。写 U 盘使用 `target/*-E900V21C-USB-TEST.img.gz` 和同名摘要。各文件从同一构建取出，更新和回退步骤见 [USB 部署](boards/ARTIFACTS-AND-MANUAL-USB-DEPLOY.md)。AML 另按 [打包流程](firmware/aml/README.md) 生成。

## 增量缓存

工作流分开保存源码下载、编译状态、ccache 和依赖 deb。复用受宿主系统、架构、工具版本、固定基线、profile 和绝对构建路径约束。相同 profile 的 linux / media / image 可以共享兼容状态。Kodi 补丁变化单独使 Kodi 失效，内核补丁变化会刷新内核和媒体模块，兼容工具链保留。缓存上传或恢复失败时，先查 Actions 日志。正常编译失败仍尝试输出日志和缓存，手动取消或 runner 强制回收时可能来不及保存。

排查下载失败先看第一个失败包的实际 URL、HTTP 状态和校验报错。源码来源覆盖与摘要由 [安装脚本](scripts/install-patches.py) 管理。[缓存恢复说明](boards/CACHE-RECOVERY.md) 提供本地复核步骤。

## 发布范围

公开分支只提交对应源码、补丁、构建配置和可分享的说明及证据。原厂恢复镜像、整盘备份、用户网络或遥控器配对数据留在本地归档。当前实机状态见 [验证状态](boards/VD1-VPP-CONVERGENCE.md)，旧构建复盘见 [Git 历史](boards/VD1-VPP-CONVERGENCE-HISTORY.md)。
