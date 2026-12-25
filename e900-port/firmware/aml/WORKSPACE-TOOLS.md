# AML 本地工具、资源与重建

本文中的 `project` 是 `github-CoreELEC` 仓库根目录。从该目录执行示例。打包流程和验收入口见 [AML 维护手册](README.md)。

## 资源及工具出处

| 资源 | 本机出处与版本 | 用途 |
|---|---|---|
| 固定 Android 底包 | `e900-port/local/E900V21C-交付归档/20261202-c8586ba37d/04-已用工具和底包/E900V22E-YYFROM.img`。原包为同目录 `.tar.xz`，在本盒成功启动过 Android 4.4.2。 | 重新提取固定的板级和烧录组件。10 个解包项的大小和哈希见[型号清单](E900V21C-GXLX2.json)。 |
| `aml_image_v2_packer` | 本机保留的是来自 `open-xiaoai/packages/flash-tool/macos/` 的 macOS 2.6.6 副本，原件在 `e900-port/aml-burn-work/tools/`，使用副本名为 `e900-port/local/tools/aml-native/packer`。 | `-c` 检查容器，`-d` 解包，`-r` 按 `image.cfg` 封装。只操作普通文件。 |
| `mformat`／`mcopy` | GNU mtools 4.0.43。原始 tarball 和来源摘要在 `e900-port/aml-burn-work/tools/mtools-source/` 的 `source.json`。本机编译产物各以命令原名复制到 `e900-port/local/tools/aml-native/`。 | 构造 FAT、读写 USB／FAT 中的文件并回读。保留 `mcopy` 和 `mformat` 的调用名，两个入口共享 mtools 实现。 |
| `dtc` | `e900-port/local/tools/aml-native/dtc` 的现有版本为 `1.4.5-gb1a60033`，早期从本机临时构建目录 `/private/tmp/e900-managed-dtc/dtc` 复制。 | DTS／DTB 往返和验证。脚本优先用现有副本，临时目录目前可能不存在。 |
| `mke2fs`／`mke2fs.conf` | 交付归档中保存的本机 `Mac-platform-tools-37.0.2/` 工具集合，现用 `mke2fs` 为 1.47.2。 | 以明确的 BSP 4.9 兼容特性建立干净 ext4；配套配置一起保留。 |
| `debugfs` | 本机 `e900-port/local/tools/aml-native/debugfs`，版本 1.47.4。需要时可指定符合本机架构的其他 e2fsprogs 副本。 | 只在注入可选私有预设时使用。操作临时 ext4 文件。 |
| `gxlimg`／`liblz4` | `e900-port/local/tools/gxlimg` 基于 `repk/gxlimg` 的 `6d346b43444e139e7311c88b7d35d994c64a1e05`，本机目录另有 macOS 兼容头；可执行副本在 `e900-port/local/tools/aml-native/`。`liblz4` 由 Python 探测，本机当前为 `/usr/local/lib/liblz4.dylib`。 | 固定底包 BL 组件和 LZ4C 格式的本地处理。固定参考件见 [BL 来源清单](../bl-reference/manifest.json)。 |
| Python 环境 | `e900-port/local/tools/aml-python/bin/python`。当前 Python 3.15.2、`keystone-engine==0.9.2`、`capstone==5.0.9`。 | 运行本机打包器和 WOL 组件的既有源码生成流程。依赖的本地动态库必须与解释器架构匹配。 |
| Windows USB Burning Tool | 已用安卓恢复包附带归档的 `USB_Burning_Tool_v2.1.2.zip`。安卓成功线刷当时的准确工具版本记录不完整。 | 在 Windows 导入完整 AML 容器；按[线刷验收说明](线刷测试说明.md)操作。 |

macOS 主机上实际用到的 `dtc`、`mcopy` 和 `debugfs` 是 x86_64，当前 packer 同时含 x86_64 和 arm64。换到另一台机器前用 `file` 和版本参数核对，原生 macOS 二进制不会在 Linux runner 上直接运行。云端生成 USB 测试镜像和本机生成 AML 是两套步骤。

## 主机检查与恢复依赖

```sh
project="$PWD"
native="$project/e900-port/local/tools/aml-native"
python="$project/e900-port/local/tools/aml-python/bin/python"
file "$native/dtc" "$native/mcopy" "$native/packer"
"$native/dtc" --version
"$native/mcopy" -V
"$native/mke2fs" -V
"$python" -c 'import ctypes, ctypes.util, capstone, keystone; path=ctypes.util.find_library("lz4"); assert path; ctypes.CDLL(path); print(path)'
```

若 Python 环境缺失，可在外层重新建环境。选择能安装相应依赖且架构匹配的 Python。手册中的 `hashlib.file_digest` 校验命令使用 Python 3.11 或更高版本。下面是当前使用的两个关键依赖版本。

```sh
python3 -m venv e900-port/local/tools/aml-python
e900-port/local/tools/aml-python/bin/python -m pip install keystone-engine==0.9.2 capstone==5.0.9
```

已有 `e900-port/local/tools/aml-native/` 能通过检查时继续使用。自动入口会补缺失的工具副本，但历史 `dtc` 的临时来源可能已经清理。需要恢复它时，将本机可执行的 `dtc` 放为 `e900-port/local/tools/aml-native/dtc`；先执行 `--version` 和板级 DTB 验证。`mcopy`／`mformat` 的来源是 `e900-port/aml-burn-work/tools/mtools-source/src/`，`packer` 来源是同工作目录的 `tools/aml_image_v2_packer`。恢复 `mke2fs` 时复制配套配置。私有注入缺少 `debugfs` 时，使用 `--debugfs /path/to/debugfs`。不要拿现有 `/tmp` 目录当唯一备份。

## 从归档重建 Android 基底

先将原件解包到新目录并核对 10 个组件。运行下面一段前确认当前目录为仓库根目录。

```sh
(
  set -eu
  archive='e900-port/local/E900V21C-交付归档/20261202-c8586ba37d/04-已用工具和底包'
  image="$archive/E900V22E-YYFROM.img"
  packer=e900-port/aml-burn-work/tools/aml_image_v2_packer
  base=e900-port/aml-burn-work/android-base.rebuilt
  "$packer" -c "$image"
  mkdir "$base"
  "$packer" -d "$image" "$base"
  python3 - "$base" <<'PY'
import hashlib, json, sys
from pathlib import Path
base = Path(sys.argv[1])
contract = Path('e900-port/firmware/aml/E900V21C-GXLX2.json')
components = json.loads(contract.read_text())['base_components']
for name, expected in components.items():
    path = base / name
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if path.stat().st_size != expected['bytes'] or actual != expected['sha256']:
        raise SystemExit(f'底包组件不一致：{name}')
print(f'已校验 {len(components)} 个固定底包组件')
PY
)
```

只有在 `android-base` 缺失时才将通过校验的 `android-base.rebuilt` 改名。原件可重新解包；普通打包只复用型号清单指定的七个基础组件，其余 Android 文件留作底包身份核对。原始 `.tar.xz` 和原厂 eMMC 整盘备份用途不同。

## 检查候选容器与手工分步打包

只检查已有候选时，先用 `e900-port/local/tools/aml-native/packer -c "$AML_IMAGE"`，需要逐组件检查再建一个空目录，通过 `packer -d "$AML_IMAGE" "$READBACK"` 解包。与同次 `build-manifest.json` 中的组件哈希核对。`packer -r "$COMPONENTS/image.cfg" "$COMPONENTS" "$NEW_IMAGE"` 仅在同一套组件已按打包器生成并验证时用于容器复核；混入其他 run 的组件会破坏配套性。

需要固定某个 run 或逐步定位问题时，可显式选择输入。示例用已保留的构建；按需修改 `run` 并保证相应 `unpacked/` 存在。输出工作目录用新的临时目录。这条显式路线使用固定底包 BL，省略 `--wol-candidate` 就不带关机 WOL 候选。默认私有预设存在时仍会被读取，需按主手册选择通用包或私有包。

```sh
(
  set -eu
  project="$PWD"
  run=49114068739
  artifact="$project/e900-port/local/cloud-artifacts/$run/unpacked/export/decoder"
  native="$project/e900-port/local/tools/aml-native"
  base="$project/e900-port/aml-burn-work/android-base"
  scripts="$project/e900-port/scripts"
  python="$project/e900-port/local/tools/aml-python/bin/python"
  work=$(mktemp -d "$project/e900-port/aml-burn-work/manual.XXXXXX")
  export MKE2FS_CONFIG="$native/mke2fs.conf"
  image=$("$python" - "$artifact/build-metadata.json" "$work/usb-metadata.json" <<'PY'
import json, sys
from pathlib import Path
metadata = Path(sys.argv[1])
state = json.loads(metadata.read_text())
if state['last_action'] != 'image' or state['last_action_exit_code'] != 0 or not state['usb_image_prepared']:
    raise SystemExit('请使用同一次成功的 decoder / image 构建')
usb = state['usb_image']
Path(sys.argv[2]).write_text(json.dumps(usb))
print(metadata.parent / usb['image'])
PY
  )
  "$python" "$scripts/extract-aml-inputs.py" --image "$image" \
    --metadata "$work/usb-metadata.json" --mcopy "$native/mcopy" --output "$work/inputs"
  "$python" "$scripts/extract-aml-uboot.py" --bootloader "$base/bootloader.PARTITION" \
    --gxlimg "$native/gxlimg" --output "$work/bl33.bin"
  "$python" "$scripts/build-aml-image.py" --inputs "$work/inputs/inputs.json" \
    --base-components "$base" --uboot-payload "$work/bl33.bin" \
    --dtc "$native/dtc" --mformat "$native/mformat" --mcopy "$native/mcopy" \
    --mke2fs "$native/mke2fs" --packer "$native/packer" --output "$work/aml"
  printf '%s\n' "$work/aml"
)
```

手册中的显式命令已用 run `49114068739` 在空临时工作区实跑。四个输入提取、固定 BL33 读取、V3 / 50 MHz / 8-bit DDR 板级派生、通用 AML 封装与逐组件读回均通过。临时成品已清理。这是主机试验，未进行 Windows 导入和硬件刷写。

显式模式将组件、日志、镜像和清单留在指定输出目录。需要自动生成带 README、Windows 工具和恢复材料的交付目录时，用无参数入口。相同源提交的各次生成可能因文件系统 UUID 和时间而有不同哈希。

## 常见故障

| 现象 | 先检查 |
|---|---|
| `No complete local decoder/image artifact` | 压缩包已解开，路径是 `e900-port/local/cloud-artifacts/<run>/unpacked/export/decoder/`；`build-metadata.json` 与镜像在同一解压目录。仅 `decoder / linux` 或 `decoder / media` 不够。 |
| `USB artifact metadata/digest mismatch` 或 `Cached inputs differ from selected build` | 核对同一 run 的镜像与嵌套 `usb_image` 元数据。移开旧 `inputs-<run>` 后重提取。 |
| `Changed fixed Android base component` | 底包版本或解包文件改变。按上面的命令校验原镜像和 10 个组件，避免混入其他机型的 DDR／USB 加载器。 |
| `Missing native tool`、`Exec format error`、找不到 `lz4` | 查 `e900-port/local/tools/aml-native` 是否齐全，`file` 看主机架构，再检查当前 Python 能否加载库。`extract-aml-uboot.py` 可单独用 `--lz4-library` 明确路径。 |
| `Incomplete factory V3/50MHz/8-bit DDR contract` 或缺受控 MPT／更新禁用标记 | USB 镜像与 AML 脚本的板级及内核契约不匹配。从匹配提交构建完整系统再打包。 |
| AML 导入或烧录时 DDR 后失联、env 初始化出错 | 先保存 Windows 日志及包摘要。DDR 阶段检查供电、USB、底包和临时加载器；env 初始化另外核对烧录 DTB 与布局。离线 `packer -c` 通过只验证容器。按[线刷测试说明](线刷测试说明.md)回退。 |
| 打包失败残留大目录 | 先留 `tools.log`、构建元数据和错误说明；失败的 `integration-*`、已知可重提取的 `inputs-*` 可以清理。保留归档底包、当前工具和已验成品。 |

新建开发交付快照可调用 `python3 e900-port/scripts/archive-delivery.py --output "$PWD/e900-port/local/E900V21C-交付归档/新快照目录"`。脚本要求提交当前源码、目标目录不存在，且快照会包含私有恢复材料。
