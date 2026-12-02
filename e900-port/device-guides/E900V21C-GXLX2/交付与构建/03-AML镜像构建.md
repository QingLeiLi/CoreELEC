# AML烧录镜像：已实现的构建与最终集成路径

## 先区分两种成果

当前已有真实Android AML解包→重包→校验→再解包，10组件逐一相同；也有新WOL FIP单独重包。**两者都不等于CoreELEC完整AML。** CoreELEC内部Image/DTB/initrd/SYSTEM/storage启动路径、分区设计与首次初始化还未实机闭环。

## 当前构建输入：不再绑定 build295

开发构建端使用 scripts/aml-inputs.py 将已有来源记录与 USB 镜像元数据绑定为 AML 输入清单，再传给 prepare-aml-workspace.py。Image、uInitrd、SYSTEM、DTB 必须匹配同一次构建的 fat_readback 与来源记录；不能用运行时 DTB 覆盖冒充原始构建。清单记录 commit/run、四文件摘要与来源文件摘要。它是本地来源核对，不是签名认证或硬件验收。

以下以已保存 build297 为例，仅生成研究制作输入，不生成新用户线刷包：

```sh
python3 e900-port/scripts/aml-inputs.py \
  --provenance ../trial-build297/provenance.json \
  --usb-metadata ../trial-build297/CoreELEC-Amlogic-ng.arm-21.3-Omega_devel_20261129122949-E900V21C-USB-TEST.img.gz.json \
  --image ../trial-build297/e900-Image297 \
  --initrd ../trial-build297/e900-uInitrd297 \
  --system ../trial-build297/SYSTEM297 \
  --dtb ../trial-build297/e900-dtb297 \
  --output ../aml-burn-work/build297-inputs-20261202.json

python3 e900-port/scripts/prepare-aml-workspace.py \
  --base ../firmware-candidates/e900v22e-e900v22d-inspection/E900V22E-YYFROM.img \
  --packer ../aml-burn-work/tools/aml_image_v2_packer \
  --payload-manifest ../aml-burn-work/build297-inputs-20261202.json \
  --output ../aml-burn-work/prepared-build297-manifest-20261202
```

输出须为新路径。后续新构建使用自己的同套文件和来源记录，不沿用示例297文件。provenance.json 的格式为 `{"commit":"完整40位提交","run":Actions运行号,"files":{"原文件名":{"bytes":文件大小,"sha256":"摘要"}}}`；该记录来自保存的构建来源，不是工具自动证明的源码身份。暂存输出保留 ce_source、input_manifest_sha256、NOT-FLASHABLE 与 final_burn_image=null。

## 历史工具命令（仅兼容复现）

从仓库根运行（需本地材料）：

```sh
python3 e900-port/scripts/prepare-aml-workspace.py \
  --base ../firmware-candidates/e900v22e-e900v22d-inspection/E900V22E-YYFROM.img \
  --packer ../aml-burn-work/tools/aml_image_v2_packer \
  --payloads ../trial-build295/payload \
  --board-dtb ../trial-build295/e900-dtb295-50m-hs \
  --output ../aml-burn-work/new-review-workspace
```

这个命令是**历史build295准备流程**，不是最新版系统生成命令。仅 legacy --payloads 路径仍固定SYSTEM295/e900-Image295/e900-uInitrd295/e900-dtb295；新构建应使用上面的 --payload-manifest，不把297/新版本改名冒充295。当前输出ce-payloads-NOT-INTEGRATED和NOT-FLASHABLE，manifest.final_burn_image=null，这是正确的限制。

## 底包组件映射

| AML条目 | 原组件 | 最终处理 |
| --- | --- | --- |
| USB/DDR | DDR.USB，49152字节 | 保留该板已工作的DDR训练链；不套别板 |
| USB/UBOOT | UBOOT.USB | USB烧录代理，需与板/底包匹配 |
| PARTITION/bootloader | bootloader.PARTITION | 保留已验证BL2/BL31/BL33；WOL候选是否纳入须专项验收，不默认启用 |
| dtb/meson1 | 原13板多DT容器 | 烧录时决定厂商分区/板匹配；不能直接用USB运行DTB覆盖 |
| PARTITION/boot | Android boot容器 | 明确选择“CE boot image直接bootm”或“eMMC FAT bootfiles＋booti”；需实际env/支持命令证明 |
| PARTITION/system | Android ext4 | 最终SYSTEM SquashFS不能未经启动参数适配直接替换；确定目标文件系统/读法 |
| PARTITION/recovery | Android recovery | 初版保留可恢复入口，是否最终替换需单独测试 |
| logo | 原开机图 | 可保留；与最终系统功能无直接关系 |
| conf/keys、license | 原MAC等烧录配置 | 每机独立策略，不把开发机MAC/HDCP/账号复制给别机 |
| conf/platform | 原平台配置 | 审查实际工具参数，不默认继承为CE配置 |
| data/storage（新设计） | 需明确创建 | 只在目标数据区首次初始化；每机UUID/SSH钥独立 |

## 当前内部加载候选（开发者）

备份中实际BL33的命令表确认store/amlmmc命名分区读取与booti，无ext4load；优先沿用现有booti，通过命名原始boot槽读入Image/initrd/DTB，避免依赖ext文件加载或猜mmc分区号。bootfiles拟FAT承载SYSTEM文件，data拟独立ext4 storage，使用与外置介质不同的label。需要相应的新环境与更新器；这是设计，不是可刷成品。

运行plan-emmc-boot.py可从MPT/env备份和匹配输入清单重新计算slot；build297仅余约508KiB，新构建必须重新检查。最小U-Boot只读对照已完成：4个分区的offset0/4KiB与备份逐字节一致；长读/非零offset及内部启动仍待测。[执行结果](../../../boards/evidence/emmc-named-read-20261202/README.md)。见[离线结论与精确容量/验证方式](../../../boards/evidence/emmc-offline-20261202/README.md)。

## 正常访问源码进展（2026-12-02）

0059已实现显式MPT RO/RW分支：读取/验证既有分区并枚举，跳过厂商key/DTB/调谐/DDR维护，默认USB DT不变。4位50MHz DT派生工具已补齐。仅主机验证完成，下一新decoder+image先做MPT RO实机；现build297不能配新MPT DT启动。见[源码契约与验证边界](../../../boards/CONTROLLED-EMMC-MPT-20261202.md)。此进展仍是开发研究，不改变新用户直接取得最终AML的交付路线。

## 最终AML按此顺序落地

1. 先验当前新image在USB上的功能，记录稳定release候选run/commit/sha。修完无线/蓝牙恢复、timer残留，给WOL明确支持级别。
2. 2026-12-02已实读MPT（36MiB、17项）、CRC有效环境和前64MiB备份；完整盘/boot区域独立备份及写入回退仍需完成。见[实机证据](../../../boards/evidence/emmc-probe-20261202/README.md)。
3. 只读访问已实测通过：8位切换失败后以4位49.8MHz读取，O_DIRECT复读一致；正式DT仍禁用eMMC。下一将稳定配置/分区暴露落实为可控的正式访问，0053提前返回不是可写storage实现。
4. 实读env已有SD→USB→eMMC脚本顺序，但fatload mmc 1没有明确分区号；bootfiles当前为ext，不能当FAT入口。仍需决定并实测内部加载与SYSTEM/storage挂载，保留救援优先；不要从环境字符串直接判启动通过。
5. 在单独内部安装候选上完成脱USB/SD冷启动、软重启、断电恢复和SD救援，之后固定分区表与首次初始化策略。
6. 以新CE payload manifest制作每个分区镜像，组成最终image.cfg；可以保留原DDR/UBOOT/recovery，替换已验内部boot/system并新增明确storage镜像。
7. AML工具执行以下**通用容器步骤**；只有第6步layout已完成才是最终CE包：

```sh
# FINAL_COMPONENTS与FINAL_CFG必须来自已验内部布局；目前不存在该成品目录。
PACKER=/path/to/aml_image_v2_packer
"$PACKER" -r FINAL_CFG FINAL_COMPONENTS CoreELEC-E900V21C-RELEASE.img
"$PACKER" -c CoreELEC-E900V21C-RELEASE.img
"$PACKER" -d CoreELEC-E900V21C-RELEASE.img READBACK_DIRECTORY
```

逐一比对解包组件SHA256、数量、VERIFY、分区边界和身份策略，再在测试机器实际线刷。工具-c只校验容器，不校验驱动/启动/硬件。不能用旧Android“擦除bootloader/flash”选项未经验证地套到新包。

8. 最终才生成正式release manifest、摘要、物料表和刷机说明；在第二台匹配硬件上从纯安卓/未修改env状态复现。通过之后才能删掉“研究/候选”标记。

## 本轮BL研究包的区别

已写本机的WOL FIP候选只修改约716KiB启动区，不包含CoreELEC系统；新机器不自动刷它。参考[BL部署记录](../../../boards/WOL-DEPLOYMENT-REVIEW-20261201.md)。原包实际容器2096640字节，占eMMC用户区前2MiB中的512字节之后；不要将它当“偏移512后再写完整2MiB”。当前最终AML尚无可给新机执行的bootloader更新命令。
