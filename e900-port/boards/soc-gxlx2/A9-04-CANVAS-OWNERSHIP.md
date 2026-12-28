# A9-04 Canvas 槽位、帧交付与释放

2026-12-10，仓库基准 `0594e23cba`，以有效内核 `cpu-followup-20261209/kernel` 及固定媒体包 `60561618f2bf154c1438d3c790b625ff01f215c3` 为准。run47465732933 的两份 DTB 都让 `/canvas` 匹配 `amlogic, meson, canvas`，映射 `0xc8838000` 的 0x400 字节资源。GXLX2 与 GXL 走相同的 GXBB+ LUT 偏移（相对基址 0x48/0x4c/0x50）。这条寄存器接口不依赖 RDMA 通道号。

| 所有者 | 分配与交接 |
| --- | --- |
| 256 槽全局池 | probe 默认预留解码器 00–1a/78–bf、VDIN 26–39、OSD 40–48、显示 58–6f、PPMGR 70–77、编码器 e4–ef。全局动态 bitmap 从 0x80 开始查空位，留给 DI 等的动态申请。 |
| 解码器局部池 | `get_canvas_ex(type,id)` 在解码器静态保留区内记录 core 类型、实例 bitmap 和引用。同一类型的不同实例可以有意共用一槽，同一实例不会再次取得同槽。释放最后一个实例引用才清局部槽，全局预留仍在。该接口依赖调度与帧发布约定，单看槽号不能推定某一帧有效。普通 H.264 固定源码默认 parallel decode，使用此路径。非并行的 `get_canvas(index,base)` 则使用位置编号。 |
| DI / OSD | legacy DI 固定索引组在 probe 从全局池分配，pre RDMA 关闭时两组 pre 共用索引，post 可分两组。归档记录 DI input 为 219–221，OSD 固定槽为 0x40/0x43。普通帧归还与固定组的分配周期分开。 |
| 视频显示 | packed Canvas 帧的三槽由 `canvas_copy` 从软件 shadow 复制到显示自己的表，`canvas0Addr=(u32)-1` 则按平面描述建立显示槽；0 抑制 MIF 更新。然后经 VSYNC/RDMA 提交当前显示槽索引。软件表写入、MIF 索引提交、硬件读取和实际像素是不同观测点。 |

`canvas_config_ex` / `canvas_copy` 先验证全局 bitmap，随后由 Canvas 锁串行写 DATAL/DATAH/选择器，并读 DATAH 刷新写入。bitmap 检查和表写没有同一个锁或所有者 token，调用方要在操作期间持有槽位。正常 `canvas_read` 读软件 shadow，无锁。`canvas_read_hw` 自身也未与写者共用 LUT 锁，树内未找到正常调用者；当前采集有意用 shadow，不能扩大为 LUT 实时读回或像素证明。[普通 H.264 帧交付](A6-01-H264-CANVAS.md) [归档启动](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz)

## 主机复现的缺口

- **释放误清槽 0**。`canvas_pool_free_canvas_table` 把四个字节都解释为有效索引。TYPE_1/NV21/YUV 的未使用字节为 0，因此释放动态表会另清固定的解码器槽 0。实际函数模型确认 bitmap 从已预留变为空，`fixed_onwer` 仍为真。重复释放也继续增加 `free_num`。故障回滚同样调用此释放接口；正常连续播放尚无发生记录。
- **碎片下误报耗尽**。连续分配失败后，游标由首次进入的 `start` 推出，可反复尝试同一组合。实际函数以 32、35、38、39 四个空槽起步，NV21 一直失败；从 38 开始则立刻得到 38/39。这是空闲连续槽存在但搜索未覆盖的可复现情况。
- **非并行固定槽计算重叠**。高段装满后低段用 `canvas_index / base` 作起点。实际 `get_canvas` 在 base 2 的第 36/37 组、base 3 的第 24/25 组各共享一个平面索引。需要沿具体 codec 的 DPB 容量和非并行使用条件判定影响，不能把该结果应用到归档默认 parallel 路径。并行模型也核对了同类型跨实例共享及最后释放行为。
- **DI probe 分组回滚缺口**。组内失败后只回收当前申请的部分条目，`di_get_canvas` 在后续组失败不会释放先前已经申请的组，probe 返回错误。正常启动日志已有分配完成的证据，未观察到这次归档触发分配失败。

主机模型编译实际 bitmap 分配/释放和 decoder 槽位函数，使用模拟锁及 bitmap；`check-media-buses.py` 复跑通过。本批保留现有策略。后续应把槽 0 的保留、碎片搜索与非并行索引各自验证，重点看失败回滚、重复释放和最后一帧引用。下一 A9-05 核 SMC/BL31 调用及固件 ABI，0067 独立实机验收。

有效源码 SHA-256：`canvas.c` `560d6da850a566c69955408e72604a6c9406847658537bacfda58f1e8b9f769d`，`canvas_mgr.c` `c7c4ab3c112cc423636527e3c976b3ddf71fc990a3daef1c586566132aafc65e`，`vdec.c` `c302c977692bd8a5bfcf1a3f3225da898ee1dc84054f27e878f49b79ed556867`。

## DI probe 分组回滚复核

固定内核 `50c8e815` 应用现行补丁后，实际 `di_get_canvas` 在后续组申请失败时仍遗留此前成功组。主机按组注入失败复现。0096 回收此前成功组，并在全部申请成功后复制共享索引。保留普通模式与 E900 mode 2 的组大小。主机覆盖 pre RDMA 开关、VSYNC RDMA 有无、多解码与写回分支，逐组失败和立即重试均通过。通用 Canvas 碎片与释放回归也通过。范围限于 `di_get_canvas` 的失败回滚，ARM、整机及实际故障关联仍待验。

继续核对 `di_probe`。在 `of_reserved_mem_device_init` 前，旧实现分配失败可能返回 0、遗留设备数据，并把 `device_create` 的错误指针当成有效对象。0097 提前核对 DT 匹配，按取得资源清理 cdev、设备数据、class 和设备号，同时保留原始 errno。主机按七处早期失败逐一注入，再走正常入口，均通过。另确认 `di_get_canvas` 的调用在 reserved memory、IRQ 映射和可选 RDMA／时钟准备之后，0096 仅回滚 Canvas 组，整段后期 probe 资源清理仍待核对。 [固定内核的 device_create 合同](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/core.c)

0098 补齐 Canvas 耗尽时退出 probe 的清理。分组申请在实际 CMA 分页、IRQ 映射、RDMA 注册和时钟启用之前完成，仍用归一化后的 CMA 配置判定 mode 2；该步失败时仅在保留内存附着成功的情况下解除附着，并撤回已发布设备及对象。主机执行实际 probe 前段，覆盖附着成功和未附着、CMA 模式 1 和 2 的失败及一次正常重试。此前七处早期失败及 Canvas 分组回滚也通过。独立的 IRQ、RDMA 和时钟自身失败以及成功绑定后的解绑清理待另核对。

0099 拒绝缺失或为零的 `buffer-size`，防止稍后的可用缓冲数计算以零为除数。主机执行当前 probe，验证缺字段和零值均经已有路径回收资源，使用 `52045982509` DTB 的 `0x2fd000` 则通过，保持后续申请顺序。

IRQ 请求审查用固定源码的实际注册段注入错误。pre 请求失败后仍执行后续初始化；若启用了 post 写回，成功的 post 请求还会覆盖 pre 的 errno。`52045982509` 的实际 DTB 未声明 `post-wr-support`，因此本板默认涉及前一种路径。probe 当前在请求 IRQ 前已注册接收端，且两个 handler 进入时就读 DI 寄存器。调整请求位置前须复核 handler 可运行的最早时刻和活动门槛，再用失败注入验证没有发布 provider／启动线程、已请求中断被释放及正常分支仍有中断。当前保持原请求与 ACK 顺序，不能用该缺陷解释未采样的黑屏。

以固定内核 IRQ 实现补齐边界：共享处理器在请求成功后即可调用，`free_irq` 同步在途 handler，启用 `CONFIG_DEBUG_SHIRQ` 时移除后还可调用一次用于检查。早请求的离线候选在原请求位置才打开进入既有 handler 的门槛，释放前先关门槛，pre 或可选 post 失败均在接收端及线程发布前退出。主机执行候选实际包装函数和请求／释放逻辑，覆盖映射失败、probe defer、两个 request 失败、Canvas 失败回收、注册及释放中的模拟回调、正常 pre IRQ 分发。源码检查确认原 handler 和 ACK 代码不变。候选与对照程序保存在 `e900-port/local/whitebox/di-probe/`，待验证实际共享 IRQ 到达顺序和关机卸载后才决定是否纳入 decoder。 [固定内核 IRQ 请求和释放](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/kernel/irq/manage.c#L1537-L1554)
