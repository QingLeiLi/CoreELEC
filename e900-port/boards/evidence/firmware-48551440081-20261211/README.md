# eMMC 构建 48551440081 的 HDMI 热插拔和 IPTV 取流

2026-12-11。源码 `39434f743d`，系统版本 `20261210130407`，boot `b3368491-bcec-4388-8718-5669209baf10`。内核、initramfs、板 DTB 和 SYSTEM 成套更新并读回，旧组备份到 `/storage/e900-validation-48551440081/backup`。保留用户配置和 ENV。软重启后从 eMMC 启动，无 HDMI 时 Kodi 等待显示能力约 60 秒，随后启动且 JSON-RPC 返回 pong。

## HDMI 热插拔

| 内核启动后秒数 | 观测 |
| --- | --- |
| 635.228 | HDMI 插入事件 |
| 635.351–635.438 | EDID 解析、VIC16 配置、HDMI 接收端识别 |
| 637.203–645.766 | `kodi-aml-hdmimonitor.service` 触发的 Kodi 停止阶段 |
| 645.887–647.494 | Kodi 第一次重启，PID 4973。AML 窗口路径已初始化 EGL，检查分辨率 16 后 `eglCreateWindowSurface` 返回 `EGL_BAD_ALLOC`，进程退出。 |
| 649.642–652.654 | systemd 自动重试，PID 5029。检查同一分辨率 16，Mali-450 GLES 初始化成功，提交第一个 GUI 帧。 |

两个退出点均有 `osd_release open_count=1`，这一时段未看到同期内核 OOM/CMA 分配失败。首帧时间是软件提交点，电视物理亮屏时间未量测。后续白盒对照同模式下 Kodi stop/destroy 与 AML/fbdev/Mali 的 native window 所有权、fb0 引用、EGL surface 与缓冲区的创建/释放顺序。复现时按 PID 抓取第一次失败和紧随的成功，定位实际失败的 ioctl 或分配返回值。单条 `open_count` 或 EGL 返回码不足以区分资源生命周期和分配失败。

## IPTV 播放失败

同 boot，IPTV Simple 加载 181 个频道。开机后热插拔重启的 Kodi 在 08:18:36 自动打开 CCTV-1 高清 `rtp://239.3.1.129:8008`。建立 demux 等待约 30 秒后报 `OpenDemuxStream - Error creating demuxer`。后续在 eth0 和 wlan0 同时绑定各自地址加入上述组播，6 秒各收 0 个包。

当前 eth0 `192.168.31.11`、wlan0 `192.168.31.102`，两个接口都在普通家庭 LAN。此前接光猫 IPTV 专口的阳性对照，eth0 获得 `192.168.1.5` 并收到同频道数据。接回已验证的 IPTV 网络后先重复收包，再做隔行 DI 和画面验收。本次卡在输入阶段，未取得 0067 播放结果。

### 接回 IPTV 专口后的首播

用户接回 IPTV 专口，仍为同一个 boot。eth0 重新获得 `192.168.1.5`。固定 CCTV-1 从 eth0 实收 3258 个包、4,326,624 字节（4 秒）。静音从 PVR 打开 channelid 44，确认启动 H.264 硬解。保留 `bypass_all=0`，短时开启限流 DI trace 后恢复原值。

- uptime 1103.706828：首提交 seq1，ready0，`intr=812c0000`。
- uptime 1103.713272：约 6.44 ms 后收到首个完成 IRQ，完成位为 3，`intr=812c0003`，高位 mode2。
- 后续提交 seq2–4 的 ready 递增到 3，采样寄存器持续为 mode2，trace 内 timeout=0。两次 IRQ 计数读数由 1 到 126，CCTV-1 仍在播放。

这确认该频道默认 DI 路径首帧中断到达和连续交付。电视实见画面、另一隔行频道、Stop/Play 与退出回菜单仍待确认。

### 电视实看异常

用户报告 CCTV-1 持续蓝、灰、红闪烁，端到端画面验收失败。在同 boot、同频道原播放中只读采样，约 2 秒内 H.264 frame count 7010→7112，drop/frame/hw error 各保持 15，DI pre_irq 6756→6856。HDMI 启动播放时从 1080p60 切到 1080p50（VIC31），采样时 HPD/ready=1、12-bit YUV444 SDR。播放初期内核另有 H.264 帧序号丢失日志。计数和 HDMI 就绪只证明各阶段仍在推进，像素正确性待验证；本轮无同步下游像素快照。

下一对照先保持同一频道、默认 DI、色深和色彩格式，只比较 1080p60 与当前 1080p50。需用户在电视前确认并授权，记录实际模式、画面和解码/DI 计数。如果两个模式均闪，再按阶段取源节目和 SoC 输出证据。此次未重播、改模式或改寄存器。

### 同一播放的 60 Hz 对照和像素采样

经用户确认，将活动中的 CCTV-1 从 1080p50 改为 1080p60，保持 12-bit YUV444 SDR、BT.709 和 DI bypass=0。约 3 秒内解码帧 10528→10691、pre_di IRQ 10186→10345，错误均保持 19。用户确认仍然闪蓝、灰、红。当前两种刷新率均复现，播放器没有重新开启频道。

同一播放继续采样。并行收取 5 秒源节目 RTP，4168 个 MPEG-TS 包，序号未见跳变。Mac 对采样开头等到 H.264 参数集后软件解码，后续取得正常 CCTV-1 节目图像。通过现有 `/dev/amvideocap0`/GE2D 同步读取四张显示 Canvas，均返回 state=300、源尺寸 1920×1080、不同时间戳及摘要。四张均为清晰、有正常颜色且不同时间的节目画面，其中两张与源样本的节目场景一致。采样点在 VD1/VPP 之前，没有同帧的电视采集，也未覆盖每一帧；只证明采样窗口内 Canvas 交付了正常画面。源流、四张 Canvas、解码联系表和 60 Hz 状态留在本地此次构建的归档。

下一个单变量实机对照是保持 1080p60、YUV444 和当前 CCTV-1，比较 12-bit 与 8-bit。在当前画面仍复现且用户可观察时执行，并读回实际色深、模式及 HPD，避免把未生效的设置计作结果。若对照无变化，按 VD1/VPP、HDMI TX 和接收端逐段收集像素证据。

### 8-bit 对照及源码边界

同一频道、同一 boot、1080p60 和默认 DI 保持原样。通过既有 attr 接口切换 12→8-bit，读回 YUV444、SDR、BT.709 未变。期间解码 20148→20266、DI pre IRQ 19554→19659，三项解码错误计数均保持 31。用户确认仍闪，色深单变量对照未改善。

实机 VFM 的活动路径为 `vdec.h264.00 → amlvideo → ppmgr → deinterlace → amvideo`。内核源码 `amvideocap_capture_get_frame() → ext_get_cur_video_frame()` 取 `cur_dispbuf`，从活动 VD1 MIF 的 `vd_if0_canvas0` 取 Canvas 编号，再由 GE2D 读取对应像素。四张正常视频抓帧因此约束的是 **经过 DI、已交给 amvideo 的显示缓冲**；没有经过 VD1 正常取数、格式转换或 VPP 混合，不能拿来证明这些级别正确。活动读回 `video/test_screen=0`、`display/bist=0`，只表示两个公开测试接口未处于启用状态。现有 VPP 稀疏像素探针仍是未校准候选，本次未启动。

优先白盒核对 DI 输出格式交给 VD1 的 `type/bitdepth`、Canvas 平面/stride 与 VD1 MIF 的 GEN/GEN2/GEN3、格式控制字是否一致，然后核对 VPP 下游实际像素。0072 只影响 PQ 表写保护，不等于日志中的 Kodi VADJ1 开关直接走了该改动；0076 只改变 `rdma_clear()` 的 staged 队列计数，未证实闪烁期间重复触发。现阶段尚未确定具体寄存器或补丁责任。未继续改变运行参数。

### 修正 Canvas 定位：活动视频走 DI post 直出

同 boot、同频道的受保护 VD1 采样显示 `type=0x43800`（pre-interlace 标记、逐行输出描述、packed 4:2:2、single-plane、field），`depth=0`。实读 GEN `0x38424041` 对应 packed 4:2:2、MIF enable、未启用分平面，GEN2 `0`，GEN3 `0x33` 的位深字段为 0，符合 8-bit。当前活动 Canvas 的 stride 为 3840 字节、544 行，符合 1920 像素 packed 4:2:2 与半高场的几何，MIF luma Y0 到 539。第二与第三 plane 日志为 packed Canvas 编号的高字节 0，不能当作正在使用的独立色度平面。正常 VPP 混合使能值不作为像素结论。

现机 `post_wr_en=N`、`post_wr_support=0`；活动 `VIU_MISC_CTRL0=0x50000`。固定源码 `deinterlace.c` 的 post 路径在不写回时选择 `di_vpp_en=1 / di_ddr_en=0`，`deinterlace_hw.c` 的 legacy 配置把 `VIU_MISC_CTRL0[18:16]` 置 5 并通过 `set_di_if0_mif()` 使用 VD1 IF0 作为 DI post 的输入。正常的 GE2D 画面因此验证了**被取样的 DI post 输入场缓冲**，并没有回采最终送入 VPP 的后处理画面。VIU 路由实读纠正了上一节仅根据 VFM 拓扑作出的边界判断，DI post 本身仍在故障范围内。

同窗口的 live Canvas `cf/d5` 与 RDMA-aware shadow 交替。由于 legacy DI post 会更新 VD1 IF0，而且快照未绑定 DI post 的 field parity 与实际提交批次，暂不能将乒乓或瞬时 live/shadow 差异定为错误。下一白盒对照 `enable_di_post_2()` / `di_post_switch_buffer()` 的三个输入 Canvas、场序、`DI_POST_CTRL` 和 `DI_BLEND_CTRL` 的实际提交与读回，再关联下游像素。不使用既有全量 dumpreg，其实现会遍历多个寄存器区，且读取结果可能来自 RDMA。原始活动快照保留在本构建日志 `iptv-vd1-live.log`。

### DI post 与视频 VSYNC 提交的白盒核对

`video.c` 在每次 VSYNC 的视频处理路径调用当前活动帧的 DI `process_fun()`。DI post 按本场缓冲的标志确定 `post_field_num`，然后走 `enable_di_post_2()`（完整更新）或 `di_post_switch_buffer()`（换缓冲）。在已确认的直出模式，`DI_VSYNC_WR_MPEG_REG*()` 经公共视频 `VSYNC_WR_MPEG_REG*()` 提交。legacy `set_di_if0_mif()` 会写 VD1 IF0 Canvas、裁剪和重复模式；在直出时保留既有 VD1 IF0 GEN，并由视频侧设定。DI IF1/IF2 用独立历史场，不能仅通过 IF0 的正常抓帧验证。上述共享写者的先后关系也说明，单次读回和软件 shadow 不适合直接配成一场。

优先补同一场的两份观测：在 DI post 写入处记录完整/快速更新分支、PTS、预期场序、三个 Canvas 及混合模式；在下一匹配的视频 VSYNC 用固定安全寄存器读回 IF0/1/2 Canvas、`DI_POST_CTRL[29,12,8:7]` 与 `DI_BLEND_CTRL`，并记录新提交是否已覆盖旧场。已有 `e900_di_trace` 只覆盖 DI pre，现有 `dumpmif` 也没有同场配对，且无条件读另一个 IF0 地址。这一轮只追源码，未执行旧 dump 接口。验收需要区分入队、已提交、实际读回和画面，在取得该配对前不按 Canvas 编号差异修改场序或 RDMA 逻辑。

### 0077 场切换取证

新增 `0077-gxlx2-di-post-handoff-trace.patch`。沿用默认关闭的 `di.e900_di_trace`，仅在 GXLX2 legacy、单平面 4:2:2 且不走 DDR 写回的活跃 post 回调中，每五秒最多记录八次。每次先读 live 路由，确认 legacy DI 直出后才读 `DI_POST_CTRL`、`DI_BLEND_CTRL`、尺寸和 IF0/1/2 Canvas。软件请求另带回调编号、帧 index、PTS、完整更新/换缓冲、场号与混合参数。实际读取发生在本回调自己的 post 写操作之前；相邻、无丢号的 request/live 可以用于交叉核对，硬件读回仍不等于证明此前某一 DMA 批次已完成。EI-only 时 IF1/2 可能未使用，不把这些值当作必然失配。

本机用真实新增 helper 编译并检查关闭、异代、DDR 写回、格式错误、总线未就绪、路由不符和限流分支。CI 使用的通用 fixture 检查通过，VDIN 开关两套实际安装补丁均零模糊匹配通过。后续可用 `decoder / image`，两项诊断构建开关保持关闭；仅在采样窗口开启运行时 DI trace。ARM 构建与实机配对待完成。

### 本地 ARM64 单文件验证

从固定 Linux 归档重新套用 CoreELEC 实际补丁顺序，E900 补丁全部以零模糊匹配应用。采用 run48551440081 导出的 `.config`，`olddefconfig` 前后配置项完全一致。以 Apple Clang 交叉编译、LLD 执行对象重定位，`drivers/amlogic/media/deinterlace/deinterlace.o` 生成 ARM AArch64 ELF，包含 E900-DI-POST 的请求与 live 日志字符串。撤掉 0077 后对同一对象复编，比较警告，0077 未引入新警告。完整内核链接、模块打包与硬件运行待验证。

为只验证该对象，临时 Linux 副本跳过与目标无关的旧 vDSO 准备，并只给宿主工具补了 ELF 头。这些宿主适配未进入项目。原始日志、实际内核配置和对象保存在本地构建归档的 `di-single-object` 目录。

### 同频道 DI 视觉对照

同 boot `b3368491-bcec-4388-8718-5669209baf10`、现有镜像 `20261210130407`、同一 PVR 频道 44（CCTV-1 高清）、静音、1080p60 8-bit YUV444 SDR。两次均 Stop 后重播，读回实际 HDMI 格式一致。默认 `bypass_all=0` 重播后用户确认持续闪蓝、灰、红。第二次仅在停播后将 `bypass_all=1`，重播后用户确认画面正常。旁路窗口 pre DI IRQ 保持 111550，硬解继续推进。

默认异常窗口是 packed 4:2:2 半高场，`VIU_MISC_CTRL0=0x50000`，inline DI post。正常旁路窗口是解码器 NV21 场，实读 `VIU_MISC_CTRL0=0`，`GEN2=1`，输出直接取解码器 Canvas。两态取样的 `GEN3=0x33`、VPP blend `0x100054b0` 和 matrix `0x7000` 一致。旁路同时改变输入格式和路由，因此能定位到 **DI post 或其向 VD1/VPP 的交接**，尚不能区分具体寄存器或 field/buffer 错位。对照独立于 0077；未使用该诊断补丁。

给用户保留当前静音播放及临时 `bypass_all=1`，没有修改持久配置。原始回放和正常态寄存器在本地构建归档 `iptv-replay-baseline.log`、`iptv-replay-bypass.log` 与 `iptv-cctv1-di-bypass-vd1.log`。

### 0078 恢复 legacy DI post 的第三路读口

对照保留的 E900V22E Android 3.14.29 内核。CPU 级别查询直接取初始化时缓存的硬件 major ID。按本机 `0x2a` 复核厂商汇编，在完整 post 配置的 `ffffffc001749024` 阈值检查后会写 IF2 GEN/CANVAS（`0x2010/0x2011`），在快速换场的 `ffffffc001748c94` 阈值检查后也会写 IF2 CANVAS。这两条判断都包含 `0x2a`。厂商反汇编在本地归档 `di-android-reference`，没有运行厂商固件或读取其设备内存。

现有 CoreELEC 仍计算正常混合所需的第三个历史场 Canvas，但 IF2 写入判断使用折算后的 GXL `0x21`，它低于 TXL，因而同时跳过完整配置和换场更新。这是独立于 0067 中断修复的具体行为缺失。0078 将 IF2 单列为 GXLX2 能力，恢复常规配置、换场、清理及视频侧位深同步。仍使用原 legacy IF0 寄存器路由和 0067 的 mode 2。没有切换正常混合模式，也没有改变其它 SoC 的写入选择。MC 的代际条件另保留，当前复现场景 `mcpre_en=N`。

本机用固定源码和当前镜像 Kconfig 交叉编译 DI 与视频三份 ARM64 对象，未运行整包构建。上机保持 `bypass_all=0`，先用 CCTV-1 复查画面，再用 0077 核对正常混合时 IF2 Canvas 是否跟随请求更新、停止时是否关闭。此次尚未实证修复了彩闪，旁路仍只用于观看。

### 现有内核上的单场插值阳性对照

同一 boot、现有镜像、CCTV-1 和 1080p60 8-bit YUV444 SDR。经用户确认，停止旁路播放，设置 `bypass_all=0`、`debug_blend_mode=4`（`PULL_DOWN_EI`）并静音重播。读回 `post_blend=4`、`post_ei=1`，DI pre IRQ 在一秒内增加 50，用户确认画面正常。

正常单场插值仍是 `VIU_MISC_CTRL0=0x50000` 的 inline DI post 路由，VD1 帧 type 同为 `0x43800`、depth=0，GEN2/GEN3 与闪烁态相同。三组目视结果为：默认历史场混合闪、绕过 DI 正常、启用 DI 且切单场插值也正常。用相同路由与帧格式把优先范围收窄到 DI post 的历史场输入与混合。单场插值绕开了多场运算，无法单独证明 IF2 缺失就是唯一根因。0078 的默认混合实机验收仍待进行。

临时保留 `debug_blend_mode=4` 供观看，`bypass_all=0`，没有持久化。复测 0078 前确保 `debug_blend_mode=-1`。原始记录为本地构建归档中的 `iptv-replay-ei.log` 和 `iptv-cctv1-di-ei-vd1.log`。

### 0078 实际写入函数的本地重放

从 0078 生效的固定源码抽取 `enable_di_post_2()`、`di_post_switch_buffer()`、`disable_post_deinterlace_2()`、`di_hw_disable()` 和 IF2 配置函数，在模拟寄存器组中重放完整配置→下一场→EI 单场→停播→硬件清理。抽取时只将非 IF2 的读口配置及外部控制函数替换为桩；模拟值不是实机寄存器读回。

GXLX2 在 0078 前不发出这一路的 GEN 和 Canvas 写入。0078 后首场配置 packed 4:2:2 的 IF2、写入第一个测试 Canvas，下一场只更新 IF2 Canvas 并提交新场号；两次 Canvas 写均出现在该场 DI_POST_CTRL 提交前。EI 不再排入 IF2 Canvas 更新。停播与硬件清理均关 IF2。GXL 和 TXL 的原有差异维持。重放脚本位于本地构建归档 `di-android-reference/replay-if2.py`。

实机判据仍是同一 CCTV-1 在默认多场混合下不闪、停止再播仍正常，并以 0077 核对有效场的 IF2。当前运行镜像仍使用临时 EI，没有加载 0078。

### 48732273560 上机结果

`daf77bec98` 部署至原 eMMC，运行版本 `20261211070055`，boot `3889b5ae-1153-47ee-b888-95db682e0f7e`。用户确认 CCTV-1 仍闪。取样为 HDMI 1080p50、`bypass_all=0`、`debug_blend_mode=-1`、DI post blend 5。两组共 14 对相邻 request/live，三路 IF Canvas、场序和 blend_mode 均与前一回调请求吻合。IF2 在 `d2/d8` 间更新，legacy post 路由仍为 `0x50000`。0078 恢复了此前遗漏的 IF2 写入，未解决实机闪屏。该窗口未覆盖首场完整配置，也没有确认三个 Canvas 的实际像素或 VPP 输出。

首个 5 秒 UDP 观测出现明显 RTP 序号缺口，同次播放的解码错误也曾增加，但样本不严格同步。网卡入口稍后 5 秒收 4171 包、零跳号，另一次 4 秒同步对照网卡入口与 UDP socket 都收 3334 包、零跳号及零抓取丢包。无法据此归因到网络或排除间歇输入错误。优先复用可本地播放的完整隔行样本，在同一输出模式下做默认混合与 EI 对照，避免把 RTP 连续性与 DI 图像错误混在一起。诊断窗口后 `e900_di_trace=N`，未改变播放参数。原始文件位于本地 `cloud-artifacts/48732273560` 的 `di-post-flash.log`、`transport-flash.log`、`rtp-wire-flash.log` 和 `rtp-same-window.log`。

### 本地 1080i50 单文件画面对照

同一 boot `3889b5ae-1153-47ee-b888-95db682e0f7e`。合成两分钟 H.264 MPEG-TS 移动彩色图案，1080i50、底场优先。离线严格解码通过 3000 帧，传入盒子后 SHA-256 校验通过。默认多场混合（`post_blend=5`）用户看到稳定浅蓝色。此时该文件仍正在播放，46.5 秒、硬解 1169 帧，解码错误为 0。首场和后续 IF2 Canvas 请求值已在相邻硬件读回中生效。随后同文件重播，仅切换为 EI（`debug_blend_mode=4`，实读 `post_blend=4`），用户看到彩条；31 秒时硬解 784 帧，错误为 0。两轮均 `bypass_all=0`，HDMI 1080p50、12-bit YUV444 SDR。

现场结果证明多场 DI 错误不依赖直播丢包，且 IF2 的寄存器索引已更新仍不能保证图像正确。下一阶段优先对照多场路径历史场 Canvas 实际映射、运动读口 `DI_MTNRD_CTRL` 和混合器输入；不要把更新索引当作配置或像素完整。EI 运行时模式保留，诊断已关闭。日志在本地构建目录的 `diag-local-default-blue.log`、`diag-local-ei-confirmed.log`。

### 多场运动输入与混合系数白盒对照

旧 E900V22E Android 3.14.29 的 `di_post_switch_buffer()` 在 `ffffffc001748a30–ffffffc001748a54` 读取 `DI_BLEND_CTRL`（`0x170d`）后 OR `0x01c0001f`，并合入 blend enable 和 mode。另一个分支在 `ffffffc001748b88–ffffffc001748be8` 仅更新高位。厂商的 `enable_di_post_2()` 也用分段高位写，`de_post_process()` 另有条件路径整字写 `0x81f00019`。因此 `0x1f` 对应厂商的普通换场分支，不能拿来覆盖所有模式。固定 CoreELEC 源码 `register.h` 标明 `[7:0]` 是 `kdeint`；同一文件的低五位没有独立命名。CoreELEC 的配置和换场函数均只写 blend enable、mode 与滤波控制，浅蓝窗口八条硬件读回均为 `0x81f00000`。这是已核实的寄存器行为差异，厂商固件上没有同片画面对照，系数差异尚未证实致因。

历史场和运动图仍有两个可直接核对的边界。默认模式以 `dup[1]/dup[0]/dup[2]` 提供 IF0/1/2，运动读口取 `dup[2]` 的另一张 Canvas。pre 通过 `DI_MTNWR_X/Y/CTRL` 写该缓冲类型（索引在低八位），post 通过 `DI_MTNPRD_X/Y` 与 `DI_MTNRD_CTRL[15:8]` 读；厂商普通换场的 `ffffffc001748b34–ffffffc001748b4c` 使用相同读口和字段位置。1080i50 无裁剪时作用域应为 1920×540，运动 Canvas 每行至少 960 字节，存储四位/像素，历史 packed 4:2:2 Canvas 每行至少 3840 字节。pre 与 post 使用独立索引且流水线错开，两次读数的索引或地址不要求在同一快照中一致。EI 不使用运动读取，残留的运动索引不应当作 EI 有效输入。

准备了 `scripts/e900-collect-di-motion.sh` 复用现有 `di/dumpreg` 和 `amcanvas/canvas_pool_map` 取证。按相同 boot、同一个 1080i50 本地文件、同一 HDMI 设置，先以 EI 确认彩条后采样，再改回默认混合并复现浅蓝后采样。以两侧样本的播放进度、解码计数、实际 blend 状态和同窗口 0077 live 为有效性门槛。Canvas map 由驱动缓存返回，寄存器不是原子快照，pre RDMA 开启时可能读到排队值。只有两侧对应索引的映射一致才用于检查几何和地址，单凭映射无法验证运动数据内容。若出现稳定的范围、步长、读写目的地或读口使能差异，先追该处生产者和配置；若输入描述都对齐，再只验证默认混合的 `kdeint` 差异，复用同一片源检查是否从纯色恢复成移动图案。任何一轮缺有效播放或关键读口证据即停止判定，恢复 EI。当前仅准备采集与判据，没有改设备、内核值或默认播放策略。

### 同启动两组运动和 Canvas 快照

boot `3889b5ae-1153-47ee-b888-95db682e0f7e`。EI 开播时 Kodi 自动由 1080p60 切到 1080p50，采样在切换后。用户确认 EI 彩条正常。默认模式重播同一文件，播放中保持 1080p50、12-bit YUV444 SDR，采样期硬解 105→110 帧，两类错误均为零，用户确认默认混合画面为稳定浅蓝。两轮活动期的运动写、读窗口均为 `0x77f / 0x21b`，写口索引为 `ca`，读口索引为 `d7`。默认态读口开启，三个历史场 MIF 的窗口也覆盖 1920×540。采到的历史场 Canvas 为 3840×544，运动 Canvas 为 960×544。分页过程中同一槽出现不同地址，符合槽重用，无法将其当作逐场配对或判断运动图像素。两态 post 控制值分别为 `0x00081145` 和 `0x0008117d`，混合为 `0x01e00000` 和 `0x81f00000`。运动图几何未见异常，生产时实际写入内容仍待验证。原始文件为本地构建目录的 `di-motion-ei.log`、`di-motion-default.log`。

确认浅蓝后通过 SSH 恢复临时 EI，读回 `debug_blend_mode=4`、`bypass_all=0`、`e900_di_trace=N`。未重播，恢复后的物理画面没有再作确认。

### 0079 混合系数单变量试验

`decoder / image` 构建包含 0079，沿用常规构建选项。启动参数 `di.e900_di_kdeint_trial=1` 仅用于处理组，默认不带。参数只在启动时读取，状态通过 `/sys/module/di/parameters/e900_di_kdeint_trial` 核对。补丁按厂商普通换场行为，仅在 GXLX2 legacy 的 inline 多场 mode 3、运动读口开启且 pulldown、MC 和写回关闭时通过原 VSYNC API 写 `DI_BLEND_CTRL[4:0]=0x1f`。完整配置和其它模式保留原路径。处理组在切换至其它模式后仍可能保留该字段，组间用参数复原并重启，避免把停播当作寄存器复位。

1. 同一新镜像默认启动，把 EI 恢复为正常多场（`debug_blend_mode=-1`），`bypass_all=0`，静音播放同一 1080i50 彩条，以播放中的 1080p50、零解码错误和实际浅蓝为有效对照。记录完整配置及稳定换场阶段。
2. 同一镜像以试验参数启动，重复同源同输出模式。用 0077 live 确认进入正常换场且低五位从零变为 `0x1f`，同时对照其余 `DI_BLEND_CTRL` 位、post 路由与 MIF。寄存器仍为零则归入试验未生效。
3. 读回成立且仍浅蓝，单独否定该系数足以修复，继续追运动图生产到消费的缓冲内容与完成边界。若彩条恢复，复测停播再播和 CCTV-1，撤去参数复现后再决定默认策略。需要用户确认画面时先等回复。

主机用固定源码回放到 0078 后应用 0079，提取实际 guard 和 VSYNC 调用，覆盖开关、CPU、路由、读口、模式、pulldown 与 MC 共 2048 组，核对写掩码及高位保持。新的 ARM 镜像和实机试验待完成。

### 48732273560 二进制快速对照

通过运行中内核只读符号确认 `_text=ffffff8009080000`、`di_post_switch_buffer=ffffff8009960950` 与写函数 `ffffff8009952950`。从精确 SHA-256 匹配的原始 ARM64 Image 生成独立 `e900-Image-kdeint-local-test`，脚本和修改前后反汇编保存在本地构建目录。核实只有九条指令改变，两个换场分支先检查 mode 3 和 blend enable，再复用原 `DI_VSYNC_WR_MPEG_REG_BITS(0x170d, 0x1f, 0, 5)` 调用位置，完整初始化和其它写入机器码保留。此二进制占用了原 pulldown 条件块，仅用于本机 `pulldown_enable=N`、`mcpre_en=N`、legacy inline 的固定样本对照，不能当 0079 的等价发布产物。Mac 已验证指令和镜像差异，尚未启动该二进制或观察播放。原始 Image、盒子和 eMMC 均未改动。

用户授权直接更新 eMMC 后，部署脚本核对原始镜像 SHA-256、两份内核一致性及固定复现场景，备份至设备 `/storage/e900-validation-48732273560/kdeint-binary`，在 `/flash/.e900-kdeint-original` 保留原文件。只替换 `/flash/e900-Image` 及启动分区内对应的一个 512 字节扇区，两份内核均读回 SHA-256 `6c01a2993994c82f51ef1ba3379354a14ba505a3d61506ecc708edbc2999aa96`。软重启到 `3726fa94-e3ad-4ad6-9ebd-6178ea623fb6`，确认 eMMC 挂载、两份内核一致、Kodi RPC pong，legacy=Y、pulldown=N、MC=N、bypass=0、debug_blend_mode=-1。未触发试播，待确认电视画面及正常混合读回。

二进制处理组由用户报告仍然闪屏。随即只读采集，boot `3726fa94-e3ad-4ad6-9ebd-6178ea623fb6`，CCTV-1 高清频道 44 活跃，1080p50、默认多场 mode 5，硬解 3274→3284，两类错误计数均保持 14。两次 `DI_BLEND_CTRL=0x81f0001f`，`DI_POST_CTRL` 随场号在 `0x0008117d / 0x2008117d` 间变更。已确认试验实际命中，系数改动不足以消除直播闪屏。处理组未做本地无误码彩条复测，不能把直播结论扩大到该样本。未改变播放。记录位于 `cloud-artifacts/48732273560/di-kdeint-flash-current.log`。

白盒核对已有 `dump_pic`。它支持 NR、post 和 NRDS，普通分支实际取 `nr_adr` 而非 `mtn_adr`，且 `capture_post` 会主动出队后归还 vframe。不能用它旁路抓取正被 post 使用的运动数据。下一阶段采样应以 pre 完成和 post 消费的缓冲身份配对，保留同一分辨率和场序，先证明运动图随场更新，再评价混合后的画面。


### 历史通过条件和本地处理组结果

- 12 月 4 日确认正常的是 H.264/HEVC 720p30 逐行样本首播及 Stop/Play，见 [当日结果](../todo-onsite-20261204/playback-result.json)。
- 12 月 5–6 日 CCTV-1 正常的两份记录均使用临时 `bypass_all=1`，见 [首次 IPTV 对照](../iptv-first-20261205/di-bypass/README.md) 和 [旧构建实机对照](../firmware-47465732933-20261206/DI-BLACK.md)。默认 DI 当时卡在 pre 完成中断。
- 12 月 11 日 CCTV-1 及同一 1080i50 本地彩条的 DI 正常画面均确认于 EI（`debug_blend_mode=4`），同期默认多场（`post_blend=5`）已有闪屏、浅蓝。0067 通过的是 pre 中断与队列推进，台账没有找到默认多场画面成功的同条件记录。
- 更新测试内核并重启后，boot `3726fa94-e3ad-4ad6-9ebd-6178ea623fb6` 实读 `debug_blend_mode=-1`，此前临时 EI 未跨重启。此 boot 重新播放同一 1080i50 本地彩条，1080p50 12-bit YUV444 SDR，两次读回均为 `0x81f0001f`，硬解 109→113，软件、硬件错误均为零。用户确认稳定浅蓝。系数不足以修复的结论同时覆盖零误码本地样本与 CCTV-1。原始记录见本地 `di-kdeint-local-play.log`。

### 多场重播与按场关联观测

同一处理组 boot 重播本地样片再次稳定浅蓝。Kodi 从菜单的 1080p60 自动切到播放中的 1080p50，12-bit YUV444 SDR。两次 `DI_BLEND_CTRL=81f0001f`、`DI_MTNRD_CTRL=0001d100`，硬解 105→110 且错误零。首个活跃回调使用默认多场，随后七个相邻提交到读回配对的三个 Canvas 索引均一致。该批只覆盖开播窗口，不能证明持续在读有效的新场。日志保存在 `di-kdeint-local-field-replay.log`。播放脚本将播放前后刷新率不等标成失败，采集实际发生在切换后，并保留了该条件。

0080 沿用默认关闭的 `e900_di_trace`，在隔行 pre-ready 发布前记录实际排入队列的缓冲（含 pre RDMA 延后一场），在正常多场 post 记录三场的 seq、index、类型和 NR 地址、下一场的运动地址与请求索引，并在活跃回调读出运动 MIF。以同启动、同一次播放的 seq/index/地址关联 pre-ready 和 post 请求，再用相邻回调连接实际读口。两侧各有限流，日志缺失只能算未捕获。该补丁观测缓冲身份和读口，不读取运动图像素。已核对 0077 后补丁应用及抽取的两个日志函数，ARM 和现场待验证。

### 当前镜像能做的零构建对照

用同一个本地样片和已部署内核读现有 `di/state`。三次样本间隔约 200 ms，`pre_ready_seq=205→215→225`，显示队列能看到场序 200/201、210/211、221/222，`madi_enable=1`、`post_peek_underflow=0`。软件侧持续以约 50 场/秒交付，窗口无 post 队列饥饿。状态接口只列 display 使用的 `di_buf[0/1]`，不能把第三个 `di_buf_dup_p[2]` 与运动图物理地址配对，未校验像素。原始数据 `di-existing-state-play.log`。

在构建新诊断前，可用现有 `debug_blend_mode=0`（`PULL_DOWN_BLEND_0`）和默认 `-1` 做较窄一轮对照。两者源码共用 IF0/IF1/IF2 的当前、前、后场映射和运动源，保持 EI、blend 与运动读口开启。计划核实硬件 `DI_BLEND_CTRL[21:20]` 是否从 3 改为 1，且其余位（包括试验内核可能遗留的 `kdeint`）、路由、三个输入映射及输出模式都符合前置条件。若成功改成 mode 1 后画面恢复，优先追 mode 3 独有逻辑。若仍浅蓝，仅能收敛到两种模式共享的输入或后级。系数也变了或出现其它差异时，记录为组合对照。等用户可观察再实际切模式。

### 混合 mode 1 阳性命中、画面仍异常

同 boot `3726fa94-e3ad-4ad6-9ebd-6178ea623fb6`、同一 1080i50 彩条，`debug_blend_mode=0`（`PULL_DOWN_BLEND_0`）实际读回 `DI_BLEND_CTRL=81d0001f`、inline 路由 `0x50000`。与 mode 3 的 `81f0001f` 相比只改变混合模式位，`DI_POST_CTRL` 另按源码同步启用 bit1 的 BUF1，运动读口仍启用且换槽。连续 7 组首播 Canvas 请求/读回相符。硬解 108→113，错误零，队列 `pre_ready_seq=209→219→229`、欠载为零。用户确认稳定浅蓝。当前镜像仅临时运行 mode 1，未改持久配置。日志为 `di-blend-mode1-local.log`。

下轮可用现成 `debug_blend_mode=3`（`PULL_DOWN_BUF1`）检查当前场和前一场的直织。源码使用 IF0/IF1，关闭运动读口、blend 和 EI，保留 inline 路由。实机看 `DI_POST_CTRL` 的 blend/mtn/EI 位确已关闭、BUF1 开启，且镜像、片源和输出模式相同。若恢复可辨图案，关注两种混合共有的运动数据和混合器。若依旧浅蓝，运动读口开启不是浅蓝的必要条件，优先核对历史场读口和输出选择。两组同时更改了 EI、blend、运动读口，不能仅凭一组结果确认其中任一模块的根因。脚本准备完成，待可观察时运行。

### 双场直织显示彩条后卡帧

同 boot 和样片，`debug_blend_mode=3` 读回 `DI_POST_CTRL=00081142/20081142`、`DI_BLEND_CTRL=01d0001f`。BUF1 打开，blend、EI、运动读口关闭，inline 路由保留。用户确认彩条可见但不动。约四秒后 H.264 帧数停在 13、错误为零，`pre_ready_seq=9`、`cur_disp_index=7` 均不变。十个本地缓冲全部在用，local free 队列为空，七个 recycle 缓冲仍保留 1–3 个 post 引用；pre 空闲且没有 IRQ timeout。原始记录 `di-weave-local.log`。

普通隔行分支接收三场，调试覆盖选择 BUF1 后仍执行 `inc_post_ref_count()`。回收函数原来按 BUF1 一律跳过减引用，错误地把调试隔行路径和原生逐行双场路径视为同一归还规则。原生双场分支显式将第三指针置空，直接持有两个缓冲，没有加三场引用。0081 保留原生分支的免减引用规则，强制隔行直织则按三场正常回收。两个实际函数在主机回放 1400 个加减周期和原生直织免释放检查通过，Mac 上增量编译两个 ARM64 对象通过。未部署 0081。当前冻结帧证明直织曾交付可见彩条，不能证明连续直织可用，也不能单独归因到运动图。

0081 的本地二进制版基于现有系数测试内核。实机符号和反汇编确认目标是旧驱动内联的回收判断，另一个 `di_multi` 实现未修改。四条指令在原 mode==BUF1 分支检查第三场指针，原生无第三场走原跳过路径，有第三场进入原减引用代码。跳转放在相邻函数的 RET 后对齐区，核对符号和原始分支目标。eMMC 两处内核读回匹配 `fe7f24181d4d5ac48db74f7b72820c4792c6626fc77c4f99d5a905f30e36c1ed`，备份在 `/storage/e900-validation-48732273560/weave-binary`，先写入跳转目标所在扇区，再写分支所在扇区。

重启至 `b12513f3-e110-4995-8bcb-d716c6a09cb8` 后自动播放同一静音彩条。直织确认 `DI_POST_CTRL=00081142`，混合、运动读口和 EI 均关闭。此前硬解停在 13，这次读到 109→114 且错误零，`pre_ready_seq=211→221→231`，无 post 欠载。已经越过原缓冲耗尽点，用户确认彩条正常运动。双场直织是同片源的阳性对照，证明至少当前和前一场能够在 inline DI post 路径合成持续有效图像。默认多场涉及额外场图、运动读取及 blend，下一小步应固定默认多场其它条件，只隔离运动图消费并核对实际控制位，避免把直织代替默认多场验收。部署、启动及播放分别见 `di-weave-emmc-deploy.log`、`di-weave-emmc-postboot.log`、`di-weave-fixed-local.log`。

### 默认多场，单独禁止运动图读取

在已验证的直织回收二进制基础上，仅替换完整配置和快速换场中生成 `DI_POST_CTRL[4]` 的两条指令。保留 bit3 运动行缓冲、运动 MIF 寄存器配置、三路场输入、EI、混合模式和系数。两份 eMMC 内核读回匹配 SHA-256 `49348e6366a5c44c8d368014e2a67951bb72f086ba7979b324017200fbdbd822`，备份在 `/storage/e900-validation-48732273560/mtn-read-off-binary`。重启至 `e76a7adb-8afa-46c6-8789-9afb22b110dc` 后 Kodi 正常，自动播放同一 1080i50 静音彩条。1080p50 12-bit YUV444 SDR，默认 `post_blend=5`、`DI_BLEND_CTRL=81f0001f`，`DI_POST_CTRL=0008116d` 实证从原 `0008117d` 清掉 bit4。硬解 106→110，无错误；pre_ready 204→214→224，无 post 欠载。用户确认稳定浅蓝。本轮证明打开运动图读取允许位不是故障复现的必要条件。运动行缓冲 bit3 仍开，故无法排除内部运动输入或旧值的影响。两份写入、启动、样片证据保存在 `di-mtn-read-off-*log`。

后续隔离保持同一片及三路场输入，先在 bit4 已关的基线上只清 bit3，读回 `DI_POST_CTRL` 应从 `0x0008116d` 变为 `0x00081165`（不含场号位），`DI_BLEND_CTRL` 应保持 `0x81f0001f`。若画面依旧浅蓝，再把边界收敛到第三场及混合器路径，优先验证混合旁路的同条件读回。没有在用户反馈后切换播放或部署。

### 按厂商正常路径复查寄存器生成

CoreELEC 的首场配置和快速换场均从同一个 `blend_mtn_en` 生成 `DI_POST_CTRL[4:3]`。保留的厂商 3.14 内核在 `ffffffc001748a88–ffffffc001748a8c` 和 `ffffffc001748f84–ffffffc001748f88` 同样用一个参数同时设置两位。源码只命名 bit4 为读口允许、bit3 为运动行缓冲允许，没有描述只开缓冲或两位皆关而继续 blend 时硬件怎样取样。当前单独清 bit4 已回读生效且复现浅蓝，尚不能证明运动数据已从混合路径完全隔离。暂停继续切运动位，先建立正常模式跨版本的写值和时序差异。

已核对 IF1/IF2 首场初始化。CoreELEC 的 `set_di_if1_mif()` 和 `set_di_if2_mif()` 都无条件加入 bit29，源码注释 `reset on go field`。厂商 `enable_di_post_2()` 的 IF1 路径在 `ffffffc001748d70–ffffffc001748dc0` 组合 hold、urgent、dummy 与格式字段，没有置 bit29。GXLX2 会进入的 packed IF2 路径在 `ffffffc00174902c–ffffffc001749090` 沿用同一高位配置，同样没有置 bit29。当前 GXLX2 默认混合的 `0x17e8` 和 `0x2010` 实读均为 `0x3a465701`，bit29=1。此项是可复核的正常路径差异；现有对照未采厂商实机值，尚不能证明 GO_FIELD 行为致因。双场直织已经能够输出运动彩条，故不能把 IF1/IF2 共同的位差直接认定为主因。继续对照 IF2 格式、位深、repeat 和 GO_FIELD 的完整写入顺序，再决定要不要做新的实机隔离。

### IF1 / IF2 packed 模式白盒对照

从固定 CoreELEC 内核提取真实 `set_di_if1_mif()`、`set_di_if2_mif()` 和格式函数，在 Mac 用记录写入的桩执行。厂商参照来自 `enable_di_post_2()` 的反汇编，repeat 表直接从其 ELF 虚拟地址 `ffffffc001b15a48` 读取，九项均与 CoreELEC 相同。对照覆盖两路、四种起始 x、三种宽度、urgent、hold 和九种 skip，共 1728 组，复现脚本为同目录 `replay-packed-mif.py`。这是提交值和顺序对照，未模拟硬件取场。

| 检查点 | 结果 |
| --- | --- |
| IF1/IF2 配置顺序 | 两边均写 GEN、Canvas、luma/chroma 范围、repeat、dummy、FMT_CTRL、FMT_W。正常快路径只更新 Canvas，运动读口和混合控制随后再提交。 |
| 偶数 x 的 packed 格式 | IF1/IF2 的 FMT_CTRL 都生成 `0x00320020`，1920 像素的 FMT_W 都为 `0x078003c0`。奇数 x 时 CoreELEC 加水平相位 `0x08000000`，厂商是常量。故障录像 x=0，奇数裁剪差异不命中。 |
| 位深 | 样片是 8-bit packed，已有的 IF2 GEN3 实读 `0x33`，位宽字段 `[9:8]=0`。CoreELEC inline 从 video sink 路径同步位宽，`post_bit_mode_config()` 用于 DDR 写回；厂商对照的 IF2 配置块未见写 GEN3。现有证据不支持 10-bit 误选，未覆盖 10-bit 样片。 |
| GO_FIELD | 两个 CoreELEC MIF 的构造值均比相同参数的厂商值多 GEN bit29，其它偶数 x 的配置写项在模型中相同。厂商和 CoreELEC 后续仍都发出 `DI_POST_CTRL[31:30]` 的 post reset。实机 GEN[29] 已读到，不能从静态差异断言复位副作用。 |
| GEN2 方向 | 厂商的 `de_post_process` 明确按 raw CPU `0x2a` 调 `di_post_read_reverse_irq()`；正向时经 `ffffffc001749abc–ffffffc001749acc` 清 IF2 GEN2[3:2]。CoreELEC 0078 补了函数内部的 IF2 写入条件，但外层逐型号判定没有 `is_meson_gxlx2_cpu()`，这台实际没有走到该清理。这是独立分派遗漏，是否产生故障需看正常播放时 GEN2 是否残留。 |

已抓的窗口包含 IF1/IF2 GEN 实值 `0x3a465701`、IF2 GEN3 和运动控制，采集脚本没保留 GEN2、FMT_CTRL 或 FMT_W。下轮优先从现有驱动接口只读取 IF1/IF2 的方向和格式字段，对齐同一次播放的完整配置与换场窗口。方向位若已为零，外层漏调仍成立，但不能拿它解释当前正向浅蓝。没有改设备、复位位或固件。

### 同样片的方向、格式实读

boot `e76a7adb-8afa-46c6-8789-9afb22b110dc`，沿用上轮 eMMC 试验内核和默认多场，读取运动图的 bit4 仍关闭。重播同一片，在播放 0.30、0.66、4.55 秒三次读取状态，硬解 8→15→118、错误零。IF1 和 IF2 的 GEN2[3:2] 三次均为 0，排除采样窗口中反向位残留这个解释。两路 FMT_CTRL 均为 `0x00320020`、FMT_W 为 `0x078003c0`、GEN3 为 `0x33` 且 [9:8]=0，repeat loop 为零，符合此样片。GEN bit29 保持为 1，厂商对应 packed 配置未设置。现场已经有方向清理漏调的源码证据，但实读方向没有错误。未切参数、重启或再次写盘，原始日志为 `di-direction-and-format.log`。采样非逐场，未证 GEN29 对历史场取数的实际作用。

### GO_FIELD 与 post reset 的提交顺序

完整配置时，CoreELEC 的 resize 入口先写 `DI_POST_SIZE`，在 `initial_di_post_2()` 写初始 `DI_POST_CTRL`；随后 `enable_di_post_2()` 写 IF1/IF2 GEN 和 Canvas、格式与运动读取，再写带 `[31:30]=3` 的 `DI_POST_CTRL`。快速换场只更新历史场 Canvas 和必要控制，再写同样带 reset 位的 post 控制字，不重写 GEN[29]。厂商初始、完整配置和快速换场也分别写 post 控制字，末尾 reset 位相同，但厂商在这两路 packed GEN 构造中不置 bit29。

在 inline 路径，两边都走 VSYNC 写接口。CoreELEC `rdma_write_reg()` 对完整寄存器写逐条追加，`rdma_config()` 按原顺序拷贝；厂商正常入队分支 `ffffffc0018000fc–ffffffc001800118` 同样从 count 定位追加地址和值，未按寄存器地址去重。CoreELEC 的位写会基于同表最后一条同地址记录就地更新，这是另一种操作，不能把它用于推断两个 `DI_POST_CTRL` 整字写会合并。软件队列能保留两次写，现有 live 寄存器读回看不到脉冲或硬件 GO_FIELD 对历史场的具体作用。

0082 仅扩大已有 `gxlx2_submit_scan` 记录范围，新增 post 控制/大小/混合、运动索引、历史场 GEN/Canvas、IF2 方向和格式等 12 个地址，沿用同一批次的写入次序与完成关联。记录器默认关闭。主机遍历 65536 个寄存器编号核实只新增上述 12 项，Mac 只增量编译 `rdma_mgr.o` 通过，未部署。上机取证应短时采首场与连续换场，收齐 `DI_POST_CTRL` 和 `DI_IF1/2_GEN` 的同批前后关系，再核对历史场及输出。完成 IRQ 只关联提交批次，仍不证明每一条写入或像素生效。
