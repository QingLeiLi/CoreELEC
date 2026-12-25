# E900V21C完整AML生成（开发/发布维护者）

新用户交付目标仍是对应源码＋已验证AML＋简短线刷说明；这里是生成固件的方法，用户不必重走Android/ADB/Armbian探索过程。

## 本机固定整合入口（2026-12-04）

已有 `build-aml-image.py` 现支持直接无参数运行，不另建一套打包器、不增加 Actions 选项：

```sh
python3 e900-port/scripts/build-aml-image.py
```

它选择项目旁 `cloud-artifacts/<run>/unpacked/export/decoder` 中最新完整成功 image，复用现有 inputs 提取、固定 Android 基底、BL30/301 源码补丁、FIP 封装和 AML builder。当前固定策略为**实验关机 WOL BL + 同次系统构建**，内核关机 WOL 参数仍默认 off；不将候选当实机通过。普通原 BL 和旧 v4 WOL 的历史有参调用仍保留，没有新增选择开关。

首次使用本机已用工具和 keystone/capstone 环境，复制到项目 `tools/aml-native`、`tools/aml-python`，随后无需临时目录。固定基底为 `aml-burn-work/android-base`，不读取盒子、不克隆私有ENV；BL33从该底包重新提取。构建产物必须已下载解包，脚本不联网拉取或自动刷写。输出到 Downloads 的独立时间戳目录，包含 AML、对应源码快照、manifest、SHA256、已有Windows工具与恢复底包。[线刷测试说明模板](线刷测试说明.md)。

最新系统已在本机 eMMC 软启动：run47279070941 / 6d778b770a，V3/8-bit DDR/50MHz；下面旧685/4-bit等内容是历史，不能覆盖本段的最新策略。完整新 AML 的 Windows 烧录及关机 WOL 实测仍待完成。

### 重建本地 Android 基底

`aml-burn-work/android-base/` 来自此前成功线刷并启动 Android 4.4.2 的 `E900V22E-YYFROM.img`。旧盒 `1055E4A92BD1（旧）` 的 eMMC 整盘备份用于原厂对照和本机恢复，日常 AML 打包使用前者。

原镜像来自 `android_tv_e900v22e_e900v22d_s905l3b.tar.xz`。在本地项目外层进入 `aml-burn-work` 的上一级，把 `BASE_IMG` 设为已保留的 `E900V22E-YYFROM.img` 路径。以下命令解包到新目录并核对型号清单中 10 个组件的摘要，整个过程只处理本地文件。

```bash
base_dir=aml-burn-work/android-base.rebuilt
mkdir "$base_dir" &&
  aml-burn-work/tools/aml_image_v2_packer -d "$BASE_IMG" "$base_dir" &&
  python3 - "$base_dir" <<'PYTHON'
import hashlib
import json
from pathlib import Path
import sys

base = Path(sys.argv[1])
contract = Path('github-CoreELEC/e900-port/firmware/aml/E900V21C-GXLX2.json')
for name, expected in json.loads(contract.read_text())['base_components'].items():
    with (base / name).open('rb') as component:
        actual = hashlib.file_digest(component, 'sha256').hexdigest()
    if actual != expected['sha256']:
        raise SystemExit(f'底包组件摘要不匹配：{name}')
print('底包组件校验通过')
PYTHON
```

校验通过且 `aml-burn-work/android-base` 缺失时，把 `android-base.rebuilt` 改名为 `android-base`。现有基底可继续使用。`tools/` 和至少一份原镜像需保留。旧 `prepared-*`、Android 往返验证镜像和读回副本可从工作目录归档，旧 `inputs-*` 可从同一 run 的 USB 镜像与元数据重新提取。已交付镜像、原厂备份及线刷验证证据要单独保存。

### 开机图与刷新率

打包时使用仓库的 CoreELEC 开机图，替换原 `logo.PARTITION` 的 `bootup`、`bootup_1080` 和 `bootup_720`，保留原资源布局和升级提示图，并重算容器 CRC。生成的 U-Boot 环境和内部 CoreELEC 启动参数都设为 1080p50。打包清单记录图源摘要，线刷包解包后会逐组件读回校验。

Kodi 的播放刷新率来自同次系统构建，新版默认在播放开始与停止时自动匹配。当前盒子的手动改动已通过内部启动验证，用更新打包器生成的完整 AML 仍要做 Windows 线刷验证。

BL 样本的来源、固件阶段与校验入口见[启动固件材料](../BL-REFERENCE.md)。

## 可选私有预设

在仓库根目录的 `private-extensions/` 放置 `radio-preset.tar.gz`。运行上面的 AML 打包命令时，脚本会自动把 Wi-Fi 和蓝牙配对预设写入 `data.PARTITION`。文件缺席时生成通用包。需要指定其他文件时可传 `--private-radio PATH`。

整个 `private-extensions/` 由 Git 忽略。`radio-preset.tar.gz` 是打包输入，`aml-output/` 保存本机生成的私有线刷包，`local-backup/` 保存现有备份和旧工具。打包器只自动读取根目录的 `radio-preset.tar.gz`，生成包和备份留在本机。此入口使用已下载的 Actions 构建产物。

## 当前版本

内核来源68570169b9e64f224c8eddcce1330458ca454edd / Actions46845869682，包含受控MPT补丁0059。之后新增的打包脚本无需重新编译内核。首个完整候选已离线生成并逐组件解包比对；受控MPT只读实机枚举/挂载也已通过；内部启动和Windows线刷未验，不能放入正式交付。

`E900V21C-GXLX2.json`是收敛后的硬件/容量/分区和固定底包摘要，正常生成不依赖私有eMMC备份或研究证据目录。仅适用GXLX2/P291/1GB/此8GB容量；其他主板/容量不是同一发布目标。

## 输入和工具

- 成功decoder+image的USB-TEST.img.gz及其.json（同一run）；不能用仅decoder的零散模块。
- 固定已验证E900V22E Android底包的解包目录；组件摘要在型号JSON里。仅复用DDR/USB加载器、BL、厂商DT容器、logo、recovery和platform。Android boot/system、keys.conf、MAC及授权文件不入新包。
- 本机原生dtc、mtools的mformat/mcopy、mke2fs、aml_image_v2_packer；另需gxlimg和liblz4提取固定BL33默认环境。mcopy/mformat需保持程序名，不能将调用名都解析为mtools。
- Python3；约3GiB可用临时空间。所有脚本仅操作普通镜像文件，不接收块设备。

## 命令

以下变量指向本机文件，OUTPUT必须为新目录。SOURCE_COMMIT是产生成功USB产物的完整提交号；旧metadata未记port_source_commit时由Actions记录提供，新metadata自动绑定。

```sh
python3 e900-port/scripts/extract-aml-inputs.py \
  --image "$USB_IMAGE" --metadata "$USB_IMAGE.json" \
  --source-commit "$SOURCE_COMMIT" --mcopy "$MCOPY" --output "$INPUT_DIR"

python3 e900-port/scripts/extract-aml-uboot.py \
  --bootloader "$BASE/bootloader.PARTITION" --gxlimg "$GXLIMG" \
  --output "$BL33"  # 必要时加 --lz4-library 完整路径

python3 e900-port/scripts/build-aml-image.py \
  --inputs "$INPUT_DIR/inputs.json" --base-components "$BASE" \
  --uboot-payload "$BL33" --dtc "$DTC" --mformat "$MFORMAT" \
  --mcopy "$MCOPY" --mke2fs "$MKE2FS" --packer "$PACKER" --output "$OUTPUT"
```

历史有参构建默认采用固定底包原BL；既有`--wol-candidate`仅接受已审阅的v4或本次关机WOL精确摘要/733184字节前缀，随后校验完整2096640字节BL。无参数入口固定选择关机WOL候选，不需手动传选项。不得替换任意社区BL；最终发布仍须独立验收。

## 内部格式和启动路径

- boot：32MiB raw，顺序4KiB对齐放Image/uInitrd/板级DT，U-Boot按命名分区和字节偏移读入0x11000000/0x15000000/0x18000000后booti。
- bootfiles：512MiB FAT，标签CE_E900BOOT，含SYSTEM、内核/ramdisk/DT副本及post-sysroot.sh。
- data：干净ext4标签CE_E900DATA，显式老内核兼容features、root:root，不克隆现有/storage或凭据。FAT/data使用Android sparse封装。零块显式编码为FILL(0)，不使用DONT_CARE，因此不依赖目标已擦空；实际Windows烧录支持仍须验收。
- env：固定BL33默认项＋SD→USB→内部raw启动；64KiB CRC32环境记录，其余env分区填FF。失败读/booti返回时还原原bootargs，再走已有storeboot。
- 内部DT为4位/50MHz、不启DDR/HS200，配0059及显式e900_emmc_mpt=rw。USB只读验证使用ro参数；旧内核不能使用此MPT模式。
- 内部安装通过源级post-sysroot钩子关闭上游通用OTA，防止只更新FAT副本而遗漏raw boot槽。配套安全更新器尚未实现，不能宣称通用OTA已支持。

生成物含components、readback、manifest.json、tools.log、公开启动环境、AML候选及NOT-READY-FOR-FLASH.txt。UUID/时间随机，逐次生成不是字节相同；每次manifest记录真实摘要和脚本/工具来源。构造完成不删除NOT_READY，不自动访问设备或刷机。

## 发布门槛

1. 新内核受控MPT RO枚举、所有分区范围/RO属性；失败不走原维护写路径。
2. 明确写入范围和回退，经授权后内部系统/root读写、无USB独立启动及软/冷启动。
3. Windows无MAC key导入、实际sparse烧写与烧后MPT几何核对，SD/USB救援。
4. 播放/网络/遥控等回归；最终源码、AML摘要和简短线刷说明一起归档。更新方式如未实现须明确限制。

当前实证：[候选及文件系统验证](../../boards/evidence/aml-candidate-20261202/README.md)。没有通过这些门槛的候选不得替代已验证正式AML。

## 三分区开发安装器（默认只读）

`install-internal-emmc.py`是分阶段内部验证工具，不是新用户必经步骤，不会修改BL/ENV或自动重启。把当前candidate的manifest和boot/bootfiles/data三个组件、型号JSON及该脚本放在现有USB /storage后：

```sh
python3 install-internal-emmc.py --candidate /storage/e900-aml-candidate-v3 \
  --contract /storage/e900-aml-candidate-v3/E900V21C-GXLX2.json \
  --report /storage/e900-aml-candidate-v3/preflight-new.json
```

默认只做源摘要/sparse/型号/容量/17分区/设备号/USB回退核对，不打开任何写设备。只接受普通输入文件、固定三设备节点；所有用户区分区必须未挂载，恢复系统的/flash和/storage必须在USB。实际RO模式预检已通过，有线IPv4存在。

实际写入还必须已有明确授权、单独启动685的MPT RW模式，并同时提供`--apply --ack ERASE-ANDROID-BOOT-BOOTFILES-DATA`和新的USB报告路径。缺任一条件拒绝写入；当前尚未执行。全部三目标以exclusive方式取得并核对容量之后才有第一次写；每分区完整写入（含零块）、fsync、清块缓存、逐字节读回，再进入下一分区。写前意图和各分区完成状态持久保存USB；任何错误停止，可能存在部分写入，不承诺自动回滚。

主机测试仅操作临时普通文件，覆盖默认只读、缺ack/日志/RW、源摘要错误、坏sparse、短I/O、第二设备打不开时零写、读回错即停止、预填非零目标正确清零。不能替代真实RW保护/驱动ioctl/刷写和内部启动验收。[实际写入范围与回退](../../boards/AML-INTERNAL-INSTALL-PLAN.md)。

## 2026-12-02持久引导实机进度

本机真实三分区写/读回及内部根系统首启已完成。随后最小ENV补丁仅改当前start_emmc_autoscript、其他环境值不变，USB引导文件缺席时软启动也通过；U盘保留的最终桥接入口再次软启成功。参见[ENV实证](../../boards/evidence/emmc-env-phase2-20261202/README.md)。

v4候选已将尾空格修正重生成并完成容器往返；完整烧录包的公共默认ENV与本机私有最小ENV不是同一份记录，因此v4仍需实际线刷/无外置介质冷启/功能验收，不直接升级为正式已验证固件。
