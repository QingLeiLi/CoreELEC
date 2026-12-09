# A3-02：PPS bit24、有效层和格式器/相位边界

2026-12-09；基准 `71e9665cf3`，有效内核补丁至0067。只读审查，不改默认行为或操作设备。此前已知位定义和格式器阴性见 [12月5日记录](VPP-MIF-PPS-NOTES.md)，本批不重复旧试验。

## 本批新增确认

### 1. 两个 last_line_fix 配置入口不等于两个有效写者

`config_vd_pps` / `config_dvel_pps` 都按 raw CPU>=G12B赋值，所以2a为true、GXL为false。但 `video_early_init` 的 legacy分支把 `glayer_info[0].pps_support=true`、`[1]=false`；`vd_scaler_setting` 在 support=false时直接返回。`proc_vd_vsc_phase_per_vsync` 同样先检查本层pps_support。

因此在当前板级默认legacy合同下，VD2不会仅因为flag=true就提交 `VD2_SC_MISC`。`config_dvel_pps` 还无条件设置sc_top_enable=false；该配置本身不是额外启用缩放的证明。外部修改设备数据/能力或切非legacy后需重新判断。

### 2. VD1启用/旁路/恢复的写法已确认

- top启用时，从新值构造 `VPP_SC_MISC + misc_off`，按flag加入bit24，再提交整字。bit24为 `VPP_PPS_LAST_LINE_FIX`；定义来自video.h，不是本板手册的独立认证。
- top旁路时，只清 `VPP_SC_TOP_EN_BIT=16`，不会主动清bit24。旧bit24可留在寄存器里，但缩放top已关闭；不能单看bit24=1就声称PPS仍在工作。
- 再启用时重新构造整值，bit24由当次flag决定，没有“只置1而永不清”的提交代码。相同软件参数下正常→旁路→正常会恢复相同SC_MISC，不能把稳定存在的bit24称为已发现的重播残留根因。
- GXL与GXLX2在本批相同参数/相同legacy能力条件下，启用SC_MISC的差异仅bit24。**这只隔离了软件差异，不证明GXLX2该位正确或错误**；仍缺对应硬件行为证据。

### 3. 格式器已有阴性，逐场相位写者本身不按CPU排序

`vd1_set_dcu` / `vd2_set_dcu` 的额外fmt_ctrl bit29仍保留。此前191–194单独跳过该写后仍黑，结论范围见旧记录；不重新安排同一试验，也不把它提升为永远正确。

`proc_vd1_vsc_phase_per_vsync` / `proc_vd2_vsc_phase_per_vsync` 选择 `vpp_phase_table[输入类型][vout_type]` 中的phase/repeat_skip，并按滤波bank配置doubleline；函数体没有按CPU ID分发。相同输入参数应产生相同写值，但参数生成、表索引范围和各格式的实机相位正确性未因此被排除。常规 `coeff` 选择中GXL与2a也同属非GXTVBB/TXL/TXLX回退分支，不能只凭数值大认定两者滤波分支不同。

### 4. 找到需要独立评估的上游策略差异

`video_early_init` 调用 `vpp_bypass_ratio_config`：GXL设125，GXLX2落默认205。这个值不是寄存器布局标志，而是速度估算策略。当前 `vpp_process_speed_check` 的422分支把它放在分母，较大值在其它条件相同时会降低估计负载；不能按“205比125大”反推更容易跳行。

该函数可返回VSKIP/HSKIP；调用者增加skip计数并重新计算滤波参数。因此实际分辨率、输出时序、DI/压缩类型、时钟和强制skip开关都可能影响最终结果。下一批要完整核这个调用链和条件，不能直接改成125，更不能把它与bit24合成一个泛legacy开关。目前没有证据表明该策略就是黑屏原因。

## 本批主机检查

提取完整 `config_vd_pps`、`config_dvel_pps` 和两个scaler的SC_MISC实际写入块，使用固定头文件宏进行C99/-Wall/-Werror编译。128个数值CPU × 两层 × 普通/增强配置 × 两组输入尺寸 × 四组pre标志 × 两组初始bit24 × 正常/旁路请求/恢复三阶段，共24576条软件记录。

48对GXL/2a普通VD1同参记录中，SC_MISC差异限bit24；整字提交时差值恰为bit24。legacy VD2/增强配置全部无SC_MISC提交。其它CPU仍使用**合成legacy支持条件**，不代表那些芯片的真实默认配置。模型不包含系数RAM、phase运算、像素、时钟或RDMA执行，也不证明硬件输出正常。

证据：[源码及哈希](../evidence/a3-02-pps-control-20261209/source-evidence.json)、[模型说明](../evidence/a3-02-pps-control-20261209/model.json)、[原始记录](../evidence/a3-02-pps-control-20261209/trace.txt.gz)。重跑 `audit-pps.py /path/to/effective-kernel /tmp/e900-pps-audit`；脚本和生成C均在同目录。

## 结论/下一批

PPS bit24保留为**硬件能力待证候选**；本批不为其新增排除2a的行为补丁。默认有效写者已缩到VD1；旁路残值与真实top启用分开记录。下一A3-03审速度估算/skip参数生成，之后再转A4背景色与色彩路径。0067仍先做独立新构建实测，无新增构建要求。
