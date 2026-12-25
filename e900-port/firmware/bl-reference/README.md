# E900V21C BL 参考件

- `factory/` 来自旧盒原厂 eMMC 备份中提取的启动容器及组件。
- `borrowed/` 来自成功启动过的 `E900V22E-YYFROM` 安卓过渡底包。

每个文件的来源和用途列在 [manifest.json](manifest.json)。用 `shasum -a 256 -c SHA256SUMS` 校验。适用板型、实际打包和恢复入口见 [BL 说明](../BL-REFERENCE.md)。
