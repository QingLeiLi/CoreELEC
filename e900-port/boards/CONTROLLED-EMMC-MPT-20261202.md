# 受控eMMC MPT访问：源码已实现，未部署

日期2026-12-02。目标是在保持现有USB系统和raw只读探测不变的前提下，给内部CE提供正常分区枚举/存储访问。当前盒子仍是e027c22f/build297、原USB入口、eMMC-disabled DT；这轮未访问或更改设备。

## 模式契约

| 条件 | 行为 |
| --- | --- |
| 无新参数 | 默认不启用新分支；原厂路径保持不变，正式USB DT仍禁用eMMC |
| e900_emmc_probe_ro=1 | 0053原始只读盘，早返回、不解析MPT；优先于同时给出的MPT参数 |
| e900_emmc_mpt=ro | 限GXLX2/eMMC：只读读MPT、校验每项、枚举分区，主盘与新子分区软件只读 |
| e900_emmc_mpt=rw | 同上，显式允许正常块访问；不自动格式化/写数据，不运行厂商维护初始化 |
| 错误参数/其它CPU或卡 | 不激活新分支；不能把错误参数当只读保证 |

RO是用户主盘/子分区的软件只读，不包含boot0/1或root原始控制接口，不是硬件写保护。RW允许正常块写入，不是分区范围ACL；部署它需明确目标与回退。本次仅提供源码，没有执行RW启动或任何写入。

## 调用路径与失败处理

0059在0053之后追加，early dispatch使MPT模式直接返回自己的结果：

`set_disk_ro(1) → 分配表 → claim/read原MPT/release → 校验全部条目 → 删除旧内存别名 → 按RO/RW建立原有MPT分区 → return`

读取采用已有mmc_read_partition_tbl，兼容本机vendor校验；补充01.00.00版本、数量、名字/NUL/字符集、512对齐、非空、容量/溢出、重复名字和交叠校验。表有效前不删除旧别名。中途失败清理部分新别名/表，主盘只读；错误不会落入旧维护路径。已经注册过的表不允许重复枚举。

不会调用emmc_key_init、amlmmc_dtb_init、amlmmc_write_tuning_para、amlmmc_ddr_init，也不创建旧aml_store维护class。不会重建/修复MPT，已有布局就是输入，不用DT占位分区名替代实盘表。成功的pt_fmt保留供原分区/proc查询使用。

原厂实现从buffer分配处到结尾逐字节保留；0053 raw优先级保持。vendor mmc_transfer写路径在raw RO、MPT RO或MPT尚未成功就绪时返回EROFS。真实通用块策略/uevent时序仍需ARM与实机确认，不以主机mock代替。

## 4位50MHz DT派生

make-emmc-probe-dtb.py新增--mode raw-ro/mpt-ro/mpt-rw和--bus-width。MPT默认4位，历史raw模式默认8位；父节点bus-width与子caps一致，取消父DDR/HS200声明及子caps2，save_para=0。除白名单eMMC属性外逐节点不变。

```sh
python3 e900-port/scripts/make-emmc-probe-dtb.py \
  /path/to/NEW-BUILD-board.dtb /path/to/new-mpt-ro.dtb \
  --dtc /path/to/dtc --mode mpt-ro
```

RO/RW两份4位DT的二进制相同；访问方式由**内核和明确的cmdline参数**决定，文件名不决定权限。JSON记录源/输出摘要与所需0059和bootarg。

**不能把MPT DT配现有build297启动。** 297只有0053，不识别新MPT参数，可能进入旧vendor路径。后续部署须确认新Image确含0059设置入口/日志，再成套配DT和e900_emmc_mpt=ro；不能仅换DT。派生DT不是原USB构建的相同DT，进入最终AML时须记录派生来源，不能冒充fat_readback原件。

## 已完成验证

- 0053+0059实际补丁后C函数：GNU89/99，Wall/Wextra/Werror及声明位置警告通过。
- 24组模式/CPU/卡型/raw优先级；真实17项MPT几何；坏名字/版本/数量、交叠/越界/整数溢出；分配/读表/部分枚举失败和重复打开；RO/RW写入口状态。
- 原raw probe主机测试通过，所有Linux/媒体/无线补丁按固定源顺序应用、decoder安装器及默认策略检查通过。
- 使用现有源码本地编译DTC，真实派生raw8/MPT4 RO/RW，逐属性比较通过。产物仅保留本机emmc-managed-20261202，不部署。元数据见[evidence](evidence/emmc-managed-20261202/checks.json)。

## 下一步（优先RO，不写数据）

1. 用户构建decoder+image，包含0059；兼容工具链继续复用，正常USB镜像仍使用禁eMMC的默认DT。
2. 以新构建的DT派生4位MPT RO入口，旧USB入口备份；一次可恢复启动。
3. 验guard日志、17分区的名字/offset/size/ro；只读内容与已有备份比对，不格式化、不清RO、不读写RPMB/boot区域。
4. RO通过后才定可回退RW/内部文件系统和raw boot/environment镜像实现；全盘备份与具体写授权另行处理。完整内部启动、更新器与AML尚未实现。
