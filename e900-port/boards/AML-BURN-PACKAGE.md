# E900V21C CoreELEC AML 烧录包制作

**2026-12-02更新：本页是11月29日准备过程记录。当前已完成BL身份/小范围写入，但未完成内部CoreELEC启动；最新收敛与最终AML组件流程见[交付构建](../device-guides/E900V21C-GXLX2/交付与构建/03-AML镜像构建.md)。不得沿用本页旧“未写eMMC”等状态作为实时判断。**

2026-11-29开始。用户授权制作烧录包；不等于授权本轮覆盖eMMC、修改持久引导环境或自动重启。当前仍用独立SD运行，菜单已确认正常。

## 2026-12-02 制作接口更新

新增 [aml-inputs.py](../scripts/aml-inputs.py)：按同一run/四文件来源和USB元数据生成版本无关输入；prepare-aml-workspace.py新增--payload-manifest，排斥legacy参数混用。旧build295命令仅保留历史兼容。新版操作见[当前AML制作说明](../device-guides/E900V21C-GXLX2/交付与构建/03-AML镜像构建.md)。仅离线制作准备，不代表最终AML或内部启动已完成。

## 当前交付状态

**已验证AML打包工具和底包组件；尚无可直接烧录的CoreELEC成品。** Android往返测试镜像仅验证封装，不能当作CE固件。先把内部启动路径做通，再生成最终AML镜像，不用重打包成功替代启动验收。

工作目录：`/Users/lql/Downloads/IPTV/CoreELEC-E900V21C/aml-burn-work/`。

- `android-base/`：实际底包解包文件及image.cfg。
- `ANDROID-BASE-ROUNDTRIP-NOT-CORELEC.img`、`android-roundtrip/`：Android原组件往返测试，10项文件内容一致、容器检查通过，没有新增CE功能。
- `prepared-hs-20261129/`：可重复制作工具的输出，包含底包、往返证据及CE待整合payload；以manifest成功写出为完成标志。
- `tools/aml_image_v2_packer`：本地工具副本，原始来源及摘要保存在manifest，未提交二进制到Git。
- `base-dtbs/`：底包gzip多DT容器中13个有效DTB及分区索引。
- `emmc-probe-requires0053.dtb`：离线探测DTB，**不能配旧内核直接启动**。

源码入口：

- [prepare-aml-workspace.py](../scripts/prepare-aml-workspace.py)：固定识别底包关键组件，执行真实解包/重打包/再解包，比较所有payload，复制匹配CE文件，只产生准备目录，不产生最终CE刷机包。
- [make-emmc-probe-dtb.py](../scripts/make-emmc-probe-dtb.py)：仅修改eMMC状态、50MHz频率、禁用HS200/DDR与save_para；逐节点属性检查其它配置不变。
- Linux0053及[主机检查](../tests/check-emmc-probe.py)：下一轮eMMC只读探测前置。

## 基础组件与打包工具

基础包：`firmware-candidates/e900v22e-e900v22d-inspection/E900V22E-YYFROM.img`（974598692字节），对应之前烧录并启动Android4.4.2的候选。先复用其DDR/USB U-Boot/bootloader组件；现机bootloader最终仍需从eMMC备份比对，不能仅凭刷过此包声称当前二进制必然相同。

macOS工具：`/Users/lql/Downloads/open-xiaoai/packages/flash-tool/macos/aml_image_v2_packer`，实际可运行，版本2.6.6。未将工具二进制和厂商固件提交Git。真实包内容识别以解包和既有摘要为准，不沿用早期报告中错误的“没有独立DDR条目”结论：本包确有USB/DDR（49152字节）。

组件摘要及往返证据：[android-roundtrip.json](evidence/aml-burn-20261129/android-roundtrip.json)。重打包后的容器大小/整体摘要可以因工具版本、对齐或元数据不同而变化；10个实际内容文件逐一相同，才是本轮验证判据。尚未烧录重打包容器。

复现命令（从仓库根目录；输出必须是尚不存在的新目录）：

```sh
python3 e900-port/scripts/prepare-aml-workspace.py \
  --base ../firmware-candidates/e900v22e-e900v22d-inspection/E900V22E-YYFROM.img \
  --packer /Users/lql/Downloads/open-xiaoai/packages/flash-tool/macos/aml_image_v2_packer \
  --payloads ../trial-build295/payload \
  --board-dtb ../trial-build295/e900-dtb295-50m-hs \
  --output ../aml-burn-work/prepared-hs-20261129
```

staged CE基准是当前已测build295内核/initrd/SYSTEM及实际运行的50MHz非UHS DT；这只是待整合输入，不能把它直接塞进原Android boot/system分区就认为可启动。新source image成功后，应换成配套新构建的输入并重新记录摘要，不混内核与模块。

## 已确定的布局差异

底包有效`gxlx2_p291_1g` DT列出：logo32MiB、recovery32MiB、rsv8MiB、tee8MiB、crypt32MiB、misc32MiB、instaboot512MiB、boot32MiB、system1GiB、cache512MiB、params64MiB、bootfiles512MiB、swdb16MiB、data剩余。

这只是DT声明的分区尺寸，**不是磁盘实际offset**。厂商还含bootloader/reserved/env等特殊区域和对齐；不能简单累加上表推算写盘偏移。底包多DT列表见[布局索引](evidence/aml-burn-20261129/base-dtb-layouts.json)。当前CE DT的partitions节点则是另一套CE占位命名，不能直接拿它替换烧录工具使用的厂商多DT布局。

第一版倾向保留已工作的bootloader及厂商分区结构，给CE安排内部加载路径与独立storage；最终使用哪些分区必须等读出现机MPT和env后决定。不要提前改成普通GPT，也不先覆盖原Android recovery。

## eMMC只读探测前置：Linux0053

白盒确认`drivers/amlogic/mmc/emmc_partitions.c:aml_emmc_partition_ops()`在分区处理后调用`emmc_key_init`、DTB初始化、`amlmmc_write_tuning_para`、DDR参数初始化。其中调谐写回受save_para/update条件控制，key初始化也可能修复备份；不能承诺只打开DTB就完全不写盘。

Linux0053默认关闭。仅当CPU=GXLX2、卡类型=eMMC、命令行显式`e900_emmc_probe_ro=1`时：

1. 在厂商初始化入口调用set_disk_ro并提前返回，不初始化key/DTB/DDR维护接口、不执行调谐写回，也不通过此入口重建MPT命名分区。
2. 厂商公共mmc_transfer写路径在分区切换/传输前返回-EROFS，读取仍允许。
3. 普通SD、其它CPU和未设置参数的启动路径不变；正式板DT仍禁用eMMC。

这是软件探测限制，不是硬件写保护，也不是防御root/raw ioctl的安全边界；不得在探测中用force_ro清除只读、发原始写命令或启用维修工具。ARM完整编译、eMMC控制器初始化行为和实机只读性尚待验证。探测只需暴露原始设备以备份，不承诺出现Android全部命名分区。

离线DT生成命令：

```sh
python3 e900-port/scripts/make-emmc-probe-dtb.py \
  ../trial-build295/e900-dtb295-50m-hs \
  ../aml-burn-work/emmc-probe-requires0053.dtb \
  --dtc /private/tmp/e900-wireless-dtc/dtc
```

50MHz、8位普通高速，去HS200/DDR/save_para；除了eMMC相关属性其它节点逐项一致。DT本身不保证只读，必须等包含0053的内核及显式启动参数配套使用。**未部署、未改变当前SD入口、未写eMMC。**

## 完成烧录包的执行顺序

1. 构建包含0053的decoder/image；正常DT仍eMMC关闭，先完成原功能回归。不能只拿新内核配旧SYSTEM模块。
2. 保留现SD和USB可用入口，另设探测入口，用户准备好后一次重启。核对0053日志、eMMC容量、sysfs只读状态；若未命中立即停止，不运行写入命令。
3. 读取并私下备份eMMC原始盘、boot0/boot1、MPT、env、bootloader及设备唯一信息；SD空间不足，备份传到Mac或足够大的USB，不写进Git。
4. 在完成备份后明确内部booti加载方案：从eMMC哪些分区读取Image/initrd/DTB、如何定位SYSTEM和storage；保留SD/USB前置扫描。现厂商U-Boot是否支持所需内部读命令、当前env全貌均待核查，不预先给saveenv字符串。
5. 先用可回退内部安装验证，再定最终分区镜像与image.cfg。制定MAC/key保留策略，不把本机license、账号、网络凭据打给其它机器；底包keys.conf是需审查的烧录配置，不能未经核对直接继承其行为。
6. 制作独立的首次开机storage初始化；生成每机SSH密钥，保留NTP/时区/遥控配置。只在确认可格式化的目标数据分区执行初始化。
7. 生成CoreELEC AML、再解包比对全部payload和VERIFY，明确烧录工具擦除选项与bootloader更新策略；不机械照搬Android包参数。
8. 另经用户同意才实际烧录；验脱USB/SD内部启动、冷启动、软重启、SD优先救援、显示/音频/网络及更新回退。全部通过后才去掉“未验证”标记。

当前没有向远端推送或触发构建，没有执行现机eMMC写入。

## 本轮验证结果

真实AML base检查/解包/重打包/检查/再解包及10组件SHA256比较通过；CE staged文件复制读回一致，明确选择已测50MHz非UHS DT。DT派生通过逐属性比较。47项workflow主机检查全部通过，日志见[host-checks.txt](evidence/aml-burn-20261129/host-checks.txt)，manifest见[准备清单](evidence/aml-burn-20261129/prepared-manifest.json)。完整ARM、Linux实际hwdb与实机eMMC探测不在Mac检查覆盖范围。
