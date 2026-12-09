# A4-03：hdr_flag 的默认值与真实消费者

2026-12-09；基准 `d164c5e8c9`，有效内核补丁至0067。本批仅白盒和主机模型；没有改设备、默认值或触发构建。

## 分类结论

`hdr_flag` 是元数据/画质/输出策略参数，**不是HDR2寄存器布局选择，也不决定legacy/G12地址表**。probe对精确GXL/GXM赋0xf，对其它身份（含2a）赋0x13。差异是bit2/3在2a关闭、bit4在2a开启；bit0/1相同。

不能为了“全部legacy”就机械改为0xf：那会启用额外亮度相关画质调整，而不是修正一个已证寄存器布局错误。本批没有发现该默认差异导致当前普通SDR黑屏的证据。

## 位定义、消费者和可达性

| 位 | 真实消费者 | 本板默认意义/限制 |
| --- | --- | --- |
| bit0 | `check_primaries`：选择源primaries/白点，异常元数据回退标准值 | 两默认值均启用，无差异；这不是源元数据必然正确的保证 |
| bit1 | 同函数：display mastering信息存在时选择显示primaries/白点，否则回退BT709 | 两默认值均启用，无差异 |
| bit2 | legacy `hdr_process` / `hlg_process` 的可选亮度调整片段：有mastering信息，且max_lumin在1..1200时请求对比度offset | GXL开启、2a关闭。请求位经 `video_process` 的 `calculate_contrast_adj` 生成offset，不是直接写使能位 |
| bit3 | 同片段：请求饱和度offset，默认extra_sat_lut为16/32，按元数据亮度选择 | GXL开启、2a关闭。关闭的是额外自动offset，不是禁用用户对比度/饱和度设置 |
| bit4 | `amcsc_pip.c:hdr_policy_process` 中两处HLG→HDR策略选择 | 不是未使用位；但所查媒体树唯一具名调用受 `meson_vpp_has_g12a_layout()` 保护，2a返回false，默认不进该消费者 |

完整字引用另有声明、module_param、日志，以及VDIN日志字符串中的同名文字；它们不是新消费者，不能把VDIN自己的vdin_hdr_flag当成这里的变量。

**bit4不参与当前legacy消费者，不等于legacy不能HLG→HDR。** legacy另走 `hdr_support_process`：根据sink的HDR/HLG支持、hdr_mode及force_pure_hlg决定处理方式，没有读取该bit。不能把新策略位的门禁套到另一套策略上。

## 从策略到显示：能确认到哪里

GXLX2的HDR/HLG处理函数已通过公共layout能力排除G12的early-return HDR2分支，进入legacy函数体。bit2/3片段位于 `CPU>GXTVBB && (csc_en & 4)` 的视频处理路径；本树csc_en默认0x7。这里先清请求和饱和度offset，再按flag/亮度设置。

有mastering信息时，HDR/HLG函数更早还可能单独置 `need_adjust_contrast_saturation |= 1`；如果没有走到上述片段（例如csc_en变更），不能宣称0x13让整个函数永远返回0。本批模型只验证那个可选片段，不替代所有早退/配置组合。

`video_process` 接返回位后设置 `vd1_contrast_offset` / `saturation_offset` 和VADJ latch。普通SDR分支不执行这两个HDR/HLG调整片段；公共收尾还会在无请求时清对比度offset，并按SDR转换条件处理饱和度offset。源/显示primary位又相同，因此不能仅凭0xf/0x13解释普通SDR首播/重播差异。

源被误识别成HDR、历史offset/latch没有正确应用或恢复等，是不同问题，**本批未排除**。下一批追offset到真实VADJ写入及HDR→SDR/关层恢复，不能在这里提前宣布整个色彩链无问题。SDR是否被自动转HDR由sdr_mode等另行控制，不由hdr_flag单独决定。

module_param只是可写的软件变量；修改hdr_flag本身没有专用回调强制重新执行CSC。probe还会赋默认值。因此设置一个值不等于相应硬件处理已经重新提交，本批没有进行这类设备试验。

## 实际源码模型

- 完整 `check_primaries` 与原始标准色坐标常量：48组源顺序/无效输入、显示元数据、LCD与白点组合；两默认flag在24对同参比较中结果相同。
- HDR和HLG的可选调整片段经去空白比较一致；72组亮度/元数据/flag组合，0x13片段不请求可选调整，0xf与0x1f在该片段结果相同（bit4不在这里消费）。

模型不执行完整HDR/HLG函数、HDR policy、矩阵/LUT、VADJ MMIO或像素；不能当成HDR画面通过。

证据：[消费者/条件及源码哈希](../evidence/a4-03-hdr-flags-20261209/source-evidence.json)、[模型范围](../evidence/a4-03-hdr-flags-20261209/model.json)、[原始结果](../evidence/a4-03-hdr-flags-20261209/trace.txt)。复现：`audit-hdr-flags.py /path/to/effective-kernel /tmp/e900-hdr-flags-audit`。

下一A4-04核VADJ offset/latch写入和SDR恢复；维持hdr_flag默认值，0067独立实测优先级不变。
