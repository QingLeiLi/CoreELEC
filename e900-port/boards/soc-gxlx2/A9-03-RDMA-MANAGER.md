# A9-03 共享 RDMA 提交、完成与取消

2026-12-10，仓库基准 `3815d7c349`，有效内核取自 `cpu-followup-20261209/kernel`。归档 run47465732933 的两份 DTB 均以 `amlogic, meson, rdma` 匹配 RDMA v1、8 位触发字段和共享 IRQ。2a 的全局 CPU 比较在 probe 中把通用表设为 16 页，不能用这个判断推导其寄存器使用 v2。

| 消费者 | 归档及运行合同 |
| --- | --- |
| 视频 VSYNC | 通用表 handle 1、65536 字节。首次配置跳过 RDMA，其后准备表与 IRQ callback 重装下个 VSYNC。可选 LINE 通道注册已屏蔽。 |
| OSD reset / 普通 OSD | handle 2/3 分别登记 4096 字节通用表。reset 使用通用队列，普通 OSD 另有私有 DMA 表，自己写 START/END，再由 manager 自动触发配置。共享寄存器 conflict 扫描看通用 `reg_buf`，不包含 OSD 私有表。CH3 有完成不能代替 CH2 reset 表完成。[OSD 路线](A5-02-OSD-LIFECYCLE.md) |
| DI / VDIN | 部署日志的 DI handle 为 0，当次 DI pre 未注册 RDMA 通道。启用时 DI pre 可按线上输入或手工触发。两份 DTB 有 VDIN 节点，但默认 NG 配置关闭 VIN，启用捕获诊断的构建才需另核 VDIN handle 与触发。0067 的 DI 工作中断与这里的 RDMA 完成中断是不同观察点。 |

提交的正常顺序为软件队列 → DMA 表 → START/END 与触发 → `RDMA_STATUS` 完成位 → 回调 → ACK。软件 trace 按 handle 配对并在回调提交下一批之前结束旧标签。硬件没有每次提交的 cookie，重提交通常会取消前一软件配对，不能证明旧批已经排空。manual 模式用实际通道 0，调用方的非零 handle 软件标签不会自然等同于 CH0 完成。溢出可能直接重放软件队列，寄存器或图像变化不能单凭发生时间归给 DMA。现有 watchdog 由视频和 OSD 共用，达到阈值后重置整块。既有主机检查复现了健康 OSD 清计数可掩盖 video stall，并通过独立 video retry 与 OSD rearm 检查。[实机归档](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz)

## 已核对的接口缺口

- **共享寄存器状态**。`rdma_check_conflict` 查空位用的是外层竞争通道索引 `i`，写入却用 `k`。主机重放实际函数，证实查空始终对应错误索引，可覆盖现有记录或漏掉另一通道。通道 staged 表出现重复地址时，扫描从最旧项开始。另在 `rdma_read_reg` 中，命中 conflict 且本通道没有 staged 命中时，已提交表还可以覆盖该返回值。对共享 `VPP_MISC` 等应逐写者定优先级，不能把任一缓存读取直接当 live 状态。
- **取消和返回值**。`rdma_clear` 消掉 trace 配对、掩蔽触发并清写计数，保留 `rdma_item_count`，也未等待已启动 DMA 或清除待处理 IRQ。主机重放 clear→正常 config，旧 staged 项会重新进入 DMA 表。单独的非法触发选择会消耗 staged 表、返回 1，却未发出硬件提交。VSYNC 的计数和重试逻辑把非零值视为有效，另需区分 -1、0、1。已知默认调用使用具名合法触发值。
- **释放和回收**。`rdma_unregister` 的 clear 被注释，释放 DMA 表后才在锁内清 op；IRQ dispatch 可能仍观察旧回调，manager remove 也没有成对释放共享 IRQ。两条路径均没有排空屏障。默认 `keep_buf=1` 即使保留了旧 staging buffer，再注册时仍走重新分配，可覆盖原指针。普通 OSD blank 及历史启动 watchdog 未走解绑；当前无法把这些释放缺口和默认黑屏关联。

主机编译实际 conflict/read/clear/config 函数，以受控队列和模拟 MMIO 覆盖上述取值、重新提交和无硬件提交分支；`check-video-rdma-watchdog.py`、`check-osd-bus-rearm.py` 均通过。未做 ARM 重建、实际取消/解绑或新实机采样。本批保持现有策略。后续分开验证共享寄存器、取消契约和 teardown；下一 A9-04 核 Canvas 共享分配、配置与出队所有权，0067 继续独立验收。

有效源码 SHA-256：`rdma_mgr.c` `12bb777be656965f74da456c84456ef600e60ff0e9a9cb2e07649520f3b61254`，`rdma.c` `5369e98b1951885953899c5f53c1e9e4797b77df930b0a0904f0024aa6dba2e5`。[DTB 与部署来源](../evidence/firmware-47465732933-20261206/provenance.json)
