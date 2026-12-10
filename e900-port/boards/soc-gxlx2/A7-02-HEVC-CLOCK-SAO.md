# A7-02 原生 HEVC 时钟、MMU 和 SAO

固定媒体 revision `60561618f2bf154c1438d3c790b625ff01f215c3` 与 media/0001–0004。此次对照使用 run47465732933 的归档 DTB，以及单独标明的 build294 实机日志。设备未重新采样。[源码指纹、DTB 与实机日志摘录](../evidence/a7-02-hevc-pipeline-20261210/source-clock-sao.json)

| 环节 | 核对结果 |
| --- | --- |
| 前端时钟 | 归档 DTB 的 `/mesonstream` 提供 `clk_hevc_mux`，没有 `clk_hevcb_mux` 或 `clk_hevcf_mux`。2a 小于 SC2，前端选择 `clk_hevc_mux`。media/0002 把 2a 加入共享时钟管理器的 CPU 注册表。build294 日志证明前端实际读取为 498→664 MHz，随后有 HEVC 首帧输出。 |
| 后端时钟误分发 | `clk.h` 用 CPU 顺序比较注册 HEVCB；`vdec_power_ctrl.c` 的 generic/legacy 两套路径用同类判断切后端 gate。两者仍调用后端提频，`source_changed` 也会更新后端速率。归档打印 `clk_hevcb_mux` 获取失败、后端 0 Hz 和关停引用计数 −1、−2、−3。实际 `hevc_back_clock_off` 无条件递减，并把 `clock_real_clk[VDEC_HEVC]` 前端缓存项清零。主机模拟证实这两个软件副作用。日志未证明负计数导致过当次丢帧或黑屏。 |
| 原生 HEVC 的 MMU | `ammvdec_h265_probe` 默认在 GXL 及更新族开启，已有 force 配置另行处理，和 H.264 需要显式 force 的规则不同。2a 在 MMU 开启路径提交到 `HEVC_ASSIST_MMU_MAP_ADDR`，页表容量仍走低于 SM1 的 4K 档，`0x1200×4` 字节。picture 按压缩 body 计算页数，完成路径依据 SAO 使用页数回收尾部，仅双写模式单独处理。build294 的 `g12a_hevc_mmu.bin` 和首帧日志支持保留这套 MMU 路径；未保存同帧页表寄存器读回。 |
| 双写实际状态 | build294 的 `double_write_mode=8192` 是策略 `0x2000`。源码只有宽大于 3840 且高大于 2176 才转换成 1/2 双写，否则转换为 0。因此这次 1280×720 Main10 使用压缩输出，不能用它验收线性双写，也不能把参数非零报成已启用双写。 |
| SAO 与 DBLK | `config_sao_hw` 将 `HEVC_SAO_CTRL1[1:0]` 设置为压缩、双写或两者输出，同时设置格式/字节序。实际 RMW 保留 bits15:14，未在此强制行对齐。另有 `HEVC_DBLK_CFGB[9:8]` 的压缩/双写选择，2a 因 `>=G12A` 仍提交，高于等于 1280 宽会加 pipeline bit4。两个位置写入是程序行为，不能据此给未经实测的 2a 线性输出下结论。 |

## 已区分的候选与验收

- **后端时钟**。缺失 DT clock 与负计数有本项目证据。后续修复应覆盖注册、上电/下电和速率更新三个入口，保留已经工作的前端。验证别的 SoC 和真实存在的后端依旧对称启停。这个修复与 A7-01 DMC 四入口候选各自验证，不借本轮时钟证据修改 MMU/SAO。
- **SAO 行对齐**。TVBian 的 H96 Max M20/主线线性输出报告说明这两位具有芯片差异。我们的 CE 样本走压缩输出，现有源码的 RMW 保留字段。若未来要调，先固定同一帧源、微码和可重复双写配置，记录 stride、Y/UV 地址及新鲜输出。没有直接依据在 CE 上追加行对齐写入。[社区参考](../GXLX2-COMMUNITY-RESEARCH-20261121.md)
- **主机覆盖**。抽取真正的模式策略、活跃 SAO RMW 与 back-off helper。4,224 组参数覆盖四个 CPU ID（0x21、0x24、0x27、0x2a），验证 SAO 对齐位保留及压缩/双写使能，并确认未配对 back-off 计数可降至 −3。模拟使用假时钟和寄存器。它没有运行 ARM、验证页表 DMA 或观察硬件画面。

A7-01 DMC 候选已经具备独立主机准入证据，留作下一媒体构建的单项候选。后端时钟归入另一待办。下一白盒 A7-03 从 VP9 节点、微码和输出布局开始。0067 实机验收继续独立。
