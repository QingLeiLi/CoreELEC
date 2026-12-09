# A2-02：VPP_VE_ENABLE_CTRL 的 bit5 与整字写者

日期2026-12-09；仓库基准 `1147fd6190`，有效内核同 A2-01，含0067。**本批仅白盒和文档，无行为补丁、设备读写或新构建要求。A2 整体尚未收口。**

## 确认的写入入口

| 入口 | 对 bit5 的影响 | 条件与边界 |
| --- | --- | --- |
| `vpp.c:vpp_set_super_scaler_regs` | 旧代按路径更新 bit5；TXHD 使用 bit6；raw GXLX2 跳过这段 | `get_cpu_type() <= TXHD`。A2-01 已证明默认路径 GXL 清零、GXLX2 保留旧值；这是软件差异，尚非故障根因 |
| `bitdepth.c:vpp_set_datapath` | 显式清 bit5 | 注释为 SR4 在 postblend 前/后选择。`vpp_bitdepth_config` 的非10/12/122/123分支调用它；本批找到的调用者是 `amvecm` 命令解析的 `bitdepth` 分支，不能认作自动开机初始化 |
| `video.c:hist_test_store` | 整字清零 | 显式启用直方图测试、成功分配测试帧缓冲之后；不是普通播放必经入口。退出会清测试状态/释放缓冲；这里没有相对应的 VE 整字备份恢复 |
| `amdolby_vision.c:video_effect_bypass` | 整字备份、清零、恢复，可能改变 bit5 | **三个操作都受 `is_meson_txlx()` 保护**，判断来自 `dv_meson_dev.cpu_id`。该字段在 probe 由 DT 匹配数据赋值；不能按全局2a推断此分支可达。非TXLX分支走 `dv_pq_ctl`；本批未完成本板 Dolby DT/运行时启用验证 |
| `amcm.c:am_set_regmap` | 表项掩码含 bit5 时可以改；整字写同样可以改 | `REG_TYPE_VCBUS` 的 mask/value 来自表。`skip_pq_ctrl_load` 对本寄存器只保护 bit3/4，不能保护 bit5。需实际表项才能认定发生写入 |

DNLP 的 `DNLP_EN_BIT=2`；black extension/chroma correction 的局部操作是 bit3/4，不能算 bit5 写者。静态源中已按符号及十六进制地址检查，但间接地址/外部输入不受此枚举穷尽保证。

## 动态表调用链

`amvecm ioctl(AMVECM_IOC_LOAD_REG)` 在 probe 成功、`pq_load_en` 开启后，从用户态取 `am_regs_s`，调用 `cm_load_reg`；`cm_regmap_latch` 调用 `am_set_regmap` 后清对应 latch flag。另有 `amcm_level_sel` 调用内置表。

VCBUS 项可走 VSYNC 写或直接 `aml_write_vcbus_s`，取决于 `pq_reg_wr_rdma`；带掩码时先读原值再合并。**表入队、准备值、硬件实际值属于不同观测层**。当前没有证据表明某张实际生效的表把 bit5 置1；也未采到本机从正常到异常的 bit5 翻转。不能直接补一个逐帧清零写入。

## 结论与下一项

- bit5 的写入面已从单一 scaler 分支扩展到调试、动态 PQ 和带 DT 条件的 Dolby；后续快照必须带写者/调用条件，不能只比较单寄存器最终值。
- “Dolby 会整字恢复”须限定 TXLX 设备数据条件；此前仅列该函数作为可能写者的表述在此收紧。是否当前不可达仍待本板 DT 和运行时验证，不提前下结论。
- bit5 的位置含义目前来自驱动注释，缺 GXLX2 专用手册定义及硬件关联。本批不修该分支，也不改变0067单独验收顺序。
- 下一只读补本板 Dolby 设备匹配和内置/外部 PQ 表来源；运行态读值与写序必须等待同 boot 的正常/异常对照，不能拼接历史快照。

原始证据：[有效源码 SHA256、摘录、34处命名/地址引用](../evidence/a2-02-ve-control-20261209/source-evidence.json)。34是引用数量，不是写者数量或完整语义覆盖。没有新增执行代码，因此只检查证据和文档链接；ARM/设备试验未做。

寄存器和驱动说明统一维护在[参考索引](REGISTERS-AND-DRIVERS.md)。

后续：[A2-03](A2-03-VE-REACHABILITY.md)已补归档DT匹配和内置表实际内容。上述“待核”须与后续结果一起阅读，外部动态输入/当前实机值仍未决。
