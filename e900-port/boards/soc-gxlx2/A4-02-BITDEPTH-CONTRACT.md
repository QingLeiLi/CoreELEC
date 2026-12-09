# A4-02：混合位宽、转换配置和继承状态

2026-12-09；基准 `faf3f25643`，有效内核补丁至0067。仅源码和主机模型，没有读取当前设备、修改默认配置或触发构建。**本批定位配置来源，尚未认证DATA1的硬件格式。**

## 新确认：不能从默认内核路径算出唯一混合位宽

`amvecm` probe在 `init_pq_setting` 之前另有位深初始化，不能只看后者早退就断言没有其它配置。实际精确名单是：TXLX调用12bit_datapath2；TXHD调用10bit_datapath1；G12A/G12B调用12bit_datapath_g12a。**GXLX2不命中，GXL也不命中。**

GXLX2默认 `video_hw_init` 进入延迟配置；固定写入清单没有 `VPP_DAT_CONV_PARA0/1`，也没有GXM那组 `VIU_MISC_CTRL1[23:16]` / `VPP_DOLBY_CTRL` 设置。opt-out旧初始化的这些模式写也仅限精确GXM；2a只写另一背景寄存器DUMMY_DATA等。

因此就本批覆盖的入口而言，GXLX2保留这些模式字段的既有值，**不能当作内核已经把它们置0、固定8位或固定10/12位**。既有值可能来自bootloader，也可能来自其它先行写者；没有跨阶段快照，不能指定一定由谁留下。上游VD1 MIF的8/10bit输入模式也不等于postblend有效位宽，不能直接决定DATA1打包。

## 寄存器合同：源码能证明的部分

以下均为VCBUS索引；字段含义来自固定驱动的helper/注释和status输出，不是独立GXLX2规格书认证。

| 地址 | 源码字段/接口 | 证据边界 |
| --- | --- | --- |
| `VIU_MISC_CTRL1=1a07` | bit16/18：core1/2 bypass；17/19：VD2/OSD2 enable；20/22：core1/2 extend；21/23：VD2/OSD2 extend | helper说明extend仅在相应Dolby core bypass时有意义；0为低端补2个0，1为高端补0。单看extend位不能判定整条链有效位宽 |
| `VPP_DOLBY_CTRL=1d93` | bit0由skip_pps写；bit1由skip_eotf_matrix3写；bit2由skip_vadj2_matrix3写；12为dither enable；14为dither mode | helper/status描述0丢高2位、1丢低2位。名字中有Dolby不代表只有Dolby模块能写此寄存器 |
| `VPP_DAT_CONV_PARA0=1d94` | `[29:16]` pre_u2s；`[13:0]` pre_s2u | helper编码0=bypass/NULL，0x2000=相应U12→U10或U10→U12转换，0x800=相应U12↔S12偏移；上下字段方向不同，不能只读整字猜格式 |
| `VPP_DAT_CONV_PARA1=1d95` | `[29:16]` post_u2s；`[13:0]` post_s2u | 字段写法同上，但处于不同位置；没有证明它单独决定DATA1的解释 |
| `DOLBY_PATH_CTRL=1a0c` | 另一套路径选择 | 与1d93不同。不能将关层/延迟初始化对1a0c的写入当作1d93已被初始化 |

`eight2ten` 的TXLX特例读取 **1d94低16位**，比pre_s2u helper的14位字段还宽；仅在精确等于0x800或0x2000时乘4。这是一个具体厂商判据，不是通用“读para1即可判断背景位宽”的规则。GXLX2完全不执行该特例，三个分量仍仅换槽，详见A4-01。

## 初始化之后的写者与恢复条件

1. **显式调试入口**：`amvecm debug` 的 `bitdepth` / `datapath_config` 调用本文件helper。`vpp_set_datapath` 甚至整字写PARA0/1。部分模块参数只改变这些函数将来使用的软件值，不代表写参数就立刻更新硬件；不能把代码里存在10/12位profile认作本机默认已经执行。
2. **模式helper的地址选择正确区分了身份**：`vpp_vd1_if_bits_mode` / VD2对应函数仅在精确G12A/G12B选G12 GEN_REG3，GXLX2选legacy地址。这里没有因为2a>=G12而选错表，暂不改它。
3. **Dolby备份/恢复**：enable_dolby_vision路径中，PARA0/1备份和关闭恢复受局部 `is_meson_txlx()` 条件限定；PPS bypass另有TXLX package962E条件。A2-03归档DT无Dolby匹配，正常DT probe不会选中TXLX设备数据。但其它Dolby写入仍需按实际功能和局部身份逐项审，不能把此结论扩成整个模块无任何写者。
4. **OSD**：所查AFBC开层代码写VIU_MISC_CTRL1的 `[15:8]=0x90`，与本批extend/bypass字段 `[23:16]` 不重叠。OSD备份条目也有自己的掩码；后续A5仍需核恢复，不从共享寄存器名断言互相覆盖。
5. **普通CSC/PQ/外部表**：这几个模式寄存器的本批具名引用主要在bitdepth/Dolby；未发现普通amcsc具名直接写。动态表/间接地址未穷尽，不据此宣称无其它写者。`hdr_init`本身登记数据指针并创建debugfs，不能按名字算成位深寄存器重置。

## 主机模型检查

实际提取probe位深选择块、旧video_hw_init的GXM模式块、四个u2s/s2u字段helper及两个VD IF mode helper。512组CPU/初始值组合中，GXLX2不选profile，所查四个模式寄存器保持种子值；80组转换检查验证只改变目标14位字段；32组MIF选择检查确认2a与GXL地址一致，与G12A不同。

寄存器与profile子调用均为替身；其它CPU选中profile后，模型不执行其真实子调用，因此**不报告其它型号最终寄存器等价**。旧初始化块是opt-out路径，不代表本机默认执行；默认延迟路径按有效源码另审。正反种子仅证明软件不覆盖，不是当前设备读数。

证据：[源码/写者引用](../evidence/a4-02-bitdepth-20261209/source-evidence.json)、[模型与字段结果](../evidence/a4-02-bitdepth-20261209/model.json)、[原始记录](../evidence/a4-02-bitdepth-20261209/trace.txt)。复现：`audit-bitdepth.py /path/to/effective-kernel /tmp/e900-bitdepth-audit`。

## 收口与下一步

没有新增已证行为缺陷；背景色硬件合同仍受继承状态限制。今后确需校准背景时，应在**同一boot和固定显示模式**关联1a07、1d93/94/95、VD1 GEN3、blend路由、DATA1实际落地及新鲜颜色像素；只读某一个寄存器不足以决定格式。该组读取必须满足已有总线/有效帧保护，不开放任意地址接口，也不在今天盲测。

不强行加一个GXL位深profile，不改RGB打包函数。背景接口问题保留为显式功能待验；下一A4-03查probe的 `hdr_flag` 默认差异（GXL=0xf、2a=0x13）及真实消费者、SDR路径影响，先分清软件策略和寄存器布局。0067独立实测仍优先。
