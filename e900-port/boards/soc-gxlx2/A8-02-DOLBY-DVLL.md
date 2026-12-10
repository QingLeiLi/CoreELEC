# A8-02 Dolby Vision / DVLL 的启用边界

2026-12-10，仓库基准 `41f52bea78`。对照有效内核 `cpu-followup-20261209/kernel`、固定 NG 用户态装配和 run47465732933 的实际镜像。

| 层 | 已核对 |
| --- | --- |
| 内核装配 | 从 ARM64 `e900-Image` 提取的 IKCONFIG 含 `CONFIG_AMLOGIC_MEDIA_ENHANCEMENT_DOLBYVISION=y` 及 `CONFIG_DOLBY_FW=y`。SYSTEM 的 `modules.builtin` 也列出 `dolby_fw`。固定审查树未包含后者源码，本批只核其构建记录。 |
| DT/probe | 分别解析实际 `dtb.img` 和预备的 `internal.dtb`，均有 389 个节点、与 8 个驱动 compatible 的交集均为空。正常 DT 流程未绑定 Dolby。成功 probe 才建立设备接口、检查固件接管并置 `dolby_vision_probe_ok=1`。 |
| 算法模块 | `register_dv_functions` 首先要求 probe 成功，再核局部 SoC 身份和 callback 表。普通解析要求 `dolby_vision_enable && module_installed`。归档 SYSTEM 含启用的 loader service 和 `dovi-loader`，文件列表无外部算法 `dovi*.ko`。NG loader 会检查用户存储、FAT 和 Android vendor，因此只凭 SYSTEM 无法排除外部文件存在，也无法把 loader 运行当作算法注册成功。 |
| 实机启动 | 对应部署归档仅见 `amdolby_vision_init:module init` 和 VOUT 模式通知，未见 Dolby probe 成功或算法注册记录。该次内核启动行无 `dolby_vision_on=1`。[原始 dmesg](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz) |
| DVLL 矩阵 | `enable_rgb_to_yuv_matrix_for_dvll` 的内核调用来自 Dolby Core3 重配置及核启用分支。Core3 刷新要求 Dolby 已开、LL、诊断位关闭以及设置变化或 reset。G12/TM2/SC2、TXLX 等核启用分支受局部身份和输出状态保护。A4-07 已证明关闭时 VD1 恢复取错值。保留候选，归档 E900 上没有这条调用链实际运行的证据。[DVLL 软件对照](A4-07-CACHE-RESTORE-REVIEW.md) |

两处独立的源码边界：

- `dv_meson_dev` 的静态初值为 0，而局部枚举 0 是 GXM。未 probe 时 `is_meson_gxm()`、`is_meson_box()` 和 `chip_support_dv()` 均为 true。算法注册仍会先被 probe gate 拒绝。内部身份查询单独使用时会高估支持；需要加固时应一起核 probe 失败和 remove 生命周期。
- `__setup("dolby_vision_on=", ...)` 在值为 `1` 时独立置位 enable 和 U-Boot 接管标志，`is_dolby_vision_on()` 随即为 true。2a 的 legacy `vpp_matrix_update` 在此条件下 VD1/VD2 都会提前跳过普通 CSC，改变局部枚举也不会清除该门控。主机编译实际的身份判断、启动参数处理及 CSC 条件，验证缺省、显式 `0`、显式 `1` 与 unknown 身份。该条件风险与 DVLL 的 VD1 恢复缺陷分开跟踪，归档启动行没有触发证据。

有效 `amdolby_vision.c` SHA-256 `959294831a404e62a7d530aad53a9a828970d54af6a13247fac98b8c76f817ff`，头文件 `da998457da3505baca284438dbf205fe2ea3e54ff94f52fe6371f6bc14097bf4`，`amcsc.c` `3a5da90f1337948caf70043d0f54871e40c422e0f091bee7e6d887ce4c677f51`。两份 DTB 和 SYSTEM 的哈希见[构建来源](../evidence/firmware-47465732933-20261206/provenance.json)与[内部 DTB 来源](../evidence/firmware-47465732933-20261206/internal.dtb.json)。

本批保留默认镜像策略，归档 E900 暂无已验证的原生 Dolby Vision / DVLL 支持。下一批 A8-03 核 HDR10+、CUVA 元数据和 legacy 信令/回退，0067 独立验收。
