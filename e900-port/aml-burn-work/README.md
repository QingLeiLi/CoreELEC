# E900V21C AML 本机打包工作目录

- [完整 AML 维护手册](../firmware/aml/README.md)覆盖架构、输入、分区、引导链、输出与实机验收。
- [本地工具与重建](../firmware/aml/WORKSPACE-TOOLS.md)记录资源出处、版本、底包解包、分步命令和故障排查。
- [逐文件 BL 来源](../firmware/BL-REFERENCE.md)区分原厂样本和成功使用的过渡 Android 底包。线刷见 [Windows 测试说明](../firmware/aml/线刷测试说明.md)。

| 目录 | 内容与保留方式 |
|---|---|
| `android-base/` | 本机 `e900-port/local/E900V21C-交付归档/` 中 `E900V22E-YYFROM.img` 的固定解包组件，可以从归档原镜像重建。 |
| `tools/` | 本机 packer 与 mtools 来源。实际用的工具副本及 Python 在 `e900-port/local/tools/`。 |
| `inputs-<run>/` | 打包按需提取，包含同一 run 的 Image、uInitrd、DTB 与 SYSTEM。保留原 USB 产物即可重提取。 |
| `integration-*/` | 每次打包生成组件、读回、日志和清单。成品另输出到 Downloads 或仓库忽略区的 `e900-port/private-extensions/aml-output/`。 |

从 `github-CoreELEC` 仓库根目录执行：

```sh
shasum -a 256 -c e900-port/aml-burn-work/资源校验.sha256
e900-port/local/tools/aml-python/bin/python e900-port/scripts/build-aml-image.py
```

第一条校验本机保存的工具和底包原件。第二条选 `e900-port/local/cloud-artifacts/<run>/unpacked/export/decoder/` 中编号最大的完整 run。存在私有预设时生成私有包。主机校验之外，完整 Windows 线刷、拔掉外置介质启动和实际唤醒都需另行验收。

源 Android 底包、当前工具和单独保存的原厂 eMMC 备份应随本机资料保管。Git 保存本说明和资源哈希。工具及镜像文件在本机通过 `.gitignore` 管理。
