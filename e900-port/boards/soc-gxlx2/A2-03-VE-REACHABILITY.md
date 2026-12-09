# A2-03：Dolby 匹配与内置 PQ 表的实际内容

2026-12-09；基准 `923a0c7162`，有效内核与 A2-02 相同（补丁至0067）。仅白盒；没有访问盒子、改寄存器、改默认行为或触发构建。

## 本批收敛结果

1. **已部署构建的 DTB 没有匹配 Dolby 驱动的节点。** 解析归档 run47465732933 的真实 DTB，共389节点，SHA256 `f46664458bfc79a11dfca35a05bf4011f2d8eb66dfda1c3ffd7f175108056985`。逐一比较驱动8个 compatible，匹配为空；`/amlvecm` 和 `/meson-amvideom` 均为 okay。这是该构建的档案，不是今天运行设备的重新采样，也不代表未来所有 DTB。
2. `dv_meson_dev` 是静态存储期全局结构，源码中通过 probe 从 DT match data 拷入身份。`is_meson_txlx()` 读的是该结构。**这份 DTB 的正常 DT probe 路径不会选择 TXLX 备份/清零/恢复 VE 寄存器的分支**。单独设置 `dolby_vision_enable`（包括 U-Boot 命令行）不等于填入 TXLX 身份。本批不把“没有节点”扩大为整个 Dolby 模块绝不执行任何函数，也未排除外部代码修改内存等非正常路径。
3. **本批覆盖的内置 PQ 表不写 VE 控制寄存器。** 用 C 编译器处理实际结构体、寄存器头和原始表初始化：14个声明、31个表实例、1506个 length 范围内条目，直接 VCBUS 无 `0x1da1`。622个 OFFSET_VCBUS 条目再经实际 `reg_helper.h:offset_addr()`、raw CPU=0x2a 计算，仍无 `0x1da1`。这些数量包括声明长度内的零项，不是1506次有效硬件写入；主机检查不是硬件执行。

## 表覆盖范围与来源

| 表来源 | 本批覆盖 | 调用入口及限制 |
| --- | --- | --- |
| `amcm_regmap.h` | cmreg_lever1/2/3、optimize、enhancement；sr1reg_sd_scale/hd_scale/cvbs/hv_noscale | 前五个经 `amcm_level_sel`；SR表经 amve 的缩放/设置逻辑。没有 VE 目标不证明所有 SR 地址都适用于本芯片 |
| `reg_default_setting.h` | cm_default、cm_default_legacy、sr0_default、sr1_default | `cm_init_config` 已经通过 `meson_vpp_has_g12a_layout` 选择 legacy CM 表；`sr_init_config` 另行提交 SR 表，其硬件可达性留给 A3 |
| `pattern_detection_bar_settings.h` | colorbar_vpp_settings 全数组 | 当前各实例 length=0；CVD2 表由独立 TVAFE 入口处理，未混算成 VPP 表 |

实际编译的是提取的完整表初始化器；编译器解析宏和默认补零，不用文本中“没搜到符号”代替表内容。offset 函数和范围判断从有效源码提取，CPU谓词只模拟本批需要的 raw GXLX2；未证明所有CPU等价或硬件响应。提取器只覆盖上述具名结构体，不宣称整个内核所有动态表已穷尽。

## 仍然开放的动态入口

- `AMVECM_IOC_LOAD_REG` → `cm_load_reg` → 六个缓冲之一 → `amvecm_video_latch` → `cm_latch_process` → `cm_regmap_latch` → `am_set_regmap`。`amvecm_regmap_set` 校验 length、复制表、设置 latch flag。外部表的 addr/mask/value 可以与内置表不同；尚无运行时实际内容，不能排除。
- `pattern_detect_add_vpp_setting_table` 可替换 pattern 的 VPP 表指针；当前内置彩条表为空不代表替换后仍为空。具体外部注册者/运行时表未证明存在。
- 显式 `bitdepth` 调试命令、`hist_test` 仍是独立写者；不能把它们当普通播放自动初始化。

因此，A2-02 中 Dolby/PQ 的**条件未知项得到缩小**：当前归档 DT 不选择 TXLX；已覆盖的内置表不会改变 VE bit5。剩余 bit5 故障关联没有阳性证据，不能为此增加逐帧强制清零，也不能宣布它是黑屏根因。

## 下一步与验收顺序

行为验收仍只有 A1/0067 的新构建默认 DI/重播。等待期间转 A3-01，只读核对 SR 初始化/提交/关层访问是否使用相同的能力保护，特别是 `sr_init_config` 与视频层关闭路径；发现独立缺陷时再制定最小修改及对照，不与0067混测。bit5运行时关联保留未决，只有新的同boot正常/异常证据才提高优先级。

证据目录：[a2-03-ve-reachability-20261209](../evidence/a2-03-ve-reachability-20261209/)。`dt-match.json` 保存所有 compatible、驱动匹配和 DT hash；`source-evidence.json` 保存调用链与有效源码 hash；`tables.json` 保存每项 type/addr/mask/value 及映射地址；`actual-tables.c` 是生成的主机输入。复现：

```sh
python3 audit-tables.py /path/to/effective-kernel /tmp/e900-pq-audit
```

该脚本不访问硬件，失败会先移除旧 tables.json，避免误读上轮通过结果。生成 C 的绝对 include 指向生成时的有效源码，迁移机器后需重新运行脚本生成，不能直接沿用旧 include 路径。
