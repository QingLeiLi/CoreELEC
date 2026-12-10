# A6-01 普通 H.264 微码、Canvas 与帧交付

固定外置媒体 `60561618f2bf154c1438d3c790b625ff01f215c3`。核对本地来源清单和四个媒体文件哈希。现有媒体补丁没有改 `vmh264.c`，CPU 匹配、固件日志和 VLD DMC 的改动位于共享文件。[归档日志与主机对照](../evidence/a6-01-h264-20261210/source-log-canvas.json)

## 实际 IPTV 走的路径

run47465732933 归档同一次初始化在 268.513–268.520 秒依次记录 `ammvdec_h264`、`VDEC_TYPE_FRAME_BLOCK`，`mmu_enable=0`、`double_write_mode=0`、`is_used_v4l=0`，以及 VFM 提供者 `vdec.h264.00`。查表选中的本地微码是 format=15、`g12a_h264_multi.bin`，来自 `video_ucode.bin`。这是普通 H.264 多实例帧输入，经 VLD/VDEC 输出到 VFM。名称里的 G12A 来自媒体固件选择。

| 环节 | 源码与观察边界 |
| --- | --- |
| 驱动匹配 | `vdec_create` 根据调度端口和 FRAME 标志选择 `VDEC_TYPE_FRAME_BLOCK`；设备名表选 `ammvdec_h264`。media/0001 显式匹配板级 CPU 2a，VPP 的 legacy helper 不参与媒体 CPU 身份。 |
| 微码 | `vh264_init` 请求 `VIDEO_DEC_H264_MULTI`。库过滤会拒绝 CPU 标签新于当前 CPU 的条目，并按格式处理版本优先级与单独固件优先级。日志确认本次命中 G12A 标签。运行阶段的 `amvdec_vdec_loadmc_ex(..., "mh264", ..., hw->fw->data)` 本地分支消费该缓冲；已加载可复用。MMU 关闭时不请求 `VIDEO_DEC_H264_MULTI_MMU`，也不加载 `mh264_mmu`。 |
| DPB 与 Canvas | 非 V4L2、无 MMU 路径分配连续 Y/UV 缓冲，UV 从 Y 基址加 `mb_total << 8` 开始。宽为 `mb_width << 4`，Y/UV 高分别为 `mb_height << 4` 和 `mb_height << 3`。普通 `vdec_init` 提供默认 32×32 Canvas，`vmh264` 通常接收该值，存在显式配置覆盖；本次归档没有同帧 block mode 读回。无 MMU 不意味着线性布局。 |
| 2a 与 GXL 的实际差异 | `config_decode_canvas` 对 Y/UV 均调用 `canvas_config_ex`，再提交 `ANC0_CANVAS_ADDR + canvas_pos` 的 Y/U/V 索引。2a 因 `>=0x28` 还为两个平面各提交一次 DOS 索引 `0x005` 的 `VDEC_ASSIST_CANVAS_BLK32`，包含写选择 bits11/8、布局值从 bit10 起和 Canvas 索引。这段写入会在首次配置及上下文恢复再次执行。VLD DMC 独立由 media/0003 为 2a 选 bit13，不能从 Canvas 的 G12A 条件推断 DMC 也需要 bit21。 |
| 帧交付 | 无 MMU 分支把相同 packed Canvas 索引放到 `vf->canvas0Addr/1Addr`，普通非 V4L2 输出为 NV21。隔行输出另设场类型/顺序，准备完成后可显示帧进 `display_q`，再发 `VFRAME_EVENT_PROVIDER_VFRAME_READY`。接收端通过 get/put 消费，put 在返回最后引用时更新 DPB 输出状态。实际日志显示 PPMGR 注册为 DI 的上游，驱动选择、输出队列、DI 收帧和可见画面是四个观察点。 |

[vmh264 固定源码](https://github.com/CoreELEC/media_modules-aml/blob/60561618f2bf154c1438d3c790b625ff01f215c3/drivers/frame_provider/decoder/h264_multi/vmh264.c#L2029-L2087)

## 已证与待验

主机抽取实际 `config_decode_canvas` 和 `spec2canvas`，对 GXL、G12A、GXLX2 各测 8 组普通 Canvas 条件。相同输入的 Canvas 配置和 ANC 值一致，GXLX2 与 G12A 都追加两次 assist 写。模型用假寄存器/Canvas，覆盖无双写编译路径，验证提交的地址和值，不测硬件响应。

同一归档构建的默认 DI 故障可见首个提交后完成位变化而对应 IRQ 未进入。切旁路后的 CCTV-1 有帧统计前进及用户画面确认。两个场景样本有不同频道，不能拼成同一帧逐级快照。当前证据支持保留普通 H.264 的混合能力选择。若要判断 assist 写是否必要，应在同一流、同一微码、相同 DI 旁路和已校准采集下比较首个 vframe 的布局、ANC/Canvas 与新鲜像素，仅变更 assist 提交；目前无足够证据发起该试验。[历史 DI 和旁路对照](../evidence/firmware-47465732933-20261206/DI-BLACK.md)

下一批 A6-02 审 H.264 MMU、双写和 HEVC 辅助通道的选择与生命周期。0067 独立验收顺序不变。
