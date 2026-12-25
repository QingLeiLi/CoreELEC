# E900V21C 源码基线与播放路径

当前运行和未验证项见 [状态台账](boards/VD1-VPP-CONVERGENCE.md)。下列源码入口用于查实现。

## 构建基线

| 部分 | 实际版本/来源 | 定义入口 |
|---|---|---|
| 系统与构建框架 | CoreELEC 21.3 NG / Omega，`fc61125e8900ab0c2593a29b615980ed0cd5b939` | [pins.json](pins.json)、[CLOUD.md](CLOUD.md) |
| 内核 | CoreELEC/linux-amlogic，4.9.269，`50c8e8154c5aba3c7cd8438d04dd5fdd51733e41` | [Linux package.mk](../projects/Amlogic-ce/packages/linux/package.mk) |
| 解码媒体模块 | CoreELEC/media_modules-aml，`60561618f2bf154c1438d3c790b625ff01f215c3` | [media package.mk](../projects/Amlogic-ce/packages/linux-drivers/amlogic/media_modules-aml/package.mk) |
| Kodi | CoreELEC/xbmc，`acc0fc66bc6af69c31a93c5d17e36900343263b7` | [CE Kodi package.mk](../projects/Amlogic-ce/packages/mediacenter/kodi/package.mk)；不能用通用目录中的21.2版本代替 |
| libamcodec | NG版本 `8a779caba41b163fed9ebd0df82db36dd962a9a3`，预编译专有库 | [package.mk](../projects/Amlogic-ce/packages/multimedia/libamcodec/package.mk)，来源 sources.coreelec.org；不是能完整追踪的开源实现 |
| 编译环境 | Ubuntu 22.04，linux/amd64 | `pins.json`；镜像标签未锁digest |
| 板级 | CE同内核 `gxl_p212_1g.dts` 为起点，对照Android `gxlx2_p291_1g` | [板级说明](boards/README.md)、[板级补丁](patches/linux/0003-e900v21c-usb-board.patch) |

## 参考项目

| 项目/资料 | 实际用途 | 是否成为当前CE代码基线 |
|---|---|---|
| CoreELEC/CoreELEC、linux-amlogic、media_modules-aml、xbmc | 构建、BSP内核、解码驱动、播放器 | 是，以上固定版本 |
| 本机可启动Android底包及备份 | 原厂DT、内存/保留区、遥控码、3.14符号/反汇编参照 | 板级与行为对照；没有整体替换CE内核 |
| ophub/amlogic-s9xxx-armbian | 救砖底包、外置引导、DT/eMMC经验；曾用于验证Linux可启动 | 否；Armbian能启动不证明CE硬解显示正常 |
| sormy/tvbian，`90185b682c9ab9cfd6409e65e7d05d3124fe1f4a` | 同GXLX2/P291的主线显示、解码及像素对比方法；其目标板2GB | 仅研究参考，未集成到CE4.9 |
| Zinan Zhou 2026-07-18 GXLX2 HDMI RFC、ophub #3604/#3650 | GXL显示/PHY与直接映射HDMI访问的模块区别 | 核对架构；不是当前VD1黑屏已验证修复 |
| Linux v6.18 meson DRM、ChalesYu/extdrv4openwrt、windyard/android-box-to-linux | 比较初始化/访问方式、显示排查方法 | 参考；未切换为主线DRM栈 |
| S905X Rev0.2数据手册 | MUX、同步、GEN时钟/复位位定义参照 | GXL家族参考，不能视为GXLX2完整规格 |

原始链接、适用范围及未验证部分集中在 [社区资料核查](boards/GXLX2-COMMUNITY-RESEARCH-20261121.md)。用户给出的 #2447/#1256/#1514/#939 已记录；没有逐条审计全部历史评论/附件，不能称为全部资源已穷尽。

## 从点击播放到电视的路径

下面按H.264硬解说明。箭头同时包含数据流和异步交接，不是同一线程中的连续函数调用。

```mermaid
flowchart TD
  A[Kodi VideoPlayer 解复用后的压缩包] --> B[CDVDVideoCodecAmlogic AddData]
  B --> C[CAMLCodec AddData / codec_write]
  C --> D[专有 libamcodec / amstream设备写入]
  D --> E[vdec调度 / vmh264 / 解码微码与硬件]
  E --> F[DDR图像 + Canvas描述 + vframe队列]
  F --> G[VFM路由 / amlvideo帧交接 / 可选ppmgr与DI]
  K[Kodi GetPicture / RendererAML] -->|video10 DQBUF与QBUF控制帧交接| G
  G --> H[amvideo VSync取帧并提交寄存器]
  H --> I[硬件 VD1 MIF / 格式器 / 缩放PPS]
  I --> J[VPP混合]
  O[Kodi GUI / GPU / OSD] --> J
  J --> L[VENC ENCP输出]
  L --> P[HDMITX控制器与PHY / 电视]
  F -.显示Canvas侧读.-> M[amvideocap + GE2D 截图]
  L -.选定输出回环侧支.-> N[VDIN旧式输出回环 285已校准]
```

**GE2D截图不是经过VD1/PPS后的截图；VDIN不是每帧必经的显示环节。** Kodi普通截图主要覆盖GUI/OSD，不能据此判定硬件视频平面内容。VD1、格式器、PPS在硬件内部处理像素；下面C函数主要配置寄存器，不存在能在每个函数出口直接拿到完整中间图像的通用软件缓冲。

### 逐文件阅读顺序

表中的链接跳到固定上游源码。行号用于定位上游实现，查看本项目实际构建行为时应结合当前补丁。历史审查和本地测试夹具重建见 [审查结论与复核方法](boards/AUDIT-SUMMARY.md)。

| 顺序 | 文件与关键行 | 应看什么 |
|---|---|---|
| 1 | [DVDVideoCodecAmlogic.cpp](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDCodecs/Video/DVDVideoCodecAmlogic.cpp)：Open 95、AddData 410、OpenDecoder调用500、AddData调用509、GetPicture 541 | 格式选择、H.264码流转换、压缩包送入CAMLCodec；GetPicture返回CAMLVideoBuffer标识及时间信息 |
| 2 | [AMLCodec.cpp](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDCodecs/Video/AMLCodec.cpp)：codec_write 635/693、OpenDecoder 1861、codec_init 2172、OpenAmlVideo 2221附近、AddData 2415、ReleaseFrame 2581、DQBUF 2632、GetPicture 2654、SetVideoRect 2790 | libamcodec调用边界；`/dev/video10`帧编号/PTS交接；窗口位置和显示控制。ReleaseFrame是QBUF交接，不应只按函数名理解为释放图像内存 |
| 3 | [RendererAML.cpp](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/VideoRenderers/HwDecRender/RendererAML.cpp)：Configure 51、AddVideoPicture 100、RenderUpdate 185 | Renderer调用ReleaseFrame、SetVideoRect、PollFrame；硬解路径不是把每帧YUV上传到OSD纹理再输出 |
| 4 | [amstream.c](https://github.com/CoreELEC/media_modules-aml/blob/60561618f2bf154c1438d3c790b625ff01f215c3/drivers/stream_input/amports/amstream.c)：video_port_init 644、vbuf_write 1185、vframe_write 1213、open 1706、ioctl 3891；[vdec.c](https://github.com/CoreELEC/media_modules-aml/blob/60561618f2bf154c1438d3c790b625ff01f215c3/drivers/frame_provider/decoder/utils/vdec.c)：create 1129、connect 2199、init 2390、core_thread 3489 | 输入口、stream/frame两种喂数方式、解码实例和异步调度。具体走哪种write取决于实际设备节点/模式，不能凭multi实例名称推定 |
| 5 | [h264_multi/vmh264.c](https://github.com/CoreELEC/media_modules-aml/blob/60561618f2bf154c1438d3c790b625ff01f215c3/drivers/frame_provider/decoder/h264_multi/vmh264.c)：post_video_frame 2919、prepare_display_buf 3275、vf_peek 4295、vf_get 4329、ISR线程6634、ISR7531 | 本次实例是ammvdec_h264-00，应读这个multi驱动，而非只读h264/vh264.c。关注Canvas、type、尺寸、display_q及VFRAME_READY通知；像素解码还涉及微码/硬件 |
| 6 | [vframe_provider.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/common/vfm/vframe_provider.c)：vf_peek 483、vf_get 499；[vfm.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/common/vfm/vfm.c)；[amlvideo.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/video_processor/video_dev/amlvideo.c)：vf_get 159、QBUF549、DQBUF571 | VFM是按名称连接provider/receiver的队列网络。amlvideo DQBUF从上游取帧、QBUF把q_omx推进q_ready并通知下游。必须读实际运行时map，不能假设永远是decoder直连amvideo |
| 7 | [video.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/video_sink/video.c)：video_vf_get 1262、ext_get_cur_video_frame 1436、primary_render_frame 4168、vsync_isr 6723；同文件6507调用primary_render_frame、6641调用vpp_blend_update | amvideo接收、PTS/VSync时序、当前帧切换、每帧配置提交。1436是GE2D取当前显示Canvas的旁路入口 |
| 8 | [video_hw.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/video_sink/video_hw.c)：vd1_path_select 671、vd1_set_dcu 780、vd1_mif_setting 1768、config_vd_pps 4340、vpp_blend_update 4829、set_layer_display_canvas 5332、layer_swap_frame 5480 | 本次最值得对照的配置区：legacy/G12分支、Canvas0、GEN/GEN2、Y/C位置及格式、PPS与blend。函数名不是实际像素取点；寄存器经VSync/RDMA提交也有时序区别 |
| 9 | [hdmi_tx_video.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/vout/hdmitx/hdmi_tx_20/hdmi_tx_video.c)：hdmitx_set_display 940；[hdmi_tx_hw.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/vout/hdmitx/hdmi_tx_20/hw/hdmi_tx_hw.c)：PHY1904、config_hdmi20_tx 4632、set_hw5464；[reg_ops.c](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/media/vout/hdmitx/hdmi_tx_20/hw/reg_ops.c) | 输出模式、PHY和控制器寄存器访问。这里是配置输出端，不是每帧用户态调用 |

`AMLCodec.cpp:2170` 的 `decoder ppmgr amlvideo deinterlace amvideo` 只在 `STREAM_TYPE_SINGLE` 分支设置，不能把这一字符串直接当作multi实例本次播放的已确认完整路由。ppmgr、DI可能旁路或参与，需结合实机map与帧type判断。这里刻意保留该未核对边界。
