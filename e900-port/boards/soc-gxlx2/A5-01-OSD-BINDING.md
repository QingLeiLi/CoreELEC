# A5-01 OSD 设备匹配、寄存器表和真实 CPU 判断

基准 `e0bfc11197`，有效内核补丁至0067。归档 run47465732933 的 DTB 实际包含启用的 `/meson-fb`，compatible 为 `amlogic, meson-gxl`，中断名为 `viu-vsync` 与 `rdma`。该 DTB 是已知构建的归档，实机当前寄存器和 IRQ 未采集。

| 环节 | 审查结果 |
| --- | --- |
| 设备匹配 | `osd_fb.c` 取 `of_match_node(...)->data`，复制 `osd_gxl`，再由 `osd_init_hw` 复制到硬件状态。驱动内 OSD 身份是 GXL，能力为 OSD_NORMAL、两层、NO_AFBC、支持 RDMA、无 VIU2。 |
| 寄存器表 | GXL 也复制 `hw_osd_reg_array_g12a` 的前两项。数组名并不决定硬件代际。实际 OSD1 的 CTRL、BLK0 W0、FIFO 为 VCBUS 索引 `1a10/1a1b/1a2b`，OSD2 对应 `1a30/1a3b/1a4b`。表含 MALI AFBC 字段，实际使用另受能力判断。 |
| 备份与恢复 | 初始化按设备身份选 `HW_RESET_OSD1_REGS`。恢复表的初始化与查询按 OSD 设备 CPU ID 选 old 路径，GXLX2 的全局 0x2a 不会把这几处推到 G12A。 |
| RDMA | OSD_NORMAL 加 has_rdma 设置 `hw_rdma_en`，再尝试 `osd_rdma_enable(2)`。该函数可初始化失败。已启用时 START/END 初始化为空表，再进入触发逻辑。能力位、提交和完成是三个不同观察点。 |

OSD 目录中的全局 CPU helper 具名调用共七处。GXTVBB 的 AFBC reset 保护需要精确身份兼容且为 MESON_AFBC，本板两个条件均不满足。其余六处均精确匹配 GXLX2：一处 VSYNC 超时日志，一处默认关闭的 blender-only 试验，以及四处 manager RDMA 启停、释放和就绪通知。它们保留实际身份，用于该芯片的诊断或 RDMA 时序，未发现此范围内原始 CPU 排序导致的 G12 表误选。

下一项 A5-02 核对 RDMA rearm 的发布、取消、完成顺序，以及 blank/unblank 是否正确恢复 fetch 和 blend。先复用现有启动与热插拔记录，按实际调用和寄存器落地核对。A4-07 保持存档，0067 仍是下一版的独立实机验收项。

[归档 DT 属性、源码摘录和具名 CPU 调用](../evidence/a5-01-osd-binding-20261209/source-and-dt.json)
