# E900V21C 早期审查结论与复核方法

`coreelec-audit` 是开发期素材工作区。现行结果以[当前状态](VD1-VPP-CONVERGENCE.md)和[待办](TODO.md)为准。旧文档中的 `coreelec-audit/` 是当时记录，生成镜像和采集副本已清理。

## USB 引导与回退

- 同系列 Armbian 在本板成功从 USB 启动，验证了外置引导和网络。它的内核曾报 HDMI 驱动绑定和 eMMC 调谐失败，USB 启动成功只覆盖引导链。实际启动参数见 [uEnv 记录](../device-guides/E900V21C-GXLX2/evidence/armbian-uEnv-reference.txt)。
- 早期 FAT 镜像用于对照 U-Boot 的 `booti` 路线。当前部署使用同一 Actions run 的 `USB-TEST.img.gz` 和元数据，回退见 [USB 部署](ARTIFACTS-AND-MANUAL-USB-DEPLOY.md)。`rollback65` 的 TAR 是早期 USB 调试系统的启动文件与配置，其中模块绑定当时内核。当前恢复使用保留的成套回退文件或原厂整盘备份。
- 早期借用 Android 固件的 BL 采样已和私有交付归档核对，两个首 4 MiB 文件均有逐字节相同副本。原厂 BL 另从旧盒整盘备份取样。关机 WOL、休眠与 HDMI 接管结果见[电源与唤醒](soc-gxlx2/A10-06-PM-WAKE.md)和[引导链](BOOT-CHAIN-20261203.md)。

## 遥控、显示与 ADB

- 原厂红外键表从旧盒 eMMC `system` 分区读出，偏移 `0x7fc00000`，大小 `0x40000000`。`remote.conf` 的 `factory_code` 为 `0x4cb30001`，NEC 地址为 `B3`。有效映射和电源键复核见[红外键表与唤醒](soc-gxlx2/A10-05-IR-WAKE.md)。1 GiB 的独立 `system` 文件可从仍保存的整盘备份重取。
- Android ADB 排查已区分端口可连接、握手 `offline` 和 root shell 恢复。权限与重启证据保留在[材料与证据索引](../device-guides/E900V21C-GXLX2/06-材料索引.md)。
- 播放链路按解码、Canvas、VD1/VPP、OSD 和 HDMI 分段。GE2D/Canvas 旁路抓图不能证明 HDMI 已出图；Kodi 截图主要覆盖 GUI。读代码从[固定源码入口](../BASELINE-AND-PLAYBACK.md)开始，像素回采和限制见[显示链路](DISPLAY-CHAIN-ANALYSIS.md)与[回采校准](LEGACY-LOOPBACK-CALIBRATION-20261124.md)。

## 本地测试夹具

CI 从 `tests/source-fixtures.json` 和 `tests/kodi-boot-fixtures.json` 按固定 Git blob 获取源文件。每个文件同时验证 Git blob SHA-1 和 SHA-256。需要本地测试时，从 `github-CoreELEC` 根目录运行，夹具缓存在 Git 之外，首次获取需要 GitHub 网络访问。

```sh
export E900_AUDIT_ROOT="$PWD/../.e900-test-fixtures"
python3 e900-port/scripts/fetch-test-fixtures.py
python3 e900-port/tests/check-stop-hdr-whitebox.py
python3 e900-port/tests/check-media-capabilities.py
```

部分测试还需要 `E900_CE_REFERENCE`，参考树按[固定源码重建](CACHE-RECOVERY.md#在本机重建参考树)。完整 ARM 镜像与实机验收按 [构建说明](../CLOUD.md) 和 [待办](TODO.md) 执行。
