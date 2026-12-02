# 基于备份的内部启动分析

2026-12-02。本轮未访问盒子、未部署、未重启、未写eMMC；设备最后状态沿用上一轮，只读探测仍运行、USB三入口已恢复。研究过程在此，新用户路线不改变。

## 实际BL能力（不是借用另一个U-Boot的文档推测）

本机未修改的BL33来自已匹配的借用bootloader；gxlimg解密得到LZ4C封装，再按其128字节头解压502973→930168字节，SHA256见bl33-layout.json。版本字符串为U-Boot2015.01，2021-03-29。源码工具与私有二进制仍保留本机emmc-offline-20261202，不公开原始厂商二进制。

按0x01000000链接基址，命令表48字节结构（name/maxargs/repeat/handler/usage/help/complete）读取104个有效记录。commands-selected.json保留表偏移和真实handler；fatload、store、amlmmc、booti、bootm均有注册项。没有ext4load/ext2load/load/fatwrite注册项。表支持的read按分区名和字节offset/count接收参数，但仍必须实测成功返回及数据正确，不从命令存在直接宣布可启动。

## 优先验证的内部路径

为避免依赖不存在的ext文件读取命令，优先选择named partition read→现有已用的booti，不先更换BL或依赖未知mmc1:part含义。

候选布局：保留MPT/BL/recovery；boot分区作为Image/uInitrd/DTB原始槽，按4KiB对齐，用store read boot读取到原USB相同RAM地址；bootfiles最终改为独立label的FAT并放SYSTEM文件，data为独立label的干净ext4 storage。专用label避免与插入的USB/SD重复。**这是待验设计，未格式化任何分区，也未生成镜像。**

build297规划：Image offset0、uInitrd29077504、DTB32976896，按512字节读取对齐后32MiB槽剩520192字节。容量余量很小，后续构建重新计算；超限直接拒绝，不能静默截断或挤占recovery。参考原DT仍eMMC-disabled，不是可用于内部启动的最终DT。

scripts/plan-emmc-boot.py从原始备份解析MPT并核对该vendor校验、容量/重叠/名称，核对env CRC，仅导出引导变量白名单，读取来源绑定的payload后生成plan。它只写JSON，不生成固件或安装命令。check-emmc-boot-plan.py覆盖坏校验、重叠、重复名、容量、env隐私/CRC及负载溢出。

正式实现还缺：正常eMMC分区枚举跳过key/DTB/tuning维护写、新环境和救援先后、FAT/storage初始镜像、每机身份、更新实现。原CE更新器不能默认兼容raw boot槽，更新时必须同步flash文件与原始槽，未完成前不宣称支持普通在线更新。

## 8位失败白盒结论

官方固定内核50c8e815…的pinctrl-meson-gxl.c包含BOOT_0..7完整数据组，组bit31、clk30、cmd29、ds28；与Android旧DT的mux7掩码f0000000相符。不能将失败归因成DT遗漏4条高数据线。

amlsd_of.c在8位caps时自动补4位cap；mmc.c:mmc_select_bus_width先切8位，再通过mmc_compare_ext_csds重新读EXT_CSD检查，失败打印switch to bus width8并尝试4位。这与实机CMD8/data CRC→4位成功相符，说明失败在8位数据校验阶段；尚不能区分电气/时序/其他驱动配置，也未证明硬件不支持8位。4位50MHz已经只读复测可用，可先作为内部启动基准，不开启HS200/DDR。

## 下一次启动的最小验证已准备

本机named-read-capsule/含16KiB参考数据和脚本；read-probe-source.txt供审阅，状态PREPARED-NOT-DEPLOYED。它在U-Boot依次store read reserved/boot/system/bootfiles各4KiB，缓冲先填0xa5，和从USB加载的备份参考用cmp.b逐字节比较，然后把match/mismatch/read_error/reference_error及trial标记传给Linuxcmdline，随后走原build297的USB启动。没有store init/saveenv/format或eMMC写指令，也不依赖不存在的fatwrite。

作用是仅在无法从备份证明的“实际U-Boot命令能否正确读取目标分区”处做一次16KiB实测；不靠串口、不需要新编译。部署前仍需核对设备状态、备份入口和恢复方法。即便全部match，也只证明stage读取，不证明内部独立启动。

## 复现离线规划

```sh
python3 e900-port/scripts/plan-emmc-boot.py \
  --backup ../emmc-verify-20261202/emmc-user-first64m.bin \
  --env-backup ../emmc-verify-20261202/env.bin \
  --capacity 7818182656 \
  --payload-manifest ../aml-burn-work/build297-inputs-20261202.json \
  --output ../emmc-offline-20261202/new-plan.json
```

缺的5个官方源文件按固定commit/Git blob补齐并核对对象摘要；没有因此重新读取设备。引用来源及摘要见kernel-sources.json。
