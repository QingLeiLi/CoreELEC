# A11-03 成套更新、AML 烧录和救援

2026-12-10，仓库基准 `71caea8ac0`。对照实际 run47465732933 的更新、既有内部冷启动、run47279070941 的 AML 候选和 Windows 记录。设备与备份均未改动。

| 路径 | 已证合同及验收边界 |
| --- | --- |
| 同次构建输入 | AML 入口消费同一次 USB image 的 Image、uInitrd、SYSTEM、原始板 DTB。独立 extractor 校验压缩镜像 SHA-256 和 FAT 读回，再创建输入清单。自动整合从完整本地 decoder/image 记录选最高 run，本地目录当前最高为 47465732933 / `1a68a651174c`。已有 234935 线刷包的实际源是较早 47279070941，打包源码另为 `521d8e66fd`。 |
| 内部更新 | 已部署的 raw boot 三槽与 FAT 四文件成套来自 47465732933，DTB 由同构建派生为 mpt-rw。实机备份旧 raw、ENV 和旧 FAT 文件，更新不写 ENV/BL/MPT，保留配置，软重启后读取新 boot ID 和版本。此历史脚本限定单次旧 boot/run，写入时先 stage，再写 raw、逐项 rename；运行错误可尝试恢复旧组，断电时可能跨在不同版本，且未完成实机回退演练。 [部署与回退边界](../evidence/firmware-47465732933-20261206/README.md) |
| 内部更新保护 | 47465732933 实际 uInitrd 通过现行 hook 合同检查。固定 init 先在 `mount_sysroot` source FAT 的 `post-sysroot.sh`，然后 `check_update`，`e900_internal=1` 触发禁用上游更新并写 `/dev/.update_disabled`。这依赖成套的 init、FAT hook 及启动参数。旧内部实机已读到 marker，普通 OTA 不能代替 raw/FAT 成套维护。 [旧内部安装读回](../evidence/emmc-internal-install-20261202/README.md) |
| AML 线刷 | 230237 已确证 boot、bootfiles、data 完成校验，env 在初始化阶段报 0x30402004，未传入 env。233610 在 DDR 运行后切换报 0x10303004，日志未显示下载 UBOOT.USB。234935 恢复原 LZ4C 结构、原阶段长度与边界，保留 11 字节 ENV 完成逻辑修补和 DT 对 env 的声明。整包、配套源码、工具和安卓恢复件复核 SHA-256 通过。期后归档未给出从该包全量线刷、MPT/ENV 实机读回和干净启动证据；实验 BL 的后续单独测试也不能替代整包验收。 [分阶段线刷记录](../evidence/aml-env-fix-20261204/README.md) |
| 救援与冷启动 | 本开发机曾物理拔 USB 后，在无 SD/USB 块设备时从持久 ENV 和 eMMC 冷启动，实读 `/dev/bootfiles`、`/dev/data` 和 SYSTEM loop backing。另有较早独立 SD 救援记录。重新插救援盘后的上电优先级、该线刷包的配套救援及第二台设备仍待现场。 [拔盘冷启动](../evidence/emmc-coldboot-no-usb-20261202/README.md) · [SD 与 ENV 合同](A10-01-STORAGE-BOOT.md) |

## 可复现的出处检查缺口

`aml-inputs.py create()` 检查 run 和每个文件读回摘要，却未与 USB metadata 的 `port_source_commit` 比较。合成同一 run、相同四文件及 FAT 摘要，给 provenance 填 commit A、USB metadata 填 commit B，现行 direct create 和 load 均接受并记录 A。主路径 `extract-aml-inputs.py` 取实际 metadata 的提交，且 auto integrate 对缓存的 commit、run、USB 镜像摘要再比对，所以本缺口限定直接建清单/已有工具链消费的出处标注，不是对归档包混入另一版本的判定。候选为在新 schema 有来源提交时交叉核验，保留旧未填元数据的明确兼容边界，并给现有混 run 用例补同 run 不同 commit。

## 验证与交付

主机重跑 AML 输入、组件和 eMMC 启动计划检查，真实 uInitrd 和 234935 文件摘要亦通过。历史候选允许开发机继续做单变量测试，正式交付仍要求完整线刷与匹配第二台板验证。下一 A12 按计划逐项汇总源码、构建、实机缺口和发布门槛。0067 独立验收。
