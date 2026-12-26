# A4-07 矩阵与 LUT 缓存恢复补审

2026-12-09，以有效内核补丁至 0067 的源码为准。基准文件哈希、74 处 LUT 调用参数已归档。[调用清单](../evidence/a4-07-cache-restore-20261209/lut-callers.json)

## 调用条件与恢复结果

| 路径 | 源码证据和结论 |
| --- | --- |
| DVLL 关闭后恢复 VD1 | `amcsc.c:2781–2872` 保存 `vd1_on_backup`，开启时把 VD1 设为 OFF，关闭时却取当前 `cur_vd1_on`。先前 24 组主机序列已证实状态丢失。Core3 的更新入口 `amdolby_vision.c:3232–3239` 要求 Dolby 已开启、低延迟、诊断位关闭，且配置改变或重置。另有 Dolby 开关分支。归档盒子 DT 无匹配 Dolby 节点，普通 SDR/IPTV 未有该路径执行的证据。 |
| 矩阵显式重载 | `amvecm_matrix_process:8482–8511` 通过 CPU、CSC 和显示模式检查后才消费 `reload_mtx`，向 `set_vpp_matrix` 传 `NULL, CSC_ON`。系数数组保留，但 OSD/POST/VD1 的当前表指针被置空，POST/VD1 软件使能设为 ON。重载 OSD 后若发生 Dolby 的 OSD 关闭与恢复，`enable_osd_path:2750` 会备份空指针、写入 bypass 表，再用空指针提交已有缓存，原表无法经这次备份恢复。若在激活 DVLL 后重载 POST，下一次 DVLL 更新会据空指针误认为首次进入，重记备份。现存候选仅纠正 VD1 恢复取值。 |
| RGB LUT 拷贝 | 四段蓝通道拷贝误查 R 参数。74 处直接调用中，57 处传三通道表达式，17 处明确传全空，未发现直接传混合空值的调用。数字按源码统计，未预处理配置，也未把表达式当作运行时指针有效性的证明。此前 64 组边界模型支持独立修复，默认播放关联未证。 |
| 反向 EOTF LUT | 第五种 LUT 的入参合同不同。`set_vpp_lut:3318–3326` 在启用时解引用 `r[0]`，把它作为 HLG 命令字并消费该标志。五处固定 selector 的上层分支明确传全空加 `CSC_ON`（5882、5950、6189、6251、6518），通用 `reload_lut` 也包含该项，无需经过 Dolby。5882/6189 限 GXTVBB/TXL，5950/6251 落在外层 GXTVBB 及更早回退路径，6518 落在 HLG 回退路径并要求 `sdr_process_mode` 非零。显式重载入口的 CPU/CSC/模式检查没有排除 2a，故 GXLX2 也存在静态可达的空指针缺陷。默认 SDR 播放触发尚未见证据。本轮仅静态核对，未触发该分支。 |
| TXLX OSD OETF | `amcsc.c:3115–3169` 在启用时把缓存三通道乘 4 后打包，全部传空的重载会再次乘 4，直到新表覆盖。GXLX2 落在另一分支，只把原缓存复制到 OSD shadow 的输入结构。这是 TXLX 的重复重载缺陷。 |

## GXLX2 提交和观察边界

- **视频矩阵与 LUT**。矩阵使能 helper 从 `VPP_MATRIX_CTRL`（`0x1d5f`）直接读取 VCBUS，缓存 POST、VD2、VD1、XVYCC、OSD 的使能位。写回时用缓存覆盖该组位，经 VSYNC API 提交。视频 EOTF/OETF 另有直接控制位写与 VSYNC 表写。启用视频 RDMA 且句柄有效时 VSYNC 写进入软件表，否则走直接写。软件使能、控制位写入、系数提交与硬件完成应分开观察。
- **OSD 矩阵/EOTF/OETF**。2a 的 setter 先填 `hdr_osd_reg`。板上 OSD 按 GXL 设备数据分发，`osd_get_hw_reset_flag` 读取软件矩阵 bit0、EOTF bit31、OETF bits31:29，或消费一次关闭边沿。仍需备份有效且 OSD RDMA 已启用。普通 OSD 表提交备份项，单独的 reset RDMA 句柄处理 `VIU_SW_RESET` 和色彩恢复。默认 `rdma_hdr_delay=0` 时复制 current 到 shadow，再按 shadow 控制位排入各表和控制字，设置触发线后调用 `rdma_config(..., 1 << 6)`。显式延迟模式可在提交后推进 shadow/display 副本。reset RDMA 回调为空，普通 OSD IRQ 也不能替代 reset 表完成。可对照的控制寄存器是 `1a90/1ad4/1adc`，本轮无同批队列、完成或新鲜像素数据。

下一步在 A5-02 追 reset RDMA 普通表与独立句柄的发布、取消和完成。反向 EOTF 单独登记，修复时需明确空参数是保留现有曲线还是选择默认曲线，并对照显式 HLG 命令和关闭路径。现有 DVLL/RGB 候选仍在证据目录，ARM 和实机待验证。0067 的独立验收顺序照旧。

## 2026-12-27 现行 decoder 复核

反向 EOTF 的空参数缺陷已由 Linux 0074 处理。按固定源码应用当前 decoder 的 `amcsc.c` 补丁链，启用时仅在非空参数携带 `INVLUT_HLG` 时替换缓存中段并消费命令字。NULL 重放现有三段曲线，首次启用用静态初值，显式 HLG 之后再传 NULL 则重放 HLG 中段。关闭只写控制位，不消费待用的 HLG 命令或替换缓存。这与通用 `reload_lut` 传 NULL 的用法一致，无需追加补丁。 [Linux 0074](../../patches/linux/0074-vpp-allow-partial-lut-reloads.patch)

主机测试从有效源码提取实际分支和四个数组，用寄存器记录桩校验首次 NULL 启用、带命令关闭、显式 HLG 启用、NULL 关闭以及再次 NULL／零命令启用。三段共 65 个条目逐项对照，检查 HLG 命令消费与 latch/enable 写入。实际 RDMA 提交和色彩输出仍属实机验收。 [可复跑主机检查](../evidence/a4-07-cache-restore-20261209/check-inverse-eotf.py)
