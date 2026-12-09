# A5-02 OSD RDMA 发布、完成与开关层

2026-12-09，依据有效内核至 0067。[源码哈希和历史启动日志摘录](../evidence/a5-02-osd-lifecycle-20261209/source-and-boot.json)

| 环节 | 核对结果 |
| --- | --- |
| 启动发布 | `osd_rdma_enable(2)` 先准备私有 DMA 表与 START/END，再请求 CH3 自动 VSYNC 触发。2a 总线未就绪时只登记一次待办状态，由 `codec_reg_register_ready_notifier` 连接到 codec 总线发布；注册也会补调用一次。回调在 OSD 锁内检查 active、pending、页地址与范围，再调用原 manager API，读回只校验 CH3 触发/方向/增量字段。待办在配置或拒绝之前即消费。 |
| 普通 OSD 提交与完成 | `update_table_item` 在锁内追加到私有表，检查 reject 后更新 END。此路径的准备和 IRQ 记录归 OSD 自己的 batch，独立于 manager 的一般表提交记录。manager 在状态位命中时先记自己的完成，再调用普通 `osd_rdma_irq`。后者记录 OSD batch、唤醒 OSD 等待者、重整表，再处理 OSD reset。OSD batch 标签覆盖同一准备窗口，`fb_blank` 的等待并未绑定到某一条写或 sequence。 |
| 色彩 reset 表 | 本次历史启动注册 reset handle 2、普通 OSD handle 3。备份刷新落入普通表，复位和色彩表单独走 manager `rdma_config(handle, 1 << 6)`。reset handle 的回调为空；若诊断会话选中表内地址，可用 manager 的同 handle 提交与完成事件配对。CH3 回调或计数只能证明普通表的进展。两表的 CPU 调用顺序无法确定两个硬件触发的落地先后。 |
| 停止与释放 | `stop_rdma` 与 rearm 用同一把锁，清待办并调用 `rdma_clear` 遮蔽普通和 reset 触发。clear 没有等待在飞 DMA 或 IRQ 的确认，rearm status 也可保留旧值。释放路径先取消 notifier，但 `osd_rdma_release` 在注销通道之前释放 OSD 私有 DMA 页，`rdma_unregister` 内的 clear 调用被注释，也没有同步 IRQ。源码有生命周期缺口，正常 framebuffer blank 不调用释放；内核树中也未发现 `osd_rdma_uninit` 的直接调用者。缺口登记用于后续解绑审查。 |
| blank/unblank | `osd_blank` → `osd_enable_hw` → `osd_update_enable`。本板 OSD_NORMAL 下关闭 OSD1 清 `VPP_MISC.bit12` 并清 `VIU_OSD1_CTRL_STAT.bit0`；开启先置 fetch，再置 OSD1 postblend 与总 postblend enable。关闭不清共享总开关。仅在显式 blender-only 且符合板型/层号/AFBC 条件时保留 fetch，开启仍用同一原路径。OSD2 的 postblend 位是 bit13。 |
| 共享混合位 | OSD 同时通过 `AMVIDEO_UPDATE_OSD_MODE` 上报软件镜像，mask `0x33330` 包含 OSD1/2 postblend 位。legacy `vpp_blend_update` 从 live `VPP_MISC` 合入这部分状态，有 OSD 层时保持 bit7，可能由视频 VSYNC 再提交。OSD 的通知和两次寄存器请求分别发生，确认复位/恢复须对照 OSD 表及视频侧后续写值。 |

## 旧现场记录能确认的范围

- 历史 boot `42370926-fbbc-4651-9785-0eb11f0e4551` 在 0.524 秒左右登记待办，重放前有 11 次普通 OSD RDMA restart。现有 watchdog 在缺完成时会累计并触发 restart；该日志证明等待期实际重试，单次记录未量化它额外增加多少可见启动时间。4.713607 秒重放 status 2，AUTO `120→10001a0`，当时 IRQ=0；同 boot 稍后镜像服务读到 514→521，走 already-completing。具名通道配置与后续完成均有证据。[完整启动日志](../evidence/boot-chain-20261203/current-boot.txt)
- build287 旧对照记录到 OSD1 postblend 实时位清除，回采却仍含菜单。该回采没有通过画面对 blank 的响应校准，且没有现场画面确认。保留为混合位发生变化的证据。[build287 对照](../BUILD287-VALIDATION.md)
- 无 HDMI 启动、接线后全黑已有独立记录。HDMI HPD/ready 正常时，Kodi 报 1280×720@0Hz 且应用截图全黑；只重启 Kodi 后恢复 1920×1080@60 和电视菜单。当时数据并未捕获 CH2/CH3 完整对照。[晚接 HDMI 记录](../evidence/hdmi-late-connect-20261205/README.md)

复跑 `check-osd-bus-rearm.py` 和 `check-gen3-rmw-osd.py` 均通过。覆盖源码的待发布/取消及默认关闭/试验关闭/开启分支。实机后续用固定显示器和模式、同 boot 记录软件请求、各 handle 提交/完成、`1a10.bit0`、`1d26.bits12/13/7` 和用户画面。先有菜单正常参考，失败时保留现场；无有效正常参考或无法配对 batch 时不据此判断哪一层丢失。0067 仍先验收，下一白盒切 A5-03 HDMI chip_type、访问器、PHY/PLL 和 HPD 路径。
