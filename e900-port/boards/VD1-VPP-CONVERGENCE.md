# VD1→VPP 黑屏：当前线索、验证顺序与结果台账

更新：2026-11-25。**本文件是当前执行入口。先满足前置条件，再逐项验证；历史推测不自动恢复为待办。**

目标：解释“新启动首播正常，global_output关闭/恢复或重播后黑屏”，找到具体触发路径，再修复并复测。固定点非零、使能位为1、编译成功都不能替代画面验收。**先完成观测闭环，再按首个有证据的异常选择隔离；PPS/CSC只是候选。**

## 当前状态与下一项

**本机 RTP 样片复现首次联合同步的等待（USB 50529545185）。** 无 HDMI，VSYNC 仍运行，同 boot `883b5afa-2915-4421-bc72-058aa2579a09`。用保留的北京 HLG TS 样片从相同字节位置起发本机 RTP，经 Kodi 直开，在相同内核缓冲上限下按 0002 起播开关关、开、开、关各采 10 秒。样片没有循环，盒子负载导致各轮发送时序不同，四轮 UDP 接收溢出及采到的套接字丢包均为 0。HEVC 宽高四轮均在探测结束后已知，没有 `E900 RTP startup: waiting` 或流重开日志，两个标记开启轮均未实际进入 0002 的等待分支，因此这组数据用于复现延迟而非评价 0002。

四轮首次联合同步的音频 PTS 均为 0.288 秒，音频队列延迟约 0.514–0.518 秒，视频 PTS 均为 2.653 秒。Kodi 向视频送出的共同起点约 −1.226 至 −1.230 秒。首批帧后，队首仍比播放时钟超前 3.741–3.794 秒。三轮在窗口内达到按时钟选帧，分别等待 3.772、3.822、3.779 秒。第三轮在窗口结束时仍在等。此路径不需要流重开即可复现，可用作 0006 的同片候选。按新代码守卫复查，输入是实时 RTP、有两路有效 PTS，日志显示两路均进首次联合同步，符合候选的主要判据。下一构建需以 0006 的选钟标记为实测命中依据、固定 0002 和发包条件后比较实际队首等待。当前构建没有 0006，仍须真实 PVR 和音画验收。已恢复 Kodi 设置、缓冲上限、音量及空闲状态。原始记录 `cloud-artifacts/50529545185/kodi-rtp-loopback-abba-20261220.jsonl`。

**起播证据复核工具。** 主机执行 `python3 e900-port/scripts/e900-rtp-start-audit.py <实机 JSONL>`，按同一轮切台窗口核查采到的 UDP 计数、目标套接字和 HEVC 计数，并用 Kodi 原日志时间对齐队首 PTS 与播放时钟。50504106642 的详采样例确认零溢出，HEVC 首次采到超过 8 帧在开流应答后 6.699 秒。解码开始采到之后，首个实测队首迟于时钟 2.578 秒，两者到达可按时钟选帧的日志相隔 2.610 秒。同轮命中视频等待现有时钟的分支。50529545185 的四轮也能读回零溢出和 4.561–5.435 秒越过 8 帧，但没有逐帧队首记录，工具明确报告缺失，不把解码计数当作呈现证据。下次真实 PVR 双臂同时保留 LOGAVTIMING；未采到目标 socket 或计数回退的轮次不作为零丢包证据。工具不连接盒子，原始证据文件见下文。

**XMLTV 缓存在系统校时后重新加载。** 50529545185 首启时 Kodi 使用 2024 年日期，ConnMan 到开机 46.386 秒才校时。源码里本地缓存和下载共用 `ApplyGuide()`，按当前日期选择节目。因此有效 2026 指南在 2024 年可能一个条目都载不进，系统时间正确后原实现只等网络重试。在 `pvr.iptvsimple/0003-reload-guide-cache-after-clock-adjustment.patch` 比较单调时钟经过的时间和墙钟走过的时间，二者差超过 5 秒时重读当前来源的已验证缓存，先通知 Kodi，再立即尝试后台取新指南。周期性 M3U 计时改用单调时间，避免校时本身触发周期性频道表重载。缓存读/解析失败或这一时间窗内无节目时保留已有内存快照及其窗口。固定源码三份插件补丁零 fuzz 应用，实际两个翻译单元通过 SDK 语法检查。提取的缓存读取及时间判断通过缺失、有效、错源、截断、前后校时、线程等待较长但墙钟正常等主机检查。待新镜像下复验已验证缓存和无缓存冷启动，记录校时后节目单恢复，断开源检查本地恢复，保持直播不中断。

**0094 已在 USB 50529545185 验证直接回收和重播。** 同一 boot `883b5afa-2915-4421-bc72-058aa2579a09`，`/flash` 来自 `/dev/sda1`，HDMI HPD 和 ready 全程为 0。Kodi 空闲时用同一北京 4K HLG 样片各采约 12 秒，测试后均停止并等解码器释放。

|场景|末次 HEVC 帧数|送显示队列|直接归还|DQ 无 provider 帧次数|
|---|---:|---:|---:|---:|
|默认|417|430|0|8212|
|开启回收首播|398|0|408|538|
|开启回收 Stop/replay|404|0|414|531|

默认路径在 2.125 秒采到 8 帧，3.540 秒采到 9 帧，随后恢复。两轮开启的首个非零样本已为 9 帧，分别约 2.474 和 2.475 秒，采样间隔 350 ms。本轮系统保留 1080p50，测试后相同 HPD=0 时实读 VSYNC 每秒仍增加 50，所以不能用该轮证明无 VSYNC 时的基线永久停在 8 帧，也不能把 25 帧时间当作提速证据。两轮直接归还由计数器证实，结束后关闭回收和统计，恢复未静音及空闲状态。原始记录 `cloud-artifacts/50529545185/headless-recycle-0094-20261220.jsonl`。尚待从没有 VSYNC 的状态做同源对照，以及 HDMI 接回后的默认路径首播、重播和 CCTV-2 回归。

**RTP HEVC 首次联合选钟试验（0006）。** 50529545185 的零丢包四轮里，只有第三轮起播等待命中且首次联合同步收到有效视频 PTS。该轮 Kodi 以音频 2.144 秒减去实报队列延迟约 0.512 秒，再减固定实时预留 1 秒，实际设钟 0.632424 秒。首批视频 PTS 约 2.729 秒。独立开关 `/run/e900-rtp-clock-preroll-trial` 只在实时 RTP HEVC、正常速度、两路都进入等待同步、两路有包和有效起点，且还未完成本次节目首次同步时，试验去掉固定 1 秒。保留音频队列延迟、较早的视频界限和音视频共用时钟。已在提取的实际选钟代码用该轮输入验证 0.632→1.632 秒，模型中视频界限更早时仍限幅。其余三轮的视频起点是未定义的时间戳，本开关应旁路。该试验不预期消除全部约 2.1 秒时间戳差。

新构建接回 IPTV 线和 HDMI 后，先确认真实 PVR 套接字大小及零溢出，再固定起播丢弃开关的状态做选钟的关开开关对照。保持旧硬解提前关闭试验关闭。每轮同时抓 `E900 RTP clock`、`GENERAL_RESYNC`、队首及连续出帧，记录音频断续和音画同步。若无有效视频起点或未命中，单独记录，不纳入有效对照。只有减掉的 1 秒确实传到呈现且音画和 CCTV-2 回归通过，才考虑启用。补丁按当前 Kodi 补丁顺序零 fuzz 应用，主机 C++ 条件和缓存测试通过。ARM 与实机仍待验证。

**真实 PVR 的 RTP 缓冲接入。** decoder 的 `0005-e900-pvr-rtp-receive-buffer-trial.patch` 默认关闭。存在 `/run/e900-pvr-rtp-buffer` 时，Kodi 在 `GetFFMpegOptionsFromInput()` 仅对使用 FFmpeg 的 RTP 直播频道传 8 MiB 接收缓冲请求。PVR 的 `StartPlayback()` 用 `SetDynPath()` 更新实际 URL，保留频道标签。Kodi 的两次开流都会重新生成选项字典。FFmpeg 在 RTP `read_header` 前把字典应用到私有配置，此配置传给探测和 SDP 重开；已有 URL 参数仍会覆盖。HTTP、RTSP、UDP 直开及无 PVR 标签的 RTP 不命中。该变更无需改频道列表，不会为其他流自动配置系统上限。测试时同时临时设 `net.core.rmem_max=8388608`，结束后删标记并恢复原上限。

实机当前 IPTV 有线地址缺失，组播未能加入。改用独立 ARM FFmpeg 进程，经本机回环接收现有北京 HDR 样片，保持 Kodi 和电视状态。四轮按默认、字典、字典、默认。同样的内核上限下，字典两轮 RTP/RTCP 套接字均读回 16777216 字节，UDP 溢出增量均为 0。默认两轮均为 786432 字节，人工回放负载下分别溢出 2096、2530。此独立测试验证了参数传递和接收缓冲，不用其探测耗时估算真实首屏。实机原上限 212992 已恢复。原始记录 `cloud-artifacts/50529545185/rtp-dictionary-loopback-20261220.log`。新补丁尚未 ARM 构建。下一轮接回 IPTV 网线后，用新 U 盘从真实 PVR 复核选项、套接字丢包和 CCTV-2 回归，再测起播开关与音画同步。

**PVR 换台提前关闭旧硬解试验。** decoder 的 `0004-e900-pvr-close-outgoing-video-trial.patch` 默认关闭。仅当旧、新项目是不同 PVR 直播频道、旧视频为硬解、音频线程已经启动且存在 `/run/e900-pvr-close-old-video` 时，复用 `CloseStream(false)` 关闭旧视频线程及 codec。成功关闭后只在本次 flush 排除旧视频的重置与同步等待，旧音频、其他轨道、渲染队列与新流探测仍走已有流程。普通 seek、同台重开、软解和无活动音频都走原路径。解码器关闭仍可能让电视出现短暂黑场。该试验的验收顺序为等 PVR 初始化完成、保持相同节目源及 HDMI 模式、按关开开关对照真实 PVR 的 CCTV-2→北京 HDR 及反向。记录 `closed outgoing video before probing`、旧 codec reset/重建次数、请求到连续出帧、播放线程 CPU 与电视观感。删除标记后下一次切台恢复原流程。按固定 Kodi 源码顺序应用无 fuzz，提取的实际条件和 flush 分支通过本地主机 C++ 验证，构建缓存检查通过。尚未 ARM 编译或部署。

**2026-12-20 Kodi 播放级探测对照中止，发现 PVR 启动期崩溃。** 当前镜像的 FFmpeg 提取库和临时库只改变 `probesize` 默认值，独立 ARM 进程分别读回 5000000 和 12000000。5 MB 基线直开同源两轮 UDP 零丢包，各打开一次 HEVC，无流重开，切开后达到 25 帧用时 5.579 和 7.162 秒。注入仅在 `/run`，脚本在 Kodi 的 HTTP JSON-RPC 已接受连接但 PVR 尚未启动完成时调用 `Player.Open(channelid)`，导致崩溃。撤掉临时库后，恢复脚本同样过早调用频道接口，原库进程也发生同样崩溃。两份栈均为 `CPlayerOperations::Open → CPVRChannelGroupsContainer::GetChannelById → CPVRChannelGroup::GetByChannelID → pthread_mutex_lock`。12 MB 未开始有效播放轮，不能与 5 MB 比较。systemd 自动恢复后原库已读回，临时 drop-in 不存在，UDP 上限 212992，Kodi 进入全屏视频，音量 55、未静音。等待电视端恢复确认。以后实机自动化等 PVR Manager 完成并取得当前频道列表后才发频道切换，不沿用上一进程缓存的 ID。原始基线 `cloud-artifacts/50529545185/kodi-probe-ab-20261220.jsonl`，实机崩溃日志时间 `104639` 和 `104740`。

**2026-12-20 北京 HDR 流探测限额对照。** 同一 USB 50529545185 动态库，后台独立打开与 PVR 同源 RTP，Kodi 保持 CCTV-2。RTP 接收套接字实读 16777216 字节，各轮 UDP 接收溢出增量零。默认四轮中三轮在 5000000 字节处停止，探测 1.271–1.420 秒，HEVC 宽高和 extradata 均为零；一轮 2.712 秒读齐 3840×2160 和 102 字节 extradata。只禁用帧率探测，两轮分别 1.379 秒缺配置和 2.748 秒齐全。分析限额设为 500 ms，两轮分别 0.654、0.707 秒返回，都缺 HEVC 配置；返回值 0 不能作为 HEVC 已准备好的判据。探测上限提高到 12000000 字节，两轮 1.877、2.873 秒均读齐配置。以上为不同直播切入相位下的独立探测，未量到 Kodi 首帧。现阶段保留默认配置，后续真正有区分度的是同源可复播时比较「默认探测后流重开」和「等到第一个带完整配置的帧再打开」的总起播时间。不要单看 `avformat_find_stream_info` 返回耗时。旧 H.264 重置另行对照，不改变 seek 或流内重同步的刷新语义。原始记录 `cloud-artifacts/50529545185/direct-probe-{limits,size}-20261220.log`。

**2026-12-20 新版 U 盘零丢包起播开关对照。** 真实 PVR 的北京 HDR 缓存项没有 `buffer_size`，系统默认 `rmem_max` 为 212992。直开同源 RTP 请求 8 MiB，并临时放宽内核上限，按关、开、开、关四轮，整机 UDP 接收溢出增量和目标套接字丢包都为零。峰值队列最高 11394880 字节。四轮从请求到超过 8 帧分别为 4.794、5.433、4.559、4.565 秒，从首个 8 帧样本到超过 8 帧分别为 2.320、2.855、1.968、2.092 秒。只有第三轮实际命中起播等待并以首个有效视频包结束，第二轮未命中，不能算有效开臂。第三轮视频 extradata 从 0 增到 102 字节触发流重开，跳过 146 包后交付首个视频包，音视频首次联合同步得到有效 PTS。音频起点约 2.144 秒，音频缓存约 0.512 秒。Kodi 实时联合同步另减固定 1000 ms，把时钟设为 0.632424 秒，随后视频 PTS 2.729 秒，读得时钟约 0.645 秒，候播约 2.083 秒。近似吻合该轮解码计数平台，当前日志没有逐帧选帧读数。起播开关已恢复关闭，缓冲上限及音量恢复，切回 CCTV-2。后续在真实 PVR 验证缓冲接入，并同窗观测实时联合同步选钟和队首，核对该固定预留的适用范围。原始记录 `cloud-artifacts/50529545185/hdr-16mib-ab-20261220.jsonl`。

**2026-12-20 新版 U 盘真实 PVR 默认基线。** 构建 50529545185 从 CCTV-2 切到北京卫视超高清 HDR 再切回，HDMI 维持 1080p50。北京 HDR 在流重开后停于 8 帧约 3 秒，切台窗口 UDP 接收缓冲丢包增加 1559。切回央视后也恢复持续解码。期间节目单后台发布 2729 条并写入已验证缓存，同一 HDR 播放会话继续出帧。下一轮保持同一频道，先确认 PVR 实际收到大缓冲且 UDP 增量为零，再对照起播开关。电视端画面与音画反馈待录。[实机记录](evidence/pvr-usb-50529545185-20261220.md)

**2026-12-20 已接入可开关的 Kodi 起播对照。** decoder 的 `0002-e900-rtp-video-start-trial.patch` 默认保留原播放路径。为下一次点播创建 `/run/e900-rtp-av-start` 后，只对选中节目有音频和单路 HEVC 视频、且探测结束仍缺视频配置的 RTP 启用。解复用器继续解析，暂不向播放器交付这个节目开头的音视频包，直到首个带有效 PTS/DTS、关键帧标记和已知配置的视频包。等待超过 3 秒或节目变化会恢复原交付路径。沿用原有时间戳原点、播放时钟、解码器和渲染选帧。删掉标记即可让下次开流回到原路径，测试两臂无需重启 Kodi。新增日志记录 extradata 长度变化、跳过的包数以及重同步时音频和视频的状态。

下一次 decoder/image 将只因本补丁清 Kodi 包缓存。ARM 产物可用后，在与上一轮相同的 16 MiB 实际 socket 缓冲下，对同一北京 4K HDR 源按关、开、开、关复测。先确认开臂命中 `waiting for HEVC` 且以 `first video` 结束，同时每轮核对 UDP 零丢包。记录切台至首帧、持续出帧、音频开始与 PTS 差，再走真实 PVR 和 CCTV-2 回归。超时退回、无码流重开或缓存溢出样本单独记录。补丁已零 fuzz 应用于固定 Kodi 源，主机提取的实际控制函数通过默认关闭、有效关键帧、超时、节目变化、普通 H.264、MPEG-TS 和纯音频检查。构建缓存及既有启动计时回归通过。ARM Kodi 构建、实机和音画验收待完成。

**2026-12-20 从既有零丢包日志补出第一次开流时的轨道状态。** 02:57:17.222 探测返回后，Program 400 的轨道 0 是 50 fps HEVC，但没有宽高。轨道 1 的 AC-3 已有 48 kHz、5.1 和 448 kb/s。音频在 02:57:17.342 进入同步。02:57:18.824 解复用器报告流变化，节目号、轨道索引、编码和音频参数在两份描述中一致，视频此时才有 3840×2160。播放器再次选择两个默认轨道，随后视频同步使用已运行的时钟。该差异与 `ParsePacket` 在首次取得视频 extradata 时同时更新宽高、`IsProgramChange` 检查 extradata 长度一致。轨道 dump 没有 extradata 字节数，尚不能宣称已经实测锁定具体判断。

固定源码的直连 RTP 会进入 `m_streaminfo`，正常情况下没有为 RTP 设置 `m_checkTransportStream`。因此 `IsTransportStreamReady` 可以在视频配置未齐时放行音频。现有 MPEG-TS 等待路径可作最小对照。只对已经识别到 HEVC 且探测结束时仍缺视频配置的 RTP 启用现有就绪判断，同时核对它对首个 DTS 原点与音频丢弃的影响。验收用相同 HDR 源和零 socket 丢包条件，记录初始 extradata、首个有效 DTS、音频开始时刻和视频首帧。保留同频道稳态流变化、CCTV-2 与纯音频回归。没有调整播放时钟或驱动。轨道对照原始记录为 `cloud-artifacts/50504106642/hdr-zero-loss-stream-description-20261220.log`。[解复用及就绪检查](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp#L528)

**2026-12-20 零丢包时的 Kodi 重同步分支已对上实机。** `CDVDDemuxFFmpeg::Read` 先 `ParsePacket` 再判断 `IsProgramChange`。命中后重建流描述并返回 `DMX_SPECIALID_STREAMCHANGE`，播放器据此调用 `OpenDefaultStreams(false)`。零丢包轮在 02:57:18.824 报告流变化，随后在 02:57:19.645 命中 `VideoPlayer::Sync - Video - Waiting`。这个分支将现有约 1.080 秒的播放时钟发给视频线程，未按首个约 3.737 秒的视频 PTS 重新同步。源码条件为视频已到 `SYNC_WAITSYNC`，且视频被标记为延续同步或音频已进入同步。现有日志仍未区分两个条件，也未标明是 `IsProgramChange` 的哪项变化触发。下一步只补原因、音视频状态和首个可呈现帧时间，再对照等待视频后才提交共同起点的方案，验收时同时检查音画同步。[解复用源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDDemuxers/DVDDemuxFFmpeg.cpp#L1085) [同步分支](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/VideoPlayer.cpp#L2042)

**2026-12-20 构建 50504106642 的 ARM FFmpeg 实测。** 在 U 盘现有系统上仅让 Kodi 临时加载该镜像的 `libavformat.so.60.3.100`。构建包含 `b902033cb6`，云端日志确认补丁应用且编译。用同一盒子直接调用新旧 FFmpeg 并发送相同 4 MiB URL 请求时，旧库的 RTP socket 为 768 KiB，新库实际达到 8 MiB，证明选项抵达内核。Kodi 的 RTP URL 若把 `?` 直接跟在端口后，应用内部日志显示查询串已消失。写成 `rtp://组播地址:端口/?buffer_size=8388608`，同时暂时允许内核接受 8 MiB 请求，Kodi 确实得到 16 MiB 的 `SO_RCVBUF`。本轮打开的是与 PVR 同源的直接 RTP，未改变频道表或私人预设。

在 Kodi 的三轮同源对照里，8 MiB 实际缓冲的两轮分别溢出 332 和 2,591 个 RTP 数据包，默认实际 416 KiB 的一轮溢出 271 包。切入的 GOP 位置及解复用暂停不同，单轮之间不能用丢包数评估固定比例。随后 16 MiB 实际缓冲的两轮 RTP 数据套接字和系统 `RcvbufErrors` 增量均为零，峰值排队约 4.57 和 1.97 MiB。两轮从 8 到 9 帧仍约 3.25 秒，分别在切台应答后约 5.71 和 6.70 秒观察到第九帧。后一轮渲染实读为首帧 PTS 3.737 秒，`renderPts` 1.147 秒，相差 2.589 秒，随后等了 2.64 秒到第九帧出队。证明消除内核丢包后仍有单独的播放时钟等待。预定 24 MiB 对照因切回时 Kodi 正在换频道，`Player.GetItem` 瞬时失败而未发出打开请求，未计入结果。

下一项白盒核对 FFmpeg `stream change` 后仅视频重新打开、音频时钟早已开始的路径，取首个可解码视频时间戳、当时的音频播放点和实际选帧。随后在真实 PVR 频道做重复对照及音画主观验收。内核上限、诊断日志和音量已恢复，已切回 CCTV-2。临时预加载项已移除，当前 Kodi 进程仍加载新库，下次重启服务恢复原库。原始日志位于 `cloud-artifacts/50504106642`，包括 `ffmpeg-direct-api-rtp-20261220.log`、`hdr-kodi-rtp-url-slash-20261220.log`、`hdr-kodi-rtp-burst-capacity-20261220.log`、`hdr-16mib-queue-clock-20261220.log`。

**2026-12-19 接屏复测确认队首等时钟，并把上游丢包定位到内核 UDP 接收缓冲。** 同一 boot 先建立 CCTV-2 持续解码，再切北京 HDR。第一轮 HDMI 维持 1080p50。22:35:51.301 首帧靠 `forceNext=1` 出队。后续队首为 PTS 5.773 秒，`renderPts` 一度仅 1.433 秒，解码停在 8 帧，VSYNC 持续。约 4.4 秒后 `renderPts` 追至队首，22:35:55.696 第九帧出队，.698 进入正常按时间戳呈现。该轮将呈现等待和持续归还恢复对齐到同一个时刻，未做电视端主观验收。

另两轮同次切台取有线入口和 Kodi 日志。第一组网卡首包在接口应答后 0.178 秒，已解析视频 PES 无大于 1 秒的 DTS 间隔，Kodi 却在解码前检测到 1.04、1.06 秒的前跳。第二组首包 0.212 秒，615 个视频 PES 的相邻 DTS 全为 20 ms，PTS 最大前跳 180 ms。两组被动抓包套接字均报告零丢包，分别观察到六次和四次 RTP 序号不连续，不能据此把每次不连续都计作一个丢失包。Kodi 的 FFmpeg 同窗仍报告大量缺包和损坏包。进一步单独采内核 UDP 套接字，PVR 原配置下 RTP 数据 socket 丢包增加 4,270，等于同窗系统 `RcvbufErrors` 增量。队列峰值 427,840 字节，FFmpeg 实际 `SO_RCVBUF` 为 425,984 字节。临时放宽内核上限至 FFmpeg 原请求 393,216 后，实际缓冲增至 786,432 字节，此轮仍丢 4,639 包。

直开同一 RTP 源的单轮对照中，默认实际 425,984 字节，内核丢 3,257 包。请求 URL `buffer_size=4194304` 并同时放宽内核上限，实际仍为 786,432 字节，内核丢 187 包。两轮起播相位不同，187 不能单凭这一对照用来承诺固定改善。FFmpeg 6.0.1 的 `rtp_read_header()` 没有把 URL 中的缓冲参数设置到已有的 `buffer_size` AVOption，故该轮没有验证到 4 MiB。decoder 源码补丁把 URL 选项交给现有 AVOption 校验和传递，使探测与 SDP 重开共用该请求。下一步是确认新二进制实际拿到请求的 socket 缓冲，比较重复切台的 socket 丢包、解复用迟滞和 HDR 出队，并另验无参数的 CCTV-2。当前未部署。原测试的频道、静音、帧统计和内核上限均已恢复。

原始日志位于 `cloud-artifacts/50193322269`，文件前缀为 `hdr-actual-render-queue`、`hdr-render-and-packet`、`hdr-packet`、`hdr-transport-warnings`、`hdr-kodi-udp-drops`、`hdr-kodi-rmem-max-trial` 和 `hdr-direct-rtp-buffer-compare`。[FFmpeg RTP 的 buffer_size 说明](https://ffmpeg.org/ffmpeg-protocols.html#rtp)

**2026-12-19 从三轮 HDR 原日志补齐有效 PTS 和播放时钟。** 以各轮 3840×2160 渲染配置为界，排除切台前残留的上一频道帧。第一轮首个候播帧 PTS 4.161 秒、时钟 0.345 秒，候播差约 3.815 秒。第八次提交尝试后日志隔约 3.77 秒恢复，下一候播帧的差降到 198 ms。第三轮首帧 PTS 3.901 秒、时钟 −0.095 秒，候播差约 3.995 秒。第八次提交尝试后约 3.95 秒恢复，差降到 200 ms。两轮的解码帧和 V4L2→显示提交计数都在同一窗口恢复推进。

第二轮首个候播差约 2.462 秒。随后候播帧 PTS 从 1.853 跳到 3.653 秒，第一批八帧之后约 2.31 秒恢复一小段，再隔约 1.80 秒进入连续提交，此时差降到 193 ms。同轮在解码器打开前，`CheckContinuity` 已记录输入解复用包 DTS 向前约 1.70–1.74 秒。该日志是检测到间隔，未记录采纳时间戳校正。首次出现间隔的阶段已移到解码前，当前数据仍无法区分组播线上本来就有间隔，还是本机接收、解复用或 Kodi 时间戳处理造成。

固定 Kodi 源码中，`OutputPicture` 记录的是准备送入渲染队列的帧、调用 `WaitForBuffer` 前采的时钟和返回的队列/丢弃缓冲数量；该日志不能独立证明帧已入队或电视已呈现。实际选帧按 `renderPts >= nextFramePts`，另有强制推进分支。三轮的候播差和恢复时点支持同一播放时钟积压机制。本轮旧日志不含 `LOGAVTIMING` 的实际队首逐帧记录。原始证据为 `cloud-artifacts/50193322269/live-4k-hdr-repeat-player-clock-20261219.log`、`live-4k-hdr-repeat-render-demux-20261219.log` 和上一轮计数日志。下一轮接屏后在同一次切台对齐解复用 DTS、有效帧 PTS、实际队首 `nextFramePts` 和 V4L2 提交，区分源时间戳与本机修正。固定 Kodi 的 `debug.setextraloglevel` 是整型列表，短时加入 `LOGAVTIMING=262144` 和 `LOGVIDEO=32768`，同时开启组件与调试日志。先用正在解码的 CCTV-2 确认出现 `frameOnScreen / renderPts / nextFramePts` 和 `CAMLCodec::DequeueBuffer`，采样结束后恢复原设置。当前 HPD 和 ready 均为 0，保持正在运行的 CCTV-2，未重播。[Kodi 同步源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/VideoPlayer.cpp#L2016) [渲染选帧源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/VideoRenderers/RenderManager.cpp#L1146)

**2026-12-19 CCTV-2 延迟起播后，三轮北京 4K HDR 均复现停顿。** 同一 boot，先前超时的请求到 21:53:30 才进入 `VideoPlayer::OpenFile`，连续四条指向同一频道。之后 H.264 帧计数持续增加。改用已配置的本机 HTTP JSON-RPC，三轮切台均确认 CCTV-2 解码推进后才切入 HDR。以切台接口应答计时，三轮分别于 3.00、3.50、3.00 秒首次观察到 4K HEVC 出帧，约 7.75–8.00 秒后均进入持续约 50 fps 的阶段。首轮在 12 帧停约 3.75 秒，第二轮先在 8 帧停约 2.25 秒、后在 13 帧再停约 1.75 秒，第三轮在 11 帧停约 4.25 秒。HDMI 始终为 1080p50。此轮无法用启动同步日志的无效视频 PTS 计算三轮各自的候播量，软件计数也没有电视画面验收。下一项按同一时钟记录候播队首有效 PTS、播放时钟和 ppmgr 首次持续归还，区分时钟等待与帧未归还。节目单改动单列在 [TODO](TODO.md)，与本次已进入解码后的停顿分别验收。切回 CCTV-2 并恢复原静音和帧统计值。原始记录为 `cloud-artifacts/50193322269/live-4k-hdr-repeat-recovered-20261219.log`。

**2026-12-19 直播重复切台受阻，独立组播采样已完成。** 版本仍为 `21.3-Omega_devel_20261218003634`，boot 为 `0ea0af6f-7fcb-441a-b71f-26cf34aeecf5`。盒子有线直接收组播，CCTV-2 与北京 HDR 首包分别为 0.062、0.094 秒。另三组北京 HDR 从加入组播到收齐参数集并看到 IDR 分别为 0.291、0.570、0.851 秒。三组首个视频 PES 比首个音频 PES 的 PTS 晚约 0.82–0.99 秒。采样绕开播放器，只说明这三组的入口和关键帧抵达情况，不能用来替代上一轮 Kodi 内部的 4.45 秒待播观测。

本次 Kodi 启动阶段有节目单请求超时，频道表后来已可读。自动播放日志出现 CCTV-2 请求，但无 `VideoPlayer::OpenFile` 或解码会话。单独重启 Kodi 后仍无法建立 CCTV-2 基准。TCP 9090 连简单查询也超时，已配置的本机 HTTP JSON-RPC 可以读取节目表、音量和播放器，但 `Player.Open` 等待 10 秒仍超时。两次主线程采样均在 GUI/GLES 执行，分别见清屏等待和纹理绑定，期间 Mali GP、PP 和 HDMI VSYNC 中断都继续增长，因此单次清屏栈不足以判定 GPU 锁死。当前只定位到频道打开尚未进入 VideoPlayer，未完成 HDR 复测。HTTP 收尾确认静音恢复为关、帧统计恢复为 `N`。

下一项先建立可见或计数持续增长的 CCTV-2 基准，再按原方案记录三次 HDR 切台。当前记录在 `cloud-artifacts/50193322269/` 的 `live-ipv4-ingress-20261219.log`、`live-4k-hdr-gop-20261219.log`、`live-4k-hdr-repeat-http-20261219.log` 和 `kodi-pvr-stall-threads-20261219.log`。

**2026-12-19 北京卫视 HDR/SDR 直播切台对照。** 从 CCTV-2 分别切到北京卫视超高清 HDR 和 SDR，最后恢复原频道与音量。两路 HDMI 都是 1080p50、YUV444 12-bit、BT.709 SDR。HDR 实际源为 3840×2160@50 HLG，点播后 3.00 秒到 8 帧，7.50 秒首次观察到第 9 帧及 ppmgr 回收，之后约 50 fps。同步时首视频 PTS 3.385 秒，播放时钟约 −1.067 秒，两者相差 4.45 秒。Kodi 实时分支用音频 0.448 秒减缓存 0.515 秒再减 1 秒，符合实读。HDR 硬解错误和掉帧启动时各累加到 25，连续出帧后持平。

SDR 实际源为 3840×2160@25，约 4.25 秒首次观察到该解码会话出帧，6.50 秒见 ppmgr 归还，8.50 秒后稳定推进，错误和掉帧各止于 27。SDR 同步日志首个 video start PTS 为无效值，不能套用 HDR 的有效 PTS 算式。两路切台均保持 HDMI 模式，用户画质和停顿反馈待确认。该轮证实 HDR 直播同样存在起播等时钟；需要多轮切入不同 GOP 位置才能评价最佳和最差切台时间。原始证据在 `cloud-artifacts/50193322269/live-4k-hdr-sdr-20261219.log`。

**2026-12-19 保留原始 PTS 的关键帧裁剪。** 原始 PAT/PMT 引导，从首个带 VPS/SPS/PPS 的 HEVC IDR 所在 PES 开始保留视频，音频从时间戳最接近的完整 PES 保留，首个音视频 PTS 相差约 8.5 ms。保留的数据包未改写，未重新编码。接屏重试中 FFmpeg 探测耗时 1.38 秒，点播后 1.70 秒首见送出帧，1.95 秒的同一采样点已越过第 8 和第 9 帧，最终新增 443 帧。Kodi 此轮先进入视频启动同步，首次有效画面的 PTS 约 0.009 秒，初始等待为负。实测消除了此前 1.5 秒的出帧平台。样片静音，普通直播、主观音画同步和启动首帧画面尚待独立验证。Kodi 复测后已解除挂载并校验原文件，恢复原节目和设置。采样见 `cloud-artifacts/50193322269/connected-4k-idr-trim-retry-20261219.log`。

第一次尝试在停止正在播放的 CCTV-2 时，Kodi JSON-RPC 超时并崩溃，裁剪样片尚未发出打开请求。系统自动重启 Kodi，故障线程显示 `JSONRPC::CTCPServer::Announce` 调入空地址，原因未定。重试直接打开样片，完成播放与恢复。服务与崩溃栈在同目录 `connected-4k-idr-health-20261219.log` 和 `connected-4k-idr-crash-stack-20261219.log`。

**2026-12-19 原样片文件缓存对照。** 同 boot 原 TS，先对单文件用 `POSIX_FADV_DONTNEED` 请求清出页缓存，再在下一轮提前顺序读完整个样片。两轮均用 strace 限定样片路径记录读取，存在跟踪开销；没有逐页验证缓存驻留。冷、热两轮 FFmpeg 探测分别约 2.16、1.91 秒；整段跟踪中样片读取的最长单次调用分别约 200、17 ms，累计约 1.95、0.88 秒。点播到第 8 帧分别 3.67、3.18 秒，点播到第 9 帧分别 5.42、4.93 秒，8 到 9 帧两轮均约 1.75 秒，各送出 451 帧。热缓存减少解码前等待约半秒，没有缩短出帧后的平台。此前 14 秒流探测未复现，无法归因于 U 盘。两轮均恢复原节目和静音状态，原始日志在 `cloud-artifacts/50193322269/connected-4k-demux-{cold,warm}-20261219.log`。

**2026-12-19 同路径音轨时间戳复验。** 对照与调整版均先写入临时副本并同步，然后绑定同一路径播放，原视频数据相同。两轮 FFmpeg 探测流信息分别耗时 1.534、1.514 秒，打开解码器分别在点播后 1.575、1.552 秒。两轮均约 1.96 秒达到 8 帧，到第 9 帧分别为 3.465、2.711 秒，稳态最终新增 442、448 帧。可复现的短卡差约 0.75 秒。更早一轮原样副本在同一探测函数内等了 14.126 秒，后续取帧平台也存在；这一长等待仅观测一次，底层原因未确定。该轮停止后临时挂载仍被 Kodi 占用，已单独解除并校验原片。延长采样的两轮均完成清理、原文件校验及节目和开关恢复。静音对照仅用于验证视频等待，对整体 A/V 同步没有主观验收。采样文件为 `cloud-artifacts/50193322269/connected-4k-matched-{control,shifted}-long-20261219.log`，长探测的独立日志后缀为 `matched-control-demux-20261219.log`。

**2026-12-19 音轨时间戳对照成功出帧。** 在同一 boot 中把临时副本绑定到 Kodi 已知的原样片路径，文件内容只平移 PID 402 音轨 PTS 85,728 ticks（0.953 秒），视频和 PCR 保留。Kodi 实读首帧视频 PTS 从 2.633 变为 1.680 秒。同步后时钟从 1.052 变为 0.972 秒，首批候播差从约 1.58 秒缩到约 0.71 秒。8 至 9 帧以及 ppmgr 首次归还之间的采样差从 1.50 秒缩到 0.75 秒，与播放时钟差变化吻合。调整轮在点播后 3.47 秒达到 8 帧、4.22 秒达到 9 帧；原版是 1.96 和 3.47 秒。因此短卡缩短，但调整轮第 9 帧的总启动时间更长。调整轮共新增 448 帧。测试静音，音画主观同步未验。已解除临时挂载并核对原文件 SHA-256，恢复原节目、静音及调试开关。原始证据在 `cloud-artifacts/50193322269/connected-4k-audio-shift-bind-20261219.log`。

**2026-12-19 音频 PTS 对照未取得有效播放。** 对原 TS 的 PID 402 的 341 个 PES 时间戳加 85,728 个 90 kHz ticks（约 0.953 秒），使首个音频与首个视频 PES PTS 相同。离线逐包对照只有这 341 个包的音频 PTS 字段改变，视频 PID 401 SHA-256 与原片一致。Kodi JSON-RPC 对临时路径返回 Invalid params，事件服务路线记录了 OpenFile，但没有在采样时段形成活动播放器或 HEVC 出帧。因此没有取得调整后的首批解码帧 PTS、同步时钟或停顿时长。本轮对照不能用于判断改变首 PES PTS 的效果。临时文件已清理，统计与两项调试设置均已关闭，确认未静音，恢复 CCTV-2 的请求成功。原始记录在 `cloud-artifacts/50193322269/connected-4k-audio-shift-long-20261219.log`。

**2026-12-19 接屏 4K 开播定格定位到 Kodi 初始播放时钟。** 同 boot 在一轮临时 Kodi 调试日志中，所报音频起始 PTS 0.288 秒、已缓存 0.516 秒、音频队列 32%，首个视频 PTS 2.633 秒、视频总缓存 0.100 秒。固定 Kodi 源码的本地文件同步分支先取音频起点减已缓存时长，再以 `40 ms × 音频队列百分比` 限制超前量。代入得到约 1.052 秒，和实读 `GENERAL_RESYNC(1051578.435350)` 一致。此时首批视频帧仍比时钟超前约 1.58–1.69 秒，样本 1.96–3.21 秒 `dq_ok` 保持新增 8、`q_display` 保持新增 1、VSYNC 持续增长。下一条有效视频输出日志的时钟已追到 2.607 秒，候播差降至 185 ms，帧归还恢复。与独立 ioctl 采样约 1.72 秒才归还第二帧吻合。定位适用于该本地 TS 和本轮接屏播放，保留直播和其它样片的独立验证。已恢复 CCTV-2、静音与调试设置。日志 `cloud-artifacts/50193322269/connected-4k-kodi-clock-20261219.log` 及 `connected-4k-kodi-debug-20261219.log`。[固定 Kodi 播放器同步源码](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/VideoPlayer.cpp#L1909-L1960)。

**2026-12-19 4K 开播短卡与接屏清晰度。** 同 boot 在默认播放设置下对 Kodi 的 `/dev/video10` 做限时 ioctl 跟踪。第一帧 QBUF 距 DQBUF 约 25 ms，第二帧已取出后约 1.72 秒才发出 QBUF，请求发出后继续推进；此前两轮未跟踪 ioctl 时也有约 1.5 秒平台。优先跟进 Kodi 提交下一帧前的启动同步与渲染等待。跟踪未覆盖 Kodi 内部时钟决策。

用户认为同一电视上 4K 样片看起来比 CCTV-2 高清更软。样片解码为 3840×2160@50；播放中的 HDMI 实读为 1920×1080p50、YUV444 12-bit、BT.709 SDR，CCTV-2 恢复后这些输出参数相同。该次电视 EDID 未声明 2160p 或 HLG。两套节目不可直接作清晰度定量比较；需要同源 HLG 样片与预先转换的 1080p SDR 参考逐场景对照，才能判断盒子的缩放或 HLG 转 SDR 是否造成额外差异。静音测试结束已恢复 CCTV-2、音量及统计开关。原始日志在 `cloud-artifacts/50193322269/connected-4k-ioctl-20261219.log` 与 `output-quality-20261219.log`。

**2026-12-19 构建 50193322269 晚接后的接屏 4K 首播。** 用户先确认 CCTV-2 画面正常。在同一 boot `f648a9d8-7de0-4d81-8c9f-adc013e3a10b` 静音打开原样片，保持 HPD=1 和默认回收路径。播放请求后 1.96 秒达到新增 8 帧，3.46 秒首见 ppmgr 归还，随后约 50 fps，整轮新增 446 次 HEVC 送出。V4L2 队列满及取帧竞争计数均未增加，直接归还计数保持原值，VSYNC 全程推进。确认恢复原节目和音量，帧统计开关恢复原值。原始日志在 `cloud-artifacts/50193322269/connected-4k-20261219.log`。同 boot 重播新增 445 次 HEVC 送出，1.95 秒达到 8 帧，3.45 秒首见 ppmgr 归还。VSYNC 全程推进，队列满及直接归还计数均未增加。已恢复原节目和音量。用户确认重播开头短暂定格，随后画面正常。两轮到 8 帧的平台期间，`dq_ok` 已增加 8，`q_display` 及 ppmgr 取帧只增加 1，ppmgr 归还始终为 0，视频 PTS 停在 `0x39d7f`，VSYNC 继续增长。最先可见的积压在 V4L2 已交给用户态至进入显示队列之间。源码中 Kodi 的 `CAMLCodec::ReleaseFrame()` 调用 `VIDIOC_QBUF`，有画面时可用 Kodi 视频日志对齐首批取帧、ReleaseFrame 及播放器启动同步，无需为此重新构建。现有采样没有提供导致释放延迟的具体条件。重播采样在 `cloud-artifacts/50193322269/connected-4k-repeat-20261219.log`。

**2026-12-19 构建 50193322269 晚接 HDMI 与现有 IPTV 播放。** 无屏启动的 boot `f648a9d8-7de0-4d81-8c9f-adc013e3a10b` 未变。最近一次 plug-in 于内核时间 50761.98 秒完成，`rc=0 ready=1 vic=31 encp=1`，此后采样确认 HPD=1、1080p50，4.5 秒内 VSYNC 增加 225 次。Kodi 当时已在播放 CCTV-2 高清，H.264 帧计数增加 211，ppmgr 上游 get/put 各增加 213，错误和丢帧计数在窗口内各保持 2。保留原频道，未启动本地 4K 样片。此轮验证了晚接后的时序及帧流恢复，电视画面、接着电视冷启动的 BL33 接管及 VDIN 回采仍待验。原始记录在 `cloud-artifacts/50193322269/late-attach-20261219.log` 和 `connected-existing-playback-20261219.log`。

**2026-12-18 构建 50193322269 无屏实机验收。** `775294e2ca` 的 decoder/image，VDIN capture 开、source trace 关。只更新 U 盘启动文件，保留现有 1080p50 引导脚本及用户配置。七个文件写入后 SHA-256 一致。首次更新的 SSH 超时，回读确认旧启动集仍与备份匹配。软重启旧版后 FAT 自检生成恢复文件，将该文件校验后移至同一 U 盘数据分区；用独立任务重新部署。当前运行 `21.3-Omega_devel_20261218003634`，boot `f648a9d8-7de0-4d81-8c9f-adc013e3a10b`，`/flash` 为只读挂载的 `/dev/sda1`，`/storage` 为 `/dev/sda2`。回滚目录为 `/storage/e900-backups-50193322269/before`。回滚与早期恢复文件均留存。

同 boot 的 HPD=0、VSYNC IRQ 增量=0。Kodi 在无 EDID 的既有等待超时后启动，JSON-RPC 可用。Wi‑Fi `192.168.31.102` 可达网关，收发错误计数为零；蓝牙 hci0 显示已上电；VDIN sysfs 存在，中文插件和 IPTV Simple 已打包，已有配置加载 167 个频道。无 IPTV 专网，未验直播。蓝牙只验控制器状态，未验遥控。

同一 4K 样片各采 16 秒。默认路径复现 8 帧，`dq_full=0`、`dq_get_empty=0`、`dq_no_provider_frame=10201`，`q_display=8`，HEVC 输入仍有 15 块，`not_run_ready=6763`。仅打开无屏直接归还后，首播和 Stop/replay 分别新增 447、446 次 HEVC 送出，以及 443、441 次直接归还。三轮 HEVC 前端均从 498 MHz 升至 664 MHz，退出后时钟引用回到 0、解码器已释放。已恢复 `e900_frame_stats=N`、`e900_headless_recycle=N` 和原静音状态。结论仅覆盖无屏下的帧推进及回收，电视接管、晚接和 VDIN 像素回采留待接电视。原始日志在 `cloud-artifacts/50193322269/` 下的 `postboot.log`、`headless-4k.log`、`after-headless.log`。

**下一版 4K 帧归还采样。** 新增主实例计数，按需向 `/sys/module/amlvideodri/parameters/e900_frame_stats` 写 `Y`，先采空闲基线再开播，结束写回 `N`。按同一轮前后增量比较 `dq_ok`、队列满 `dq_full`、上游未就绪 `dq_no_provider_frame`、取帧竞争 `dq_get_empty`、进入显示链 `q_display` 和直接归还 `q_direct`。`e900-debug.py flow` 已同采这些计数、回收开关、VSYNC、ppmgr/DI 和 HEVC 调度。先在接屏正常的状态重跑同一 4K 样片，确认 8 帧平台最先变化的计数，再验无屏回收和保护条件。计数始终默认关闭，开关无持久写入。已有的 4K 旧版对照保留，避免为采集工具单独构建。

**2026-12-18 同一旧 U 盘版，接 HDMI 冷启动对照。** 新 boot `f07c5814-8ed2-437d-be3a-aa6163a78b0a`，1080p50、HPD/ready 均为 1。播放前 IRQ 29 一秒从 1762 增到 1813。原 4K 样片首播和重播一开始均累积约 8 帧，随后分别在播放请求后约 4.21 秒、3.46 秒观察到 ppmgr 开始归还并继续出帧。正常播放窗口显示提交约 50 帧/秒，两轮分别新增 441、443 帧。用户目视确认首播正常。两轮之间及结束后恢复原 PVR 频道，最终日志确认已切回，静音还原为关闭。冷启动链路可用时，启播仍有约 1.5–2 秒的 8 帧平台，但没有晚接无信号时的持续停顿。新版 BL33 接管与晚接恢复仍待各自验收。原始采样在本机 `coreelec-audit/brtv-4k-hdmi-20261218/connected-cold-{first,replay}.log`。

**2026-12-18 旧 U 盘版晚接 HDMI，原电视无信号，4K 仍停在 8 帧。** 保持原来无屏启动的 boot `accdf597-c52d-4b8c-9230-3d75130529cb`。晚接后 TX 日志两次 plug-in 并配置 VIC 31，实际 4K 样片采样窗 17 秒内 HPD=1、HDMI ready=1、1080p50，但共享 IRQ 29（`osd-vsync, vsync`）全程为 1，video ready 为 0。Kodi 确认打开原样片，新增送出帧 8（95→103），ppmgr 上游 get 0→7、put 始终为 0，输入留有 698,036 字节／14 块，`not_run_ready` 升至 7,032。用户确认电视提示无信号。本轮证明物理接线但显示链未恢复时会重现帧滞留，未覆盖接线冷启后的有信号播放。样片已停止，旧 PVR 已重新发出打开请求。恢复静音的 JSON-RPC 回复未确认。原始采样归档在本机 `coreelec-audit/brtv-4k-hdmi-20261218/first.log`。下一项是在原电视已开机且选对输入时，保持 HDMI 接着从同一旧 U 盘冷启，先验收菜单和 VSYNC，再跑同片；不在当前无信号会话重复播放。

**2026-12-17 无 HDMI 帧回收修复（0094）。** V4L2 的 `QBUF` 已结束用户态对帧的使用，但普通路径交给显示队列后还要等 ppmgr／VSYNC 归还。新分支复用 `amlvideo_vf_put()`，将出队帧直接返还原 provider，并发送现有 PUT 通知。只在有 HDMI TX 驱动、当前 HPD=0、主视频实例且明确启用无屏模式时运行。开关默认关闭，保留无屏采集和其它输出用例。它只处理启用后收到的 QBUF，因此要在播放开始前设置，不回收已经交给下游的帧。

验证使用 decoder/image 的 U 盘启动。在停止播放且 HDMI 未接入时，向 `/sys/module/amlvideodri/parameters/e900_headless_recycle` 写 `Y`，播放保留的同一份 4K HLG 样片。观察出帧持续越过 8、HEVC 输入继续消费、Stop/replay 再次成功。之后写回 `N`。接原电视以默认路径复测同片首播与重播，再播 CCTV-2。无屏回收只验证已定位的无屏停顿，接电视时的 4K 黑屏或卡顿需按接屏会话判断。主机测试覆盖原始补丁顺序、逐帧单次归还、索引停止点、关开关、HPD=1、副实例；ARM 与实机待验。

**2026-12-17 北京卫视 4K HLG 本地启播停顿。** 该故障可在无 HDMI 时复现，与此前需要画面确认的 VD1 进出层实验保留各自验收。样片 SHA-256 为 `49ae794505a4dc3ec3c4eea2c2e60c3e0151f18092e08825163bca43e43bd489`。在 U 盘 boot `accdf597-c52d-4b8c-9230-3d75130529cb`、HPD=0 下，原片在启动请求后 2.28 秒到 8 帧，观察到 10.03 秒仍为 8。对照样片使用原始 PAT/PMT，直接从包含 VPS/SPS/PPS+IDR 的第一个完整视频 PES 开始，不重编码。通过本地 JSON-RPC 确认实际打开后，解码器于 2.39 秒打开、2.62 秒到 8 帧，16.07 秒仍为 8。4.81 秒记录音频同步误差约 -1.73 秒。先前两次用事件服务触发对照，一次到采样结束前才打开，另一次未观察到目标文件打开，均不用于结果。已切回 CCTV-2 并清理盒子上的临时对照片。

这次裁切将首个带参数集的 IDR 提前约 1.68 秒，但首视频 PES 的 PTS 仍比首音频 PES 晚约 0.94 秒，原片约 0.95 秒。可排除“只能等首个带参数集的 IDR”作为单一解释，音视频起始时间差保持可疑。下一轮先对照是否存在音频时钟选择或呈现队列满，捕捉 `PLAYER_STARTED`、`GENERAL_RESYNC`、当前时钟、队首 PTS 及可用呈现槽，之后再做同一视频的无音轨对照。CCTV-2 高清和旧 720p HEVC 需保留为回归。


**2026-12-17 同 boot 无音轨与 V4L2 对照。** `accdf597-c52d-4b8c-9230-3d75130529cb`，HPD=0。无音轨版只把音频 PID 402 的 3,410 个 TS 包替换为等长空包，并在 22 份 PMT 移除音频条目、重算 CRC。视频 PID 401 的全部 TS 包和 PCR 保持逐字节一致，视频包 SHA-256 为 `d8ce8cdb94e8b6ba12dd32021eeb89bcca35a5493881d728812121dba832bd58`。原片在 1.869 秒到 8 帧，13.04 秒仍为 8。无音轨版经 event server 打开后在 2.072 秒到 8 帧，16.051 秒仍为 8，日志无音频打开，`GENERAL_RESYNC` 对齐到 1.580 秒，首帧 PTS 1.680 秒。两次均统计到 544 条解复用视频消息、111 条进入硬解的 AddData 日志、8 次出帧。首次无音轨尝试的 JSON-RPC 请求返回 Invalid params，未打开文件，不计入对照。无音轨仍卡住，音轨或音频主时钟不是触发的必要条件。

两次分别借出 8 个 V4L2 帧，日志里相同索引全部调用 ReleaseFrame。原片另一次用 strace 跟踪：第 3 秒有 8 次 DQBUF 成功，随后第 4–8 秒记录到 939 次 DQBUF 返回 EAGAIN，无新增成功；实际核到 6 次 QBUF 返回成功，其他归还以 Kodi 日志记录为准。最后一次观察到的 HEVC 写入在第 5 秒，随后仍持续读输入缓冲状态并尝试取帧。这把长停顿缩到 **Amlogic 解码输入与帧提供者的交互**。上层没有完全停止轮询，且归还早于持续卡住。驱动 `vidioc_dqbuf` 在内部队列满、上游 `vf_peek` 为空或 `vf_get` 失败时都可返回 EAGAIN，现有轨迹尚未区分这些分支。

固定 CoreELEC Kodi 源码中，frame 模式在没有取到画面且硬解输入缓冲仍高于 10% 时返回 `VC_NONE`。`ProcessDecoderOutput()` 对 `VC_BUFFER` 才直接返回 false，主循环可因此继续优先处理控制消息。停前日志中的约 13% 是送包时估算值，不是停顿期间 ioctl 的回读。下一轮读取实际缓冲和 `vdec.h265.00` provider 计数，区分是该分支压住送包，还是驱动仍握有不可交付的帧。保持旧 720p HEVC 与 CCTV-2 对照。已切回 CCTV-2，恢复诊断开关和静音状态，删除临时无音轨版，原片保留。[固定 Kodi AMLCodec](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/DVDCodecs/Video/AMLCodec.cpp) · [固定 Kodi VideoPlayerVideo](https://github.com/CoreELEC/xbmc/blob/acc0fc66bc6af69c31a93c5d17e36900343263b7/xbmc/cores/VideoPlayer/VideoPlayerVideo.cpp)。


**2026-12-17 HEVC 调度拒绝与 DPB 图像槽实读。** 同 boot `accdf597-c52d-4b8c-9230-3d75130529cb`、HPD=0。卡在 8 帧时，输入队列先有 698,036 字节／14 个块，后有 779,693 字节／15 个块，首块始终为序号 96。软件 dump 的 `dsize` 不包含输入统计可能计入的对齐 padding，因此不把该值当成精确 ioctl 水位。decoder 为 `VDEC_STATUS_CONNECTED`、`active_mask=0`；`run_count` 与出帧计数不变，`not_run_ready` 从 62 增至 4,177，`input_empty=0`。盒子上不存在历史 720p 样片文件，该轮未运行 720p 对照。

运行时在同样的 8 帧停顿中，将 `run_ready_max_buf_num` 从 255 临时改为 0，保留 `is_new_pic_available()` 的四项空槽检查。2.5 秒内 run 保持 695、出帧保持 8，`not_run_ready` 继续增加，已恢复 255。另一轮用 `pic_list_debug=1` 只记录软件图像槽状态。最后三次分配后，空槽从 2 降到 1，再降到 0。最后一次分配表中有 12 个槽，8 个同时具有 `output_ready=1, vf_ref=1`，另外 4 个仍被标记为参考图像，3 个带待输出标记；与这轮得到的 8 帧吻合。该表取自最后一次分配时刻，非滞留期间寄存器转储。调试位和之前的 CCTV-2、静音状态均恢复。

至此已定位到没有可复用的 HEVC 图像槽。Kodi 归还 V4L2 索引后，`amlvideo` 把帧移到 `q_ready` 并通知下游，真正退回 HEVC provider 还要等显示链的 put。同 boot 无 HDMI 时 `osd-vsync, vsync` IRQ 累计仅 1 次，不能把这组无屏持续滞留直接当成接电视时的根因。接屏复测先在同一轮对齐显示 VSYNC 增量、ppmgr/DI 的 get/put、积压和 `not_run_ready`，找出返回帧的首个断点。此前接屏能恢复到约 50 fps，暂时保留原 DPB 计数和缓冲参数。


**2026-12-17 同步记录 HDMI、VSYNC 和各级帧回收。** `python3 e900-port/scripts/e900-debug.py flow --seconds 15 --interval 0.25` 将只读序列输出为 JSON Lines。可用 SSH 将脚本从 stdin 送进盒子，无需替换固件。先启动采样，再发播放命令或记录人为操作时间；每轮保留头部 boot ID 和完整时间序列。比较 `vsync_irqs`、`ppmgr` 的 get/put、DI 计数和 HEVC 输入块、核心状态，按同一播放会话判断哪一级先停。不要把无 HDMI 的采样当成接屏验收。

盒子 boot `accdf597-c52d-4b8c-9230-3d75130529cb` 完成 40 点的无 HDMI 参考采样。VSYNC IRQ 始终保持 1，停顿后 `ppmgr.get_dec_count` 从 1 增到 7 而 `put_dec_count` 为 0，ppmgr 供下游的 get/put 及 DI get/put/release 均为 0，视频 PTS 为 0。HEVC 保持 8 帧，779,693 字节／15 块在输入队列。旧显示路径源码中的 `get_dec_count` 是 ppmgr 从上游取帧次数，`put_dec_count` 才是其将上游帧还回的次数。本轮在无 VSYNC 时，证据支持帧停在 ppmgr 向下游交付之前。还需要接上原电视后比较启动停顿期间 VSYNC 是否推进，以及 ppmgr/DI 中第一个不再交付或归还的计数。最终脚本的 ppmgr 队列状态字段另在盒子上读回验证。原 4K 样片保留，已切回 CCTV-2。


**2026-12-17 无屏内部输出对照。** 同一 U 盘 boot `accdf597-c52d-4b8c-9230-3d75130529cb`，HPD 始终为 0。live DT 的 `dummy_venc` 已绑定，使用公开 vout sysfs 在原样片已经稳定停在 8 帧后将模式从 `1080p50hz` 改为 `dummy_p`（内部 ENCP，定义为 720×480@50）。模式读回命中，3 秒内 VD1 的共享 VSYNC IRQ 仍为 1，解码 run/帧数不变。ppmgr 读取上游帧 1→7、归还仍为 0，所读 `ppmgr_vframe_states` 可用数 7→1。源码核对该属性读的是 **ppmgr 的上游 provider**（此图为 amlvideo），对应的字段说明已校正。这个试验未实际产生目标 IRQ，不能用来判定恢复 VSYNC 后会发生什么。已恢复 1080p50、音量及 CCTV-2，无持久配置写入。


**49114068739 已部署到 U 盘（2026-12-14）。** 构建提交 `362ff1c7d4`，`decoder / image`。新版软重启后实际运行 `21.3-Omega_devel_20261213131728`，boot `bc1bd192-041b-48a1-bfbe-d0c5e659a333`，`/flash` 和 `/storage` 分别为 `/dev/sda1`、`/dev/sda2`。引导参数没有 DI 试验覆盖，实读 `e900_di_mc_trial=-1`、`e900_di_mc_mode=2`。Kodi 已启动，JellyCon 插件和授权文件仍在，持久网络日志通过 Wi-Fi 收到同 boot 的 `E900_DEPLOY_NETLOG`。U 盘 `/flash/e900-rollback-before-49114068739` 保留上一套启动文件。同一 boot 随后完成 CCTV-1 首播和两次本地 HEVC 硬解试播。

**49114068739 的 HEVC 时钟实机验收。** 同一 720p SDR 样片首播和 Stop/replay 两轮均使用 `amvdec_h265`，各采样窗解码和显示提交均前进 150 帧，丢帧与解码错误计数为 0。前端每轮均从 498 MHz 提到 664 MHz，停止后引用归零。两轮启停窗内没有后端日志或负引用。仅验证该样片的运行和时钟，未获 HEVC 目视反馈。[记录](soc-gxlx2/A7-02-HEVC-CLOCK-SAO.md#49114068739-实机复验)。

**49114068739 的默认 DI 首播。** 用户目视确认 CCTV-1 高清播放正常。1080i H.264 进入默认多场 policy 5，HDMI 为 1080p50。活动 post MC 读到 `0x00080581`，有 7 个同场关联和 29 次活动读回；两次采样之间错误计数从 4 增到 10。Stop 后解码器释放，HDMI 回到 1080p60。此轮未得到退场紫闪的目视结果，也未完成新版 IPTV 重播的目视复验。原日志位于 `cloud-artifacts/49114068739/iptv-first-and-stop.log`。

**49114068739 的 IPTV 重播和第二频道。** 同 boot 按默认 DI 模式 2 静音重播 CCTV-1 高清，随后播放 CCTV-2 高清。两台均为 1920×1080、25 fps H.264，走多场 policy 5，HDMI 自动切至 1080p50，活动 post MC 均读到 `0x00080581`。关闭跟踪后两次稳态样本，CCTV-1 解码帧 751→1233，累计丢帧和两项错误均保持 1；CCTV-2 为 739→1146，累计丢帧和两项错误均为 0。两台停播后均释放解码器、恢复音量，HDMI 回到 1080p60。原始日志位于 `cloud-artifacts/49114068739/cctv1-replay.log` 和 `cctv2-alt-channel.log`。用户目视确认两台播放均正常，CCTV-2 开播前一瞬间绿闪，两次退场无闪烁，但有约 1 秒多的黑屏。两次 DI 注销均约 52 ms；从注销开始到 HDMI 1080p60 设置完成分别为 0.682 秒、0.546 秒，其中实际模式设置约 83 ms。其余可见黑屏时间与接收端重新锁定相符，尚未测量。CCTV-2 开播时 HDMI 确实由 60 Hz 切到 50 Hz；绿闪的像素来源未确认。原日志 `cctv-hdmi-transitions.log`。MC 关联结果不替代 0067 首帧 IRQ 时序的独立验收。

**49114068739 无需目视的检查。** 同 boot 预装 IPTV Simple `21.11.0.1` 与简体中文包均已启用，当前 Kodi 显示语言为简体中文、字体 Arial、时区 Asia/Shanghai；本轮未建立干净用户目录。当前 PVR 实例为启用，但 M3U 路径与 URL 均空，EPG 路径与 URL 也均空，电视列表 API 报错；此前直接打开组播地址的播放结果不覆盖 PVR 导入。eth0 / wlan0 同时有 carrier，分别绑定接口探测各自网关均通过，接口错误计数为 0。未插入 SD，当前 U 盘 DT 下没有 eMMC 设备，此次未覆盖 SD/UHS 与 eMMC；开机阶段记录三条 SDIO 响应超时，当前 Wi-Fi 仍通。蓝牙联通 BLE 遥控器保持原有配对，一分钟无操作观测期间未看到断连，普通待机重连待实际断开再测。原始日志位于 `cloud-artifacts/49114068739/headless-regression.log`、`pvr-readonly.log`、`bt-idle-watch.log`。

**49114068739 旧电视 HDMI 热插拔单轮通过。** 同 boot 菜单空闲，拔盒子端 HDMI 后 HPD/ready 为 0，约 7.0 秒后插回，HDMI TX 重新设置 VIC16，随后 HPD/ready 均为 1，输出保持 1080p60。用户确认重新接入后约 1 秒恢复菜单。Kodi 持续 active，观察窗内 journal 无重启记录，Kodi 日志未见 `EGL_BAD_ALLOC` 或窗口创建失败。普通热插拔结果不覆盖无 HDMI 冷启后晚接或深睡恢复。同时读取联通 BLE 遥控器仍为 Paired、Bonded、Connected，期间是否断后重连未连续覆盖。原日志 `cloud-artifacts/49114068739/hdmi-hotplug.log`、`hdmi-hotplug-kodi.log`、`bt-after-idle.log`。

**49114068739 IPTV 网线拔插单轮通过。** 同 boot 双网同时在线。拔盒子端 IPTV 网线后 eth0 丢 carrier、有线地址和默认路由一并撤销，Wi-Fi 默认路由保留，绑定 wlan0 可达家庭网关，监听所用 Wi-Fi SSH 一直在线。插回后约 7.1 秒由 `eth0` 恢复原地址与 IPTV 网关可达，双网恢复各自路径。随后绑定 eth0 接收 CCTV-1，5 秒采到 4137 个 RTP 数据报。此轮验证链路和组播恢复，未触发播放、休眠或 Wi-Fi 断开。原日志 `cloud-artifacts/49114068739/ethernet-hotplug.log`、`ethernet-hotplug-multicast.log`。

**49114068739 CCTV-1 HDMI 音频实测通过。** 同一 boot，前几轮按测试流程把音量临时设为 0，本轮保留用户音量且静音关闭。Kodi 选中 MP2 双声道音轨，ALSA 的 HDMI PCM 回读为 S16_LE、双声道、48 kHz，passthrough 关闭。用户确认有声、听感音画同步。本轮未覆盖多声道、直通或其它频道。原日志 `cloud-artifacts/49114068739/iptv-audio-cctv1.log`、`iptv-audio-alsa.log`。

**CCTV-1 退出紫闪待分离。** 稳态直播与重播画面正常，停播时电视下方约 1/4 短暂纯紫。DI 注销和 HDMI 从 50 Hz 回到 60 Hz 相隔约 0.99 秒，现有日志没有捕获紫色帧。固定 1080p60 对照未见紫色，但左侧约三分之一位置的底部仍闪过一个方块，停播期间实际无 HDMI 模式重配。下一项固定 1080p50，匹配原组播放刷新率。[日志时序和判据](DI-FACTORY-WHITEBOX-20261213.md#cctv-1-退出紫闪)。

**DI 多场黑屏于 mode 2 的 ENCP 回采恢复。** 49074745883 同片 8-bit 三组中，原样和只开 pre 均双黑，加入 post MC 后两张新鲜帧均为运动彩条。50 个 post 向量槽与 pre IRQ 匹配，49 次活动读回。已定位至本次试验的 post MC 路径，同 boot 再播彩条和 CCTV-1 高清直播均获用户目视确认；直播开流错误、单寄存器归因及其它隔行格式仍待验。U 盘保留 mode 2。[三组证据](DI-FACTORY-WHITEBOX-20261213.md#49074745883-实机-mode-2)。

**DI MC mode 0 稳态对照通过。** 49074745883 U 盘启动，旧 SYSTEM 的 975 个模块通过兼容性检查。同一 boot 延后 4 秒抓帧，直织两帧是运动彩条，默认多场两帧 RGB 全零。mode 1/2 继续使用相同的延时和 HDMI 模式。[结果与归档](DI-FACTORY-WHITEBOX-20261213.md#49074745883-实机-mode-0)。

**DI MC 同镜像对照 0091 已准备。** 开机只读 mode 0/1/2 依次为原样、仅 pre、pre 与 post。保留 8-bit，补了 CMA 平面限制、第四场 IRQ 关联、同槽 post 提交和活动 MMIO 读回。本地 ARM64 对象和采集器通过。下一步构建一次带 VDIN capture 的 decoder/image，用 U 盘新 boot 逐组采，关闭组须先复现双黑。[步骤与有效性判据](DI-FACTORY-WHITEBOX-20261213.md#0091同一-u-盘镜像的-mc-三组对照)。

**DI 运动补偿白盒复核。** 原机 GXLX2 从第 4 场起执行 `mc_pre_mv_irq()`，当前会跳过；post `0x2f70` 的色度与反向控制也落到旧布局。直接开 `mcpre_en` 缺每场的 MV/MCINFO 分配，放宽整个 DI CPU ID 又额外改 bit11。下一步是用固定 8-bit 的同镜像对照准备完整 MC 路径，核对分配、pre 向量写入、IRQ 更新与 post 同槽读回后才比较 ENCP 画面。[寄存器、缓冲与对照判据](DI-FACTORY-WHITEBOX-20261213.md#mc-白盒核对分配向量写入完成与-post-消费)。

**48918901401 隔行 DI 多场黑屏最新结论。** 同源 1080i50 二进制对照中，只关闭 `DI_BLEND_CTRL[31]` 仍得到两张黑帧，只关闭 `DI_POST_CTRL[5]` 得到两张不同的有效 ENCP 彩条。当时 48 条活动读回均为 POST 低位 `0x115d`、混合 `0x81f00000`。后续从 POST 混合路径的输入、内部门控和输出选择做白盒对照。此旁路尚未验证运动自适应质量。后续将 DI 仲裁低 16 位单独对齐厂商到 0xffff，实读通过，默认多场仍双帧全黑。原内核 IF1/IF2 FIFO 实读 0xc0，厂商为 0x120。启动时的两路二进制试验失败后已恢复原 U 盘；开机后的二进制同变量试验已完成。IF1/IF2 FIFO 实读都到 0x120，仲裁和混合门保持，回采仍无彩条。0090 保留为源码可复现的诊断开关。[完整记录](DI-POST-RDMA-VALIDATION.md) [旧盒原厂白盒](DI-FACTORY-WHITEBOX-20261213.md)确认 0x2a 默认开启 MC，且加入 10-bit 打包与 CHAN2/EI 配套配置。已实测确认活动态 CHAN2 bit17 为 1，按原厂单独清零后仍抓到两帧全黑。

**隔行 DI 多场混合（2026-12-11）**。48732273560 上同一 1080i50 本地片、同一 HDMI 模式，默认多场混合纯浅蓝，EI 显示彩条，硬解零错误。0078 三路索引写入已读回，仍有故障。厂商普通换场会设置 `DI_BLEND_CTRL` 的 `kdeint` 低五位，CoreELEC 故障窗口八次读回均为零。同启动对照已核实历史场与运动读写的范围和 Canvas 步长，运动图内容未观测。eMMC 二进制试验已在 CCTV-1 将 `DI_BLEND_CTRL` 写到 `0x81f0001f`，仍闪屏。同一无误码本地彩条也确认稳定浅蓝。已核历史正常窗口为逐行、DI 旁路或 DI 单场 EI，未见默认多场成功的同条件记录。0081 临时二进制修复直织引用回收后，同片双场直织恢复正常运动彩条。默认多场只关运动读取 bit4 后仍浅蓝，厂商与 CoreELEC 正常路径均联动 bit3/bit4，单独关闭没有足够硬件语义证据，暂停继续切位。同片三次实读 IF1/IF2 方向位均为零，格式、宽度、位深与当前输入吻合，漏调方向清理保留为独立缺陷。48837273421 U 盘同片对照中双场直织流畅、默认多场浅蓝，两组共用 GEN bit29 和 post reset 提交顺序。同片模式 6 对调 IF1/IF2 后仍为浅蓝，稳态运动读口和混合提交值相同。0084 已补上每场的 pre IRQ 位与 post 槽绑定，0085 增加完成场的 NR/MTN 原始字节探针，0086 增加 pre 写口、IRQ 与各路 post MIF 和混合参数的对齐日志，本地 ARM64 对象编译通过。下一项用同一 U 盘镜像和 e900-di-compare.py 取得直织与多场的解码至 HDMI 配置快照，并将原始日志与图像归档到 U 盘。现有 U 盘无已校准的像素回环，抓帧边界及对照判据见 [DI 提交验证](DI-POST-RDMA-VALIDATION.md)。[实机证据、白盒对照和判据](evidence/firmware-48551440081-20261211/README.md)。

**审查修复整合构建（2026-12-10）**。按用户要求同一镜像验收，构建 `052d9b40de` 或包含该提交的当前分支，`decoder / image`。同一套内核、DTB、initramfs、SYSTEM；`source_trace` 默认关，VDIN 回采暂关。整合了 0067、`8cff443aaa` 打包校验、`4daf5bb9c0` 和 `052d9b40de` 驱动修复。现有主机测试和完整补丁应用检查通过，ARM 和现场结果待记录。

本轮构建的 `linux:host` 解包失败已复现。0039 依赖可选 VDIN 回采补丁，现在随 `vdin_capture` 一起启用和移除。CI 会在编译前用 `patch` 按安装文件名顺序验证回采开、关两套补丁，禁止模糊匹配。

**CI 工具链缓存回退（2026-12-11）**。用户日志显示全新 checkout 到 `fc61125` 后，`prepare` 报 `Incompatible native/unknown host binary cache`。用同一固定源码和兼容快照在主机上复现：先还原 `build.*` 时缺少安装器写入的 `.e900-profile.json`，因此被拒绝。CI 将独立工具链应用移至 `prepare` 成功之后。主机验证新顺序通过，后续安装器仍接受该工具链。GitHub Actions 和 ARM 构建待验证。

**CI CPU 分派审查（2026-12-11）**。后续用户日志已到主机预检，因 0077／0078 的五行 CPU 判断未登记而停止。本地复现相同五行，逐项审查后补齐台账。0077 只门控默认关闭的 GXLX2 legacy post 取证，0078 将 IF2 与 legacy IF0 布局分开，保留其它 SoC 的 DI 侧 TXL 和 video 侧 TXLX 阈值。门禁复跑通过，452 行均有记录。从补丁抽取的实际代码通过 512 组 0077 模拟读取条件，以及 GNU89／GNU99 下各 512 组 0078 CPU／legacy 对照。对应 ARM 完整构建与默认多场混合实机验收待验证。[0077／0078 源码及现场边界](evidence/firmware-48551440081-20261211/README.md)。

提交 `33aa8c6ab4` 后补跑固定 Linux 样本的主机检查，`check-di-legacy.py`、`check-di-irq-mode.py` 和 `check-media-capabilities.py` 均退出 0。后者核对 IF2 生命周期调用点，并在 GNU89／GNU99 下各通过 4,096 组 video 侧位深写入对照。整套 GitHub Actions 未复跑。

| 顺序 | 同一镜像的验收项 |
| --- | --- |
| 1 启动 | 确认实际版本与 boot，菜单/IR 正常，接口能通信，保留用户设置。 |
| 2 DI / 视频 | 保持 `bypass_all=0`，固定两个隔行频道验证首帧 IRQ 在超时前到达、mode2 在 ACK 后保持、ready/seq 持续前进。再测 Stop/Play、逐行片和菜单。即使整体恢复，也单独记录 0067 的这些判据。 |
| 3 色彩 / 帧切换 | 用 SDR 和已有 HDR10/HLG 样本对比输出，测退出回 SDR。白平衡、外部 PQ 表和 CUVA 有匹配输入/显示端时再测各自改动。没有样本的项目保留待验。 |
| 4 连接与配置 | 验证有线、已有蓝牙 bond 的自然重连以及返回键。中文、IPTV 干净首启用独立数据环境测试。深睡和 AML 完整线刷另取现场，不把普通启动通过计为这两项。 |

出现回归时，先保存发生阶段和同 boot 的首个异常。RDMA/Canvas 等影响正常路径，同镜像验收的整体结果不能单独定因给某个补丁。`8cff443aaa` 是仍包含 0067 的早期源码对照点。

**A11-03 更新与 AML 已归档（2026-12-10）**。内部成套更新、拔盘冷启已有实证，234935 全线刷及第二台待验证；已复现直接输入清单允许同 run 不同 commit。下一 A12，0067 独立验收。[记录](soc-gxlx2/A11-03-UPDATE-AML.md)。

**A11-02 首启与升级已归档（2026-12-10）**。归档 SYSTEM 中文模板已回读，IPTV 与自动播放 RPC 来自保留用户数据。当前构建 hook 的入口库清单漏报已复现。下一 A11-03，0067 独立验收。[记录](soc-gxlx2/A11-02-FIRST-BOOT.md)。

**A11-01 Kodi/GPU 已归档（2026-12-10）**。归档 SYSTEM 为 ARMHF Kodi AML/fbdev + Mali-450，81 个直接 GL/EGL 导入完整；选择器和 Utgard 初始化的错误路径已登记。下一 A11-02，0067 独立验收。[记录](soc-gxlx2/A11-01-KODI-GPU.md)。

**A10-06 PM 与唤醒整合已归档（2026-12-10）**。确认有线深睡 reason 10 与无线旧试验 timer reason 7，新 SYSTEM 含默认关闭的 WoWLAN 模块能力，配套 BL 实机待验。下一 A11-01，0067 独立验收。[记录](soc-gxlx2/A10-06-PM-WAKE.md)。

**A10-05 红外已归档（2026-12-10）**。新 SYSTEM 已带原厂键表，原厂与借用 BL301 的 Power 帧命中 reason 2 已离线复跑。RC5/RC6 扩展寄存器恢复缺口和实机唤醒原因另记。下一 A10-06，0067 独立验收。[记录](soc-gxlx2/A10-05-IR-WAKE.md)。

**A10-04 蓝牙已归档（2026-12-10）**。正式镜像已装配 ATT/source 策略和型号键表。主机复现 PM Disconnect 的 handle 被失败 LE 事件覆盖，另发现板级解绑 drvdata 类型不一致。正式镜像遥控器自然重连仍待验。下一 A10-05，0067 独立验收。[记录](soc-gxlx2/A10-04-BLUETOOTH.md)。

**A10-03 Ethernet / PHY 已归档（2026-12-10）**。legacy RMII 绑定、双网接管及有线深睡有实证。关机唤醒缺固件原因，MDIO 与资源映射错误路径另记。下一 A10-04，0067 独立验收。[记录](soc-gxlx2/A10-03-ETHERNET-PHY.md)。

**A10-02 SDIO/UHS 与 Wi-Fi 已归档（2026-12-10）**。实际普通 49.8 MHz 枚举、供电及自动绑定有证据；旧 SDR25 实际 400 kHz，修正后的 UHS 和热卸载仍缺硬件结果。下一 A10-03，0067 独立验收。[记录](soc-gxlx2/A10-02-SDIO-WIFI.md)。

**A10-01 板级 DT / eMMC / SD 已归档（2026-12-10）**。归档 DTB 内外只差启动状态与 save_para，八组启动搜索对照通过。旧 SD 独立与 eMMC 独立有实测，同插和完整 AML 烧录未验收。下一 A10-02，0067 独立验收。[记录](soc-gxlx2/A10-01-STORAGE-BOOT.md)。

**A9-05 PSCI/BL31 已归档（2026-12-10）**。两份 DTB 使用 0x10000，0x20000 旧实测为固件拒绝，CPU 返回与网络/画面恢复分开。主机复现唤醒原因写入接口拒绝合法输入。下一 A10-01，0067 独立验收。[记录](soc-gxlx2/A9-05-PSCI-BL31-ABI.md)。

**A9-04 Canvas 已归档（2026-12-10）**。已核全局预留、解码器局部引用与显示表交接。主机复现误清槽 0、碎片误报耗尽及非并行槽位重叠。下一 A9-05，0067 独立验收。[记录](soc-gxlx2/A9-04-CANVAS-OWNERSHIP.md)。

**A9-03 共享 RDMA 已归档（2026-12-10）**。主机证实冲突槽错索引、取消保留 staged 项和部分触发返回不实，另核解绑排空及默认消费者。下一 A9-04，0067 独立验收。[记录](soc-gxlx2/A9-03-RDMA-MANAGER.md)。

**A9-02 媒体复位与供电域已归档（2026-12-10）**。归档使用 legacy DOS 供电和 GXL VPU 表。主机复现 VD 延迟关电停滞及 DOS 供电引用下溢，确认三项 unsupported 请求无 SRAM 写入。下一 A9-03，0067 独立验收。[记录](soc-gxlx2/A9-02-MEDIA-POWER-RESET.md)。

**A9-01 媒体时钟已归档（2026-12-10）**。核对 GXL provider 与 DT，主机复现调速失败后缓存值误报、开钟失败后引用多记。缺后端仍写 DOS 门控，dummy ENCI 构件名不一致。下一 A9-02，0067 独立验收。[记录](soc-gxlx2/A9-01-MEDIA-CLOCKS.md)。

**A8-03 HDR10+/CUVA 已归档（2026-12-10）**。确认 2a HDR10+ 回退到普通 HDR 转换、CUVA 延迟发包使用未初始化 DRM 信息。7 组主机分派检查通过，动态格式画面及线上包待验。下一 A9-01，0067 独立验收。[记录](soc-gxlx2/A8-03-DYNAMIC-HDR.md)。

**A8-02 Dolby/DVLL 已归档（2026-12-10）**。实际内核内置驱动，两份 E900 DTB 都无匹配；主机复现未 probe 的 GXM 初值别名和启动参数触发的 legacy CSC 早退。部署归档启动行未携带该参数。下一 A8-03，0067 独立验收。[记录](soc-gxlx2/A8-02-DOLBY-DVLL.md)。

**A8-01 HDR10/HLG 已归档（2026-12-10）**。默认模式在 SDR sink bypass，自动模式按 EDID 进入 legacy 转换。96 组主机分支对照通过；历史偏灰不能替代当前镜像颜色验收。下一 A8-02，0067 独立验收。[记录](soc-gxlx2/A8-01-HDR10-HLG-DISPATCH.md)。

**A7-05 其余解码模块已归档（2026-12-10）**。AVS2 固定包选专用 2a 微码且共享 HEVC reset，MJPEG/VC-1/AVS/RV/MVC 的预期固件和入口已核，归档仅有这些模块的加载记录。下一 A8-01，0067 验收独立。[记录](soc-gxlx2/A7-05-REMAINING-CODECS.md)。

**A7-04 MPEG-2/MPEG-4/AV1 已归档（2026-12-10）**。MPEG 驱动与适用固件可静态确认，播放待验；AV1 两种 probe 均拒绝 2a。下一 A7-05 盘点余下模块，0067 实机验收独立。[记录](soc-gxlx2/A7-04-MPEG-AV1.md)。

**A7-03 VP9 已归档（2026-12-10）**。固定固件包按 2a 预计选择 format 19 的 G12A MMU 微码；已找到模块加载，实际播放待证。120 组主机对照确认 V4L2 对 0x2000 的尺寸策略与有效输出路径不一致。下一 A7-04，其余候选与 0067 验收独立。[记录](soc-gxlx2/A7-03-VP9.md)。

**A7-02 HEVC 时钟、MMU 与 SAO 已补审（2026-12-10）**。归档 DT 缺后端 mux，历史日志计数 −1→−3；Main10 的 `0x2000` 在 720p 解析为双写关闭。4,224 组主机对照通过，后端修复单列，DMC 候选单独待建。下一 A7-03 VP9，0067 实机验收独立。[记录](soc-gxlx2/A7-02-HEVC-CLOCK-SAO.md)。

**A7-01 原生 HEVC DMC 已补审（2026-12-10）**。归档 Main10 使用 frame-block，进入 reset 而非流式 drain。集中四处 mask 的候选通过 49,152 组主机对照，保留归档、未选入构建。下一 A7-02 审 HEVC 时钟/MMU/SAO/双写，0067 实机验收独立。[记录](soc-gxlx2/A7-01-HEVC-DMC.md)。

**A6-02 H.264 MMU / 双写白盒完成（2026-12-10）**。media0004 保护 HEVC 启停，独立 reset 和流式 drain 仍触碰 GXLX2 DMC bit8。实际函数模拟完成 36 组 DMC 与 144 组 MMU 条件检查。下一 A7-01 审原生 HEVC 和其它写者，0067 实机验收独立。[记录](soc-gxlx2/A6-02-H264-MMU.md)。

**A6-01 普通 H.264 已核对（2026-12-10）**。实机归档选 frame-block 和本地 G12A 标签微码，MMU/双写关闭。24 组主机对照确认 2a 和 G12A 的普通 Canvas 提交同值，较 GXL 多两次 assist 写。保留现有组合，下一 A6-02 MMU/双写；0067 独立实机验收。[记录](soc-gxlx2/A6-01-H264-CANVAS.md)。

**A5-04 晚接 HDMI 已补审（2026-12-10）**。第一次晚接是全零 EDID，随后 Kodi 有一次重启，但第二次探测时接收端再次掉线。有效 EDID 到达后同 PID 没有证据显示桌面模式刷新。启动等待的非空白检查可被占位文本放行。白盒下一项 A6-01，0067 实机验收独立。[时序与证据](soc-gxlx2/A5-04-KODI-HOTPLUG.md)。

**A5-03 HDMI 已核对**。归档 DTB 选择 GXL PHY/PLL，板级直连属性单独决定 TOP/DWC 访问。HPD worker 不传播 mode-set 返回值，现有 CoreELEC 监控仅一次性检查。三项主机检查及五组脚本分支通过。下一 A5-04 模式发布与 Kodi 重新探测，0067 实机验收顺序不变。[审查记录](soc-gxlx2/A5-03-HDMI-DISPATCH.md)。

**A5-02 OSD RDMA/blank 已补审（2026-12-09）**。历史同 boot CH3 重放后 OSD 完成持续增长。普通表、色彩 reset 表和视频侧共享 VPP_MISC 是三个需要配对的提交点。释放缺少排空保证，普通 blank 不走释放。两项主机检查通过，未复测现场。下一白盒 A5-03 HDMI，0067 单独实机验收顺序不变。[记录与证据](soc-gxlx2/A5-02-OSD-LIFECYCLE.md)。

**A4-07 已补审（2026-12-09）**。74 处 LUT 直接调用完成盘点。反向 EOTF 有独立的空参数缺陷，显式重载可经 2a 路径进入。追到 GXL OSD 备份和独立 reset RDMA 表，硬件完成仍待证。默认播放故障关联未建立，0067 仍单独验收。[补审与证据](soc-gxlx2/A4-07-CACHE-RESTORE-REVIEW.md)。

**A5-01 OSD 匹配与寄存器表已核对**：归档 DT 选择 GXL 设备数据。共享表前两项使用旧 VIU 地址，备份和恢复按 GXL 分发。全局 2a 只参与独立诊断和 RDMA 时序等精确判断。用户正在重新构建，旧云端包已下载并核对，设备仍是 47465732933。下一查 A5-02 rearm 与开关层恢复。[证据](soc-gxlx2/A5-01-OSD-BINDING.md)。

**依用户要求保存A4-07并跳过，转A5-01（2026-12-09）**：已完成24组DVLL软件恢复序列和64组LUT通道边界模型，候选仅归档；完整调用条件/RDMA/ARM/设备未验，不继续该项，不标A4完成。下一审OSD设备匹配/寄存器表/CPU分支，已有候选均不启用。[保存状态](soc-gxlx2/A4-07-CACHE-RESTORE-STATE.md)。

**A4-06白平衡路线和矩阵选择缺陷已审（2026-12-09）**：归档DT wb_en=0/wb_sel缺省，默认独立增益块。可选legacy矩阵WB只写selector两位，初始bit10=1会选7而非3；单行候选未安装，4608组原/候选检查非CTRL写序列逐项一致。另证开关不装载中性系数、旧mtx_en_mux缓存可覆盖直接bit6写，但尚无实机交错证据。下一A4-07矩阵/LUT缓存恢复，0067仍先验。[条件、候选与限制](soc-gxlx2/A4-06-WHITEBALANCE.md)。

**A4-05发现legacy PQ表保护的明确缺陷（2026-12-09）**：真实VADJ2使能在CTRL.bit2，过滤器却检查Y.bit0；VADJ1还提前return，双方关闭只保护bit0，表项可重新打开VADJ2。12288组实际原/候选函数检查通过，候选仅存证据目录未选入补丁。直接COLOR与显式开关模型可呈0→1→0→1，控制优先级另待定；DV恢复重应用软件pq_cfg，非硬件快照。当前黑屏关联未证，0067仍先验，下一A4-06白平衡/矩阵共享位。[反例、候选及边界](soc-gxlx2/A4-05-PQ-CONTROL.md)。

**A4-04 VADJ锁存与恢复条件已审（2026-12-09）**：默认2a对比度/色度均选legacy，恢复请求需有效VD1帧消费；预检可出现offset已0、latch待处理、硬件仍旧值。32阶段模型下一帧可恢复同用户基准。越界对比度会清latch但不写，默认合法来源尚未证明触发；色度移位普通C报错，但内核已有-fno-strict-overflow合同，不能当ARM实错。下一A4-05 PQ使能/覆盖/恢复，未改行为，0067仍先验。[证据及限制](soc-gxlx2/A4-04-VADJ-LIFECYCLE.md)。

**A4-03 hdr_flag消费者已审（2026-12-09）**：0xf/0x13不是HDR2/layout开关；低两位相同，2a关闭legacy HDR/HLG可选亮度相关offset。bit4有PIP策略消费者，但其调用受G12 layout保护，默认2a不进；legacy另有HLG策略，不能据此说不支持转换。48+72实际函数/片段模型通过，无默认值修改。下一A4-04追VADJ offset/latch及SDR恢复，0067仍先验。[消费者和边界](soc-gxlx2/A4-03-HDR-FLAGS.md)。

**A4-02位宽初始化来源已限定（2026-12-09）**：probe独立位深选择为TXLX/TXHD/G12A/B精确名单，2a不进；默认延迟配置不重置1d93/94/95及1a07扩展字段，旧fallback亦不选GXM模式。字段可能继承既有状态，不能推定固定8/10/12位。512+80+32主机块/helper检查通过，MIF模式helper对2a选legacy。无行为修复；背景硬件合同待同boot校准。下一A4-03 hdr_flag=0xf/0x13消费者，0067仍先验。[字段、来源与边界](soc-gxlx2/A4-02-BITDEPTH-CONTRACT.md)。

**A4-01背景色接口与后写者已审（2026-12-09）**：同黑色意图GXLX2 test/auto写108080，RGB接口写1020080；eight2ten普通分支只换10位槽、不乘4，硬件正确格式仍未证。auto默认标志关闭，开启后会在blend后段覆盖直接写，现有stage/pixel hook在它之前。1680条实际函数模型通过；不改背景值，下一A4-02追有效位宽/转换模式，0067仍先独立验收。[证据和边界](soc-gxlx2/A4-01-BACKGROUND.md)。

**A3-03速度估算差异已限定（2026-12-09）**：125/205只用于特定422纵向缩小估算，其它提前返回、非422和no_scaler不使用；205会少做部分跳行，不等于更保守。实际函数14580调用/4860组三策略对照，52组差异均为125要求VSKIP、205允许DONE；同125两CPU一致。无有效故障帧完整参数，不改策略；A3剩余能力/组合边界留待证，下一A4-01背景色，0067仍单独先验。[公式、传播及证据](soc-gxlx2/A3-03-SPEED-CHECK.md)。

**A3-02 PPS有效写者与提交序列已审（2026-12-09）**：legacy仅VD1支持PPS，VD2/dvel不会仅因last_line_fix=true提交。正常→旁路→恢复重写SC_MISC，位24不是提交代码中只置不清的残留；相同参数GXL/2a差异限bit24，硬件能力仍未证。24576合成阶段模型通过；格式器旧阴性不重复。新列速度估算bypass_ratio=125/205差异，下一A3-03查skip生成，暂不改值，0067验收顺序不变。[范围与证据](soc-gxlx2/A3-02-PPS-CONTROL.md)。

**A3-01 SR生命周期白盒完成首批（2026-12-09）**：GXLX2不进精确名单限定的SR表初始化；0030保护播放内部窗口。关层仅清VPP总控1d91/1d92，与初始化一致，不能当SR0内部窗口遗漏。实际PQ初始化/关闭块512阶段模型通过；显式SR调试接口可绕过mask，作为独立加固项。AI帧处理默认BUILD_ERR未定义时为空stub，不以回调定义推断执行。下一A3-02 PPS last_line_fix/格式器，0067验收顺序不变。[代码、地址与证据](soc-gxlx2/A3-01-SR-LIFECYCLE.md)。

**A2-03可达性进一步收敛（2026-12-09）**：run47465732933真实DTB无Dolby compatible匹配，正常DT probe不会选择TXLX整字恢复。实际C编译31表实例/1506项及622个offset地址映射，内置表无VE控制寄存器目标；用户态加载/替换表仍未排除。无新硬件根因/策略补丁，下一只读A3-01 SR生命周期，0067单独验收不变。[证据与边界](soc-gxlx2/A2-03-VE-REACHABILITY.md)。

**A2-02静态写者已归档，寄存器/驱动参考已建立（2026-12-09）**：VE bit5除scaler外存在显式bitdepth/hist_test、动态PQ表和TXLX设备数据限定的Dolby整字写入；不能按全局CPU2a断言Dolby执行。尚缺本板匹配/实际表项及同boot故障对照，不新增行为改动；0067验收顺序不变。[写者/条件与未决项](soc-gxlx2/A2-02-VE-CONTROL-REVIEW.md)、[手册/源码/实机分级参考](soc-gxlx2/REGISTERS-AND-DRIVERS.md)。

**A2-01白盒完成，尺寸候选降级、路径位待继续（2026-12-09）**：OUT/PSR同址1da5，默认无SR全屏两CPU尺寸同值；后续blend另写width/field_height，不能按不同符号名判新地址错误。实际源码块704组合+8序列模型通过，不代表RDMA/像素实测。独立bit5在GXL清零/GXLX2保留旧值，下一A2-02审其所有有效写者；无行为改动/设备操作，A1仍待0067实测。[本批证据与界限](soc-gxlx2/A2-01-VPP-OUTPUT-REVIEW.md)。

**分阶段能力审查计划已建立（2026-12-09）**：[A0–A12计划表](soc-gxlx2/CPU-CAPABILITY-AUDIT-PLAN.md)覆盖DI、VPP/SR/色彩、OSD/HDMI、各codec、HDR/Dolby、共享基础设施、板级PM及用户态/交付。当前先验A1/0067，等待构建期间只读推进A2；不是只剩三组，也不宣称全项目语义审完。每批独立列调用条件/写者/结论/检查/下一步，不以关键词数报百分比。

**剩余非legacy分支已整理第二批（2026-12-09）**：基于340787ca22完整归档/全部补丁刷新3117关键词行（非缺陷数）；4个DI残留控制判断GXL/GXLX2同值，di_multi不匹配当前DT，OSD设备数据GXL。新列VPP公共输出尺寸/路径、SR关层能力覆盖、背景色位宽三组候选，SMC/解码器独立保留，未追加行为补丁/设备操作；先验0067再改下一批。[逐项调用入口/分类](soc-gxlx2/LEGACY-BRANCH-FOLLOWUP-20261209.md)。

**DI bit31单次实测阳性，0067源码已补齐（12月6日测试/12月9日收尾）**：固定CCTV-1单写812c0000后IRQ25→26、ready0→1，handler随ACK把bit31清回0；用户确认恢复旁路后正常。已新增独立IRQ mode2能力，同步setup/pre/post及可选ACK，legacy数据通路不变、其他CPU/opt-out保持原值。主机真实函数/补丁/缓存检查通过，ARM和持续默认DI/重播仍待decoder/image构建。当前未操作设备，不推定历史旁路仍生效。[实测、实现和下一验收](DI-IRQ-ONEPULSE-20261206.md)。

**中断汇总模式已查到手册依据，单bit试验待观察授权（2026-12-06）**：S922X/A311D2同地址bit31为未屏蔽子源汇总模式，bit30保留；不是GXLX2直接合同。已准备绑定本boot的固定寄存器单次bit31工具、W1C零写/资格/恢复及主机测试，无硬件写入，当前旁路CCTV-1保持。预期一次IRQ/ready前进即支持候选，handler会清回bit31故不以连续画面作为必要条件；下一等用户方便再执行，不能直接写3或改GIC类型。[资料、判据与回退](DI-IRQ-ONEPULSE-20261206.md)。

**用户确认新构建旁路CCTV-1画面正常（2026-12-06当前现场）**：同c7decc5a，bypass1、channelid44，用户回复“正常”；仅确认画面，不额外宣称音频/所有频道/默认DI通过。保留临时旁路供观看，trace=N；没有永久配置，重启默认仍bypass0。默认DI首帧完成位0→3无对应IRQ仍是待修卡点。下一只读白盒中断输出/投递，不打断当前观看。[本轮及前序证据](evidence/firmware-47465732933-20261206/DI-BLACK.md)。

**临时恢复旁路CCTV-1，等待画面（2026-12-06当前现场）**：用户授权后Stop旧频道、确认无player，保存bypass_all0再设1，按PVR channelid44播放CCTV-1高清；2秒decoder28→128、drop/错误均0。仍同新boot c7decc5a；DI trace保持N，未写永久配置。当前刻意保留临时bypass1等待用户观察，不把计数增长写成音画通过，也不擅自恢复0/重播；后续需明确收尾。此前默认DI首帧完成IRQ故障仍未修复。

**首帧已补采：完成位0→3但缺对应IRQ（2026-12-06）**：用户确认方便后，仅Stop→Play同CCTV17一次。791.664883唯一IRQ在提交前busy0/flags0；791.671485首提交flags0，791.731356首次60ms超时flags3、ready0；整组IRQ17→18且没有提交后irq-entry。诊断已恢复N，无策略/寄存器修改。下一白盒聚焦DI_INTR_CTRL中断输出/IRQ投递，不先查下游；intr_mode高位含义待核，视觉结果待用户回复。[原始首帧时序](evidence/firmware-47465732933-20261206/di-first-replay/trace-window.txt)。

**新DI仍黑，范围收敛至完成中断/收尾（2026-12-06）**：用户否定画面通过；legacy寄存器新值已落地，但seq1/ready0/busy1/done0且持续60ms timeout。固定CCTV17窗口491.93→499.94秒IRQ11→11、INTR012c0003，无irq-entry；全boot非零IRQ不能写成从未触发。源码低位为完成、mask未屏蔽；当前仅状态，不证明本帧完成。诊断已恢复N，无重播/寄存器试写。下一先征求一次同频道重播补首帧时序，再决定IRQ链隔离；Edge与普通GXL DT相同，未证DT错。[证据/白盒/停点](evidence/firmware-47465732933-20261206/DI-BLACK.md)。

**新DI构建已部署、自动播放已触发（2026-12-06）**：用户提供run47465732933本地ZIP，1a68a65117已协调更新eMMC raw槽/FAT并软启动到c7decc5a；旧组/备份保留，ENV/BL未写。实机DI actual2a/policy21/legacy1、bypass0，中文Arial/181频道/自动播放1保留；当前CCTV-4欧洲高清全屏1080p50，用户音画尚待确认。下一同场景DI完成观测/首播重播验收，不把播放动作当画面通过。[部署证据及回退](evidence/firmware-47465732933-20261206/README.md)。

**中文已恢复、181频道已实机导入，预装待新image（2026-12-05）**：语言包原存在，用户设置为英文/Default；API设zh_cn/Arial并读回。用户授权临时停用/重新启用IPTV Simple，配置本地M3U/XMLTV后PVR total181；未播放/未启回看，节目表仅历史样本。源码同一最终image入口补官方ARM32 IPTV Simple及三依赖，已有中文首次默认不覆盖用户配置/校准；主机检查通过，新image干净首启待验。[细节与验收边界](CHINESE-IPTV-DEFAULTS-20261205.md)。

**后接HDMI全黑已单轮定位到Kodi显示初始化方向（2026-12-05）**：内核1080p60/HPD1，但Kodi1280×720@0Hz、ProbeResolutions失败及字体加载失败，退出屏保/重载皮肤无效，应用截图均全黑。保持HDMI只重启Kodi后1920×1080@60、截图菜单正常，用户确认恢复。未改模式/PHY/持久配置；源码根因与修复尚待白盒，下一查失败初始化及热插拔模式重枚举。[证据与边界](evidence/hdmi-late-connect-20261205/README.md)。

**IPTV-Sniffer-Web原版迁移离线通过（2026-12-05）**：固定4e03739c，原生预检/归档/解析/store/导出直接取得181频道，与独立dpkt结果ID+地址完全一致；137时移标志/65回看字段不是回放验收。原版无本样本get_playurl.jsp专用resolver，UIOS session为空，回看/自动刷新保持关闭。已准备原生实例数据及Kodi静态产物，无联网/盒子操作，完整Web后台未启动。下一仅补lookback取链薄适配，ContentID取节目code、响应为数组/Result字符串0；[详细步骤](../tools/iptv-kodi-bridge/SNIFFER-WEB-MIGRATION.md)。

**IPTV离线导出工具已交付（2026-12-05）**：复用dpkt解析原盒抓包，实际生成181频道M3U、206条/两个频道XMLTV；7项回归通过，附源码/离线依赖包及Kodi导入包。未部署Kodi/未网络刷新，回看/影视搜索未验，不导出过期catchup签名；本轮无盒子操作/固件改动。[产物及下一步](IPTV-KODI-EXPORT-20261205.md)。

**构建期间只读白盒已归档（2026-12-05）**：建立[SoC兼容性档案](soc-gxlx2/README.md)与[VPP三项详解](soc-gxlx2/VPP-MIF-PPS-NOTES.md)。找回formatter bit29清除仍黑的历史阴性，不重做；PPS last_line_fix为bit24，默认GXLX2 dummy由延迟完成函数step4直接写，修改旧初始化分支不影响该默认路径。本轮只有文档/来源索引，无新行为补丁或设备操作；正在构建的cd41cd4757不需因文档重构建，先等默认DI验证。

**CPU分发第一阶段收口（2026-12-05）**：0066集中55处现有VPP/CSC例外，DI内部及video侧两处post写者共享能力查询/回退；完整内核43,830及媒体203个C/头文件盘点完成，200个文件3116行关键词命中是待审清单，非缺陷计数。真实谓词/DI消费者及整套补丁检查通过，新增前置CPU分发门禁；ARM/实机待验。按用户要求分小阶段，下一只审VPP的格式器/PPS/dummy，不全局伪装CPU或扩改解码。[审计、边界与分阶段待办](CPU-DISPATCH-AUDIT-20261205.md)。

**DI代际修正已写，待ARM/实机（2026-12-05）**：0065统一7个DI C文件的能力判断，GXLX2局部选择GXL、全局身份不变、默认不旁路；boot-only opt-out和默认关闭的独立限流submit/IRQ/timeout快照已补。真实函数GNU89/99、完整补丁应用/安装器及缓存复用检查通过，不能当硬件修复验收。下一构建decoder/image，默认DI确认pre IRQ/ready前进、首播/重播与逐行回归；设备未部署/重启。[实现、开关、判据](DI-LEGACY-REPAIR-20261205.md)。

**CCTV-1旁路对照画面与声音正常（2026-12-05）**：同boot b20a456f，临时bypass_all=1，Player.Open rtp://239.3.1.129:8008；用户明确确认画面和声音正常。不是所有频道都有测试图；CCTV14测试图已由接收TS独立软件解码确认源内存在。CCTV14中央细节/电流声未因此解释或修复；CCTV1未采集同规格TS/DI遥测，也未验证默认DI。收尾EventServer Stop后读回No vdec，恢复bypass_all=0并读回0，无永久旁路。下一修DI子系统的代际策略，不能将旁路通过当默认配置验收。 [本轮记录](evidence/iptv-first-20261205/di-bypass/README.md)。

**DI旁路视频恢复，细节/声音另异常（2026-12-05）**：原值0保存后Stop旧直播→bypass_all1→同CCTV14播放，3秒decoder1615→1765/error26不增。用户确认画面可见，但中央偶尔黑点涟漪、声音电流声；外围测试图在源内已有。支持DI为原阻塞点，不是最终质量验收。已经Stop并读回No vdec、bypass_all恢复0，无永久旁路。音频RPC曾超时，EventServer Stop有效，PCM节点/欠载需另查，不重复播放。[本轮](evidence/iptv-first-20261205/di-bypass/README.md)。

**IPTV DI已收敛到pre无完成及G12误分支（2026-12-05）**：只读DI状态in_seq1/ready0、prebusy1、timeout487、preIRQ0，输出队列空；ARB170f0/HOLD1733 0/MTN1740 202015与固定源码GXLX2误走G12/G12B的真实函数mock结果吻合。尚未证明唯一硬件根因，未旁路/重播/改寄存器，下一等用户观察单轮bypass_all隔离，不泛查HDMI。[白盒与原始快照](evidence/iptv-first-20261205/DI-WHITEBOX.md)。

**IPTV直播黑屏优先指向隔行DI（2026-12-05）**：eth0光猫口1.5/Wi-Fi102，三路已知组播有效。用户观察CCTV14绿闪黑屏；1080i H264硬解计数16，DI pre持续60ms超时。同期8秒6687RTP包无观测丢序/TS连续异常，电脑可解正常1080/50I画面（首尾截断存在错误），优先DI链路。尚未改寄存器/旁路/重播，等用户同意下一次DI隔离。[证据](evidence/iptv-first-20261205/README.md)。

**普通插件阿里云与IPTV离线安装完成（2026-12-05）**：用户授权换源，南大/阿里旧xbmc缺校验接口，实际采用Aliyun osmc/download/kodi/addons/omega；repo9.9.1真实刷新md5/DB记录通过，专用CoreELEC仓库不变。电脑下载官方匹配ARM四ZIP并离线启用，PVR客户端已加载但未配M3U；不是频道播放验收。镜像配置进入decoder SYSTEM overlay，复制测试通过，新镜像待构建。[记录](evidence/addon-mirror-20261205/README.md)。

**Wi-Fi源码两项修复完成，硬件待验（2026-12-05）**：W1 ConnMan1.43热点关闭仅撤网桥，新增E900 opt-in Disconnect→成功后scan，含15秒超时、取消/引用、快速切换保护；W2 AML模块exit复用保卡路径跳过unregister，新增成功注册跟踪、线程/IRQ/注销先于释放。真实函数GNU89/99与全补丁、无线/镜像/缓存相关检查通过，CI前置测试已接入。未ARM构建/部署，不再热重载旧模块；RF1155断言与早先DMA转储警告仍单列未证根因。[台账与下一轮](evidence/wifi-ap-recovery-20261205/SOURCE-FIXES.md)。

**Wi-Fi列表恢复，AP/热重载故障待修（2026-12-05）**：6428952f仍AP且WCN RF1155断言，scan空；热重载触发sdiohal重复注册与后续dev_uevent Oops，系统自动重启（没有执行计划的reboot）。新bootb20a456f恢复managed并enable/scan成功，BT与服务恢复、临时mask清除。有线仍11，等用户连家庭Wi-Fi后核对IP再换IPTV线；不重复热重载。[记录](evidence/wifi-ap-recovery-20261205/README.md)。

**初始化中文遗漏已定位修复（2026-12-05）**：中文包已内置启用，但settings首次向导固定langCodes漏中文。新增0002加入Chinese (Simple) / 简体中文并补预选fallback，真实回调测试通过；下一构建生效。按用户要求首次默认中文/Beijing12h/China/Asia-Shanghai，image模板与系统tz默认同源，既有用户选择保留；组合hook测试通过。现机zh_cn加载且Kodi正式接口已设Shanghai，系统CST/readlink确认；用户随后反馈中文方块，定位zh_cn已加载但fontset仍Default；正式接口切Arial后用户确认恢复。源码新用户默认补Arial，中文/12h/Shanghai及组合hook测试通过，待新镜像首启验收。[记录](evidence/wizard-chinese-20261205/README.md)。

**关机guard白盒解释及诊断补齐（2026-12-05）**：legacy setup不设置G12 is_internal_phy全局；正常stmmac_release清PHY指针，PHY suspend在wol1时已保电，因此晚到shutdown的0064要求PHY存在/网卡运行与正常先close时序不匹配。现场保电日志+无remove日志支持此解释，但旧版未捕获最终guard字段，不冒称唯一失败项已实测。新增仅拒绝状态字段和closed-interface测试，GNU89/99通过；不移除guard、不改关机行为、不部署/追加PM。[白盒证据](evidence/poweroff-control-20261205/PHY-SHUTDOWN-ANALYSIS.md)。

**关机无包对照完成（2026-12-05）**：24903584经systemctl poweroff后SSH离线61.55秒无自行返回，单轮Magic后约18秒新boot6428952f上线，Kodi/网络/BT active。pstore确实Power down，属于软件关机再开机而非休眠恢复；但实验PHY保留guard rejected，未走quiesce；CEC原因仍0，未测DDR/供电轨/功耗，屏幕待反馈，不宣布稳定关机WOL通过。不追加PM。[原始对照](evidence/poweroff-control-20261205/README.md)。

**遥控关机后发包出现新启动，因果验收仍待对照（2026-12-05）**：用户说已关机并请求唤醒；一轮有线Magic5包后SSH恢复，新boot24903584，Kodi/网络/BT active。pstore前次确实Powerdown，当前不是mem恢复；eMMC只读BL组件SHA与234935包完全相同，候选BL已实际写入。启动估算UTC16:03:58接近发包结束16:03:55，但无发前端口基线/无包负对照/独立ETH原因（CEC reason0），不宣布稳定关机WOL通过。当前参数N不能反推关机前值。已询问绿灯/菜单，等待物理反馈，不追加电源动作。[完整记录](evidence/manual-power-wake-20261205/README.md)。

**233610冷断电仍状态切换失败，LZ4C修正版待验（2026-12-04）**：用户报DDR后0x10303004且冷断电同样；片段无UBOOT下载，不断言根因。上一临时USB raw BL33改动不必要，现恢复原LZ4C/HC12及原503808字节stage，保留ENV完成11字节修补和逻辑env声明；头hash/加解密/解压代码、stage外全部原字节和AML往返通过。新Downloads包234935，文件含ENVFIX-LZ4；旧233610已停用。尚未实机验证，不再让用户重复供电试错。[最新证据](evidence/aml-env-fix-20261204/README.md)。

**完整线刷env初始化失败，修正版已生成待实测（2026-12-04）**：用户日志boot/bootfiles/data写入与校验通过，env下载初始化即拒绝0x30402004。旧230237交付已停用。原DT逻辑表不含固有env，新增声明后真实校验/compose函数对照通过且17项输入不变；同时修临时USB加载器完成阶段恢复Android默认ENV的缺陷。真实BL33完成函数模拟、USB载荷加解密及新AML往返通过；临时USB raw BL33握手/认证仍待验，不把离线结果当烧录成功。新Downloads包后缀233610，原系统不重编，持久BL33未改。[诊断与边界](evidence/aml-env-fix-20261204/README.md)。

**最新完整关机WOL AML已生成，待用户线刷（2026-12-04）**：按用户要求复用旧build-aml-image.py补无参数整合，不加Actions/CLI选项。已实际自动选择47279070941/6d778系统，固定基底提取并生成关机WOL BL，明文和保留BL2/31/33验证、真实加密stage变异拒绝、AML/FAT/sparse/raw槽往返通过。Downloads/E900V21C-CoreELEC-AML-47279070941-20261204-230237含277MiB TEST.img、源码/工具/说明/恢复原包。未动盒子；Windows导入/全刷/公共ENV首次启动与关机WOL仍未验，参数默认N待普通启动后开启。[交付与证据](evidence/aml-poweroff-47279070941-20261204/README.md)。

**最新6d778镜像已内部升级并软启（2026-12-04）**：用户要求部署，成功run47279070941/artifact15819271874，版本20261204061256，新boot59132d27。配套raw boot/FAT读回、ENV不变、旧回退组保留；BL/MPT/数据未写，USB救援优先不变。Kodi/ConnMan/BT/WOL active、failed0，RPC Home/pong，双网有地址/.11实际SSH，V3 DDR8/49.8MHz无本boot存储错误。源码ATT policy1、返回键规则在镜像，0062默认Y，0064参数N。实验关机BL未部署；无HDMI不验画面/PM，未播放/再休眠。下一按用户现场条件验蓝牙源码输入和后续关机WOL配套BL，不把服务启动当功能验收。[证据与回退](evidence/firmware-47279070941-20261204/README.md)。

**关机WOL候选已实现，未部署（2026-12-04）**：用户要求适配；0064默认off，仅本板/CPU/匹配内PHY/已armedMagic且SYSTEM_POWER_OFF时复用suspend停DMA，跳过PHY remove/analog关闭。单独BL参数给mode0增加ETH bit9，原有线hash不变，拒与实验WoWLAN混装。实际C4096组合/GNU89与99、真实mode0/1 detector等待与reason10、重复arm/cleanup、loader/receiver和FIP回读通过，BL2/31/33保留；非实机保电/重启证明。未访问设备，未写BL。下一配套ARM构建、默认回归、恢复条件就绪后的受控关机负对照与Magic验收。[实现与完整实验顺序](POWEROFF-WOL-IMPLEMENTATION-20261204.md)。

**按用户要求默认启用旧电视PHY预关闭（2026-12-04）**：用户明确要求，0062初始化true已落实；保持GXLX2/directHDMI/GXL guard、关闭开关及0061 off。真实源默认值/关闭行为与64组合调度测试通过，CI蓝牙测试VDIN1环境再次通过，0674d81a32修复不可遗漏。新默认ARM/镜像和连续重复仍待验，未追加实机动作。[实现与回退](HDMI-PHY-PREOFF-20261203.md)。

**CI环境误报已修，0062旧电视对照单轮通过（2026-12-04）**：check-bt-att-mtu跨profile局部隔离诊断环境，并实测保护仍拒非decoder，1/0、0/1、1/1、0/0完整检查通过，修复提交0674d81a32。用户确认0062=Y真实休眠后菜单正常，preoff回调实际命中、睡19.349秒，仍只一次/默认未改。完整raw下载因自动审批额度不可用未执行，raw仍设备/run，工具输出转录摘要已保存；下一先取证再复验，不擅自继续挂起。[结果](evidence/todo-onsite-20261204/wol-preoff/summary.json)。

**旧电视默认休眠锁黑再现，0062单变量对照执行中（2026-12-04）**：默认preoffN真实睡19.280秒后系统/双网/DDR8恢复，TV黑；只读HPD1 ready1 AVMUTE0、KodiHome不能证明像素。用户只断电视恢复正常后，0062=Y/0061=N读回，直接mem/Magic同时间对照、不做manual legacy；当前等返回和画面。SCPI reasonEPERM，未虚报独立reason10。[证据](evidence/todo-onsite-20261204/README.md)。

**SDR首播/重播/菜单恢复通过，救援启动延期（2026-12-04）**：用户暂缓救援启动；当前b5f8a45e，H264/HEVC720p30首播及Stop/replay均目视正常流畅，最终主菜单正常，已采样硬解错误0。音频静音/EOF/HDR4K未验。用户确认方便后已准备默认策略有线WOL单轮，20秒Magic+45秒退出；待实际睡眠/返回和用户画面，不能提前勾。[结果](evidence/todo-onsite-20261204/playback-result.json)。

**eMMC真实断电冷启与菜单通过（2026-12-04）**：用户实际断电上电、菜单正常；当前boot b5f8a45e，DDR8bit49.8MHz，2×32MiB摘要对历史基准一致/约66MiB/s，1MiB fsync/direct通过，CRCIO0。旧临时BT已失效且保存，不把旧按键结果当新boot。poweroff后自行启动仍待修，SDIO超时另线。下一救援SD实际启动/回eMMC，已请用户插卡不重启。[证据](evidence/todo-onsite-20261204/emmc-cold-result.json)。

**前次并非冷启，真实断电步骤已准备（2026-12-04）**：用户确认没断电；pstore最终Power down，但系统又启动，下层原因另记TODO不猜BL/唤醒具体源。正常halt后已确认两SSH协议超时，提示断电10秒再上电，保留网线HDMI/不插外卡；等用户“已上电”和菜单反馈，再做新boot eMMC验收。[事实](evidence/todo-onsite-20261204/README.md)。

**当前boot已变cc247f4f，待物理冷启确认（2026-12-04）**：TF已实际移除，原/临时BT模块已保存后sync调度poweroff。新SSH核对从eMMC启动，DDR8bit49.8MHz、MPT17、failed0；已问用户是否断电上电，未答前不算冷启或自动重启。当前run临时BT补丁已失效，之后按新boot基准验证。[状态](evidence/todo-onsite-20261204/new-boot-awaiting-cold-confirmation.json)。

**TF识别/读写通过（2026-12-04）**：用户实插约2GB旧救援卡，4bit/49.8MHz，双分区挂载；2×16MiB O_DIRECT摘要一致、1MiB临时文件fsync/direct回读一致并删除，无本轮IO错误。只勾存储支持；卡为295，救援启动/优先级未验、无线UHS未混算。[实测](evidence/todo-onsite-20261204/tf-validation.json)。

**双网物理往返接管完整通过（2026-12-04）**：用户插回后eth0/.11默认优先恢复，两网关各3/3，两地址新TCP22均通；与拔线wlan0/.102接管一起构成完整往返。TODO已勾，未改网络配置；下一只读检查TF/救援介质，不先冷启清掉当前临时BT基准。[证据](evidence/todo-onsite-20261204/network-handover.json)。

**现场有线拔线→无线接管通过（2026-12-04）**：用户物理拔线，eth0 carrier0、旧路由移除、默认出口wlan0/.102，网关3/3、实际无线SSH及新建TCP22均通过。已请用户插回，待核对默认有线优先和双网通信，不把路由查询当外网服务验收。[证据](evidence/todo-onsite-20261204/network-handover.json)。

**同bond重连菜单已恢复（2026-12-04）**：用户明确确认恢复，本轮加密/ATT/输入一次端到端通过；前一轮同初连参数加密等待中止仍未解释，不宣布稳定修复或持久化54/0。保留可用连接，转现场双网接管预检。[结果](evidence/todo-onsite-20261204/README.md)。

**旧bond重连单轮加密/ATT成功，待菜单确认（2026-12-04）**：同54/0初连、无live覆盖，新trace轮status0加密、MTU23、ATT26，remote8/99后连接在，缓存已回原值。证明key可复用，但故障未重现，timeout回调早于成功连接不能冒指根因。保留成功连接，请用户确认方向键；重复重连/原主机abort源仍未闭环。[本轮证据](evidence/todo-onsite-20261204/README.md)。

**重连54/0已到加密等待，补主机断开调用（2026-12-04）**：保留bond时LE/Features成功、Start Encryption接受，无完成事件，2.555秒后host Disconnect、最终0x22；无提前MGMT Disconnect，不能硬套历史key-missing。SMP分发LTK/EDiv/Rand与缓存精确匹配。下一同参数独立trace已补hci_conn_timeout/L2CAP/SMP/加密/断开，ready后请用户普通按键，查明确切调用源。[证据和未验边界](evidence/todo-onsite-20261204/README.md)。

**蓝牙原配对重连失败已实测（2026-12-04）**：保留bond，原8/99手动断开后一次DBus请求引发6次HCI尝试；type0/1均收到，多数2秒取消，一次status0后1.221ms即3e，未到加密/MTU，用户无响应/灯2秒。下一只缓存初连54/0，不改后续更新、不清bond，采集ready等用户普通按键；自然待机与本次手动断开分开。[对照和判据](evidence/todo-onsite-20261204/README.md)。

**跳过逐键、MTU正式源码已接入构建（2026-12-04）**：按用户优先级停止普通键采集，不勾选未测键。BlueZ ATT补丁/精确板型服务策略/CI提前检查已接decoder；默认E900开启、可关闭，其他板不启。真实函数/全补丁/缓存回归通过，实际独立oneshot环境交接通过且未重启BT。当前设备仍临时模块；ARM和新源码实机待验。下一卡点为已配对遥控器普通重连，物理动作先等用户就绪。[当前计划和集成边界](evidence/todo-onsite-20261204/README.md)。

**现场逐项验收已开始（2026-12-04）**：用户在设备旁；同boot、HPD1、BT仍连接、余量3.3GiB。15分钟只读抓包就绪，先等OK键功能反馈；后续按键/重连/播放/网络/TF/冷启有线WOL逐项，不因在场自动触发电源。冷启会清临时MTU模块，排在键测后，WoWLAN/ATT新源码未部署不能算通过。[本轮清单与证据](evidence/todo-onsite-20261204/README.md)。

**蓝牙返回键已固化并实测规则（2026-12-04）**：用户确认BACK返回有效；精确名称/bus0005/VID0416/PID0300规则已进decoder镜像覆盖和当前/storage用户目录，rule触发128→158读回通过，不改通用STOP/Kodi全局映射。四方向/菜单响应/返回已验，其他键未逐一确认已入TODO；普通重连、MTU正式源码集成和新镜像启动仍待验。[完整修复过程和当前边界](BLUETOOTH-REMOTE-FIX-20261204.md)。

**蓝牙返回键映射已定位，临时修复待验（2026-12-04）**：两次usageF3报告到达；EVIOCGKEYCODE实际700f3→128/STOP，不是丢蓝牙。仅目标event4临时改158/BACK并读回，已请用户子菜单测试；还未持久化。[单键证据](evidence/bt-disconnect-binary-20261203/return-key-result.json)。

**默认GAP/8-99真实按键通过（2026-12-04）**：用户反馈正常，同capture1796315399收到64条HID通知，无断开，连接仍在。无需禁用gap、无需54/0覆盖。当前临时模块仍含MTU23和0008生命周期两项，不写成原厂模块仅MTU变动。下一源码整合与普通待机重连分别验证；不主动打断可用连接。[成功基准](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙撤GAP/参数隔离后初始化通过，等真实输入（2026-12-04）**：恢复GAP+54guard时名字/Map/HID均完成但随后reason08；再撤54guard，默认GAP+实际8/99仍加密成功、Map读完、HID出现，检查时连接在，等用户遮IR按键反馈。GAP禁用与54覆盖都不是本轮初始化必要条件。当前仅留MTU临时模块；默认关闭的ATT源码候选及真实函数GNU89/99测试已完成，未入profile/镜像、不催构建。[逐项结果和候选边界](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙四方向输入首次实测通过（2026-12-04）**：用户确认菜单响应；同抓包handle0x002c的8条HID通知精确对应UP/释放/DOWN/释放/LEFT/释放/RIGHT/释放，连接仍在。event4监听没写出记录，不冒称evdev已抓。组合临时MTU+gap禁用+54guard下通过，不代表定向重连/休眠/持久化已修。已结束采集，保留连接；下一逐项撤非必要隔离并以正规ATT源码实现替代驱动改包。[输入证据与未验边界](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙首次ReportMap完整读取、HID已创建（2026-12-04）**：修正SITM16的2d626d临时模块+gap禁用+54guard，新配对加密成功，MTU响应23；ReportMap169字节按22字节分8段读完，ATT138，出现联通BLE语音遥控器/event4、Connected=yes。按键监听已启动，等待用户遮IR按上下左右；普通定向重连、去掉非必要隔离、源码正式实现均待验，不能宣布完全修好。[首过证据/边界](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙GAP绕过推进至Report Map；修正MTU试验待用户（2026-12-04）**：gap禁用后ATT53→121，末尾Read0x002a/ReportMap无响应仍reason08，无HID；MTU28且已收ATT≤23。socket MTU23被旧内核EINVAL拒绝已回退；首版包补丁TX12错配（真实SITM16），本轮不算有效双向MTU试验。已用实际SITM代码确认封装并修正，50+14 ARM64测试，通过后加载2d626d...临时模块；gap/guard保持，其余socket不动，采集/电源/扫描ready后请用户配对。[结果、无效边界、源码和回退](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙实际54/0覆盖仍超时；GAP隔离待用户（2026-12-04）**：新配对/加密成功，remote8/99后一次覆盖命令及实际Update54/0均成功，仍reason08，无HID。两次末尾均CCCD写成功→Read DeviceName0x0003无响应。白盒确认gap插件发起该请求、ATT串行阻挡后续；不能据最后请求直接判根因。仅/run临时--noplugin=gap已运行，HOG保留，同guard/一次配对已提前就绪，等用户进入配对模式。[证据、判据、回退](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙已分离定向重连失败，提前覆盖实验待用户（2026-12-03）**：新bond54/0普通按键仍2秒取消，广播type1；两次可连接窗口均type0。地址类型/扫描/过滤一致，实际TargetA不可见，不能直接判CP或地址错。下一只为ATT服务发现：先备份重建目标，再由预启动guard监听并仅一次覆盖对端8/99为54/0，需实际Update Complete/加密/HID，不靠命令发送或25秒标签。已就绪并请用户进入配对模式。[对照、限制与计划](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙重配/加密成功，HID前超时（2026-12-03）**：一次pair返回成功，新bond保留；实际54/0连接→对端更新8/99→加密status0→53次ATT交互，末次Read未响应约5秒后reason08，无HID。不能将参数更新的时间关联直接写成因果。已准备同模块新bond的54/0及一次实时覆盖对照，等待普通按键；不再清配对。[时间线](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙54/0已进入加密，等待重配（2026-12-03）**：同临时模块实际67.5ms/0，Features成功；Encryption Change0x06先于host断开，无HID。HCI发出的LTK/EDiv/Rand与本地缓存均一致，未导出密钥；不能仅凭状态判哪端丢bond。原参数已恢复。用户确认方便重配，已备份并逐字核对目标两文件/GATT，仅移除该目标，提前抓包和一次有界配对等待，已提示进入配对模式。[完整对照](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙临时latency0已分离真实断链（2026-12-03）**：同临时模块，成功LE后1.378ms收到Disconnect Complete reason0x3e，早于features status0x02；BlueZ正确回未连接、无HID，原参数自动恢复。未知句柄是断链后结果，不能把它当最早故障。补丁/重载消除了幻影态但无线未修；已准备同模块54/0单变量对照。[时序和边界](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙临时二进制已加载，等待按键（2026-12-03）**：用户要求先试二进制。只重载sprdbt_tty，.text两处分支+64字节尾部，14组真实ARM64仿真通过；原模块留存，SYSTEM/BL/启动配置未改。控制器on、bond和8/8/99/500保留；用户重新按键后原8/99仍由内核2秒Cancel/Complete0x02，无HID，未经过成功LE后的过滤路径。已准备同模块latency0对照并再次请用户按键；重载清旧状态是混杂因素。[补丁/回退/边界](evidence/bt-disconnect-binary-20261203/README.md)。

**蓝牙断开过滤生命周期缺陷已复现并本地修复（2026-12-03）**：同boot PM内部0406失败status0x12，却令旧驱动dis_flag=0x64；新LE成功不清flag，可吞复用handle16的真实断开。实际函数GNU89/99修改前重现、修改后通过；0008限制失败命令/新连接生命周期，并补过滤前日志。现有btmon在过滤后，不能证明实机确实吞了包或修复即可建链。盒子未改，原8/8/99/500及bond保留。下一ARM新模块→原参数基线→同窗过滤前/后证据→ATT/HID验收；不盲改间隔。[事实、补丁及判据](evidence/bt-disconnect-filter-20261203/README.md)。


**BLE latency0收到成功事件但链路未通，纠正20秒判据（2026-12-03）**：用户按键后LE Complete status0/handle16，4.4ms后Read Remote Used Features status0x02、主机Disconnect又0x12；ServicesResolved=false/无HID。不能把旧工具connected_20s或BlueZ true当稳定连接。原MGMT回退报ENOMEM但抓包有Success，后fresh socket单次恢复原8/8/99/500确认成功，不清bond/不复位；工具已改fresh回退与描述性事件标签。下一核对handle/命令/控制器状态，不盲改映射；再按键先等用户。[去密钥数据](evidence/bt-latency0-61df-20261203/README.md)。

**61df蓝牙遥控收到广播，建链超时已抓实（2026-12-03）**：用户按键后目标-32dBm；保留bond与8/99参数。btmon控制器接受Create，约2秒Cancel/Complete0x02；独立trace实际le_conn_timeout→abort。无HID节点，尚未到映射阶段；新模块multi0/transport错误0，不等于批次实测通过。私有抓包保留、不清bond。下一latency0新模块对照，再视结果54/0；需新按键先等回复。[本轮](evidence/bt-remote-61df-20261203/README.md)。

**V3/8bit DDR休眠恢复单轮通过（2026-12-03）**：用户要求测试。ab350b4b仅一次mem，真实深睡18.965秒，原因10/ETH_PHY提前于45秒timer唤醒；eMMC reset ret0，恢复50MHz/actual49.8、8bit DDR52/1.8V和相同寄存器。CRC/IO前后0；恢复后2×32MiB O_DIRECT约64MiB/s、摘要正确，1MiB fsync/direct回读正确。双网网关各2/2、BTfaultN、Kodi/BT/ConnMan active，timer0/tracernop。恢复UDP有ENETUNREACH，但同bootSSH取回完整trace/kmsg、0丢失。不再调时序；剩余断电冷启/长期观察，HPD0不作画面验收，非WoWLAN通过。[完整证据](evidence/emmc-v3-resume-20261203/README.md)。

**原厂V3/8-bit DDR/50MHz已实机软启短测通过（2026-12-03）**：用户明确不等救援USB、允许失败回家恢复，执行47076789435/61df内部配套升级并软重启；新ab350b4b，controller3/chip2a/init_clock1000033c，实际49.8MHz/8bit DDR52/1.8V。两次32MiB O_DIRECT摘要与实际raw boot组相同，65.99/66.15MiB/s；1MiB文件fsync/direct回读一致，CRC/IO全0。Kodi/BT/ConnMan active，双网网关2/2、BTfaultN。BL/MPT/ENV未写、USB优先不变，回退组保留。当前保留原厂组合不再盲调；断电冷启/长稳/PM未验、HPD0不作画面结论；本版无WoWLAN0007。此条覆盖下文等待USB/旧f718运行状态。[完整数据与回退](evidence/firmware-47076789435-20261203/README.md#已实际部署软重启并验证)。

**云构建61df已下载暂存，待救援U盘（2026-12-03）**：用户要求验证已完成云构建。最新成功47076789435/61df，真实V3内核/板DTB检查通过，配套198MiB已暂存/storage，外置只读probe DTB/脚本已准备。此版不含后续WoWLAN适配。当前仅eMMC、旧84d46e6f内核/临时25；未改flash/BL/ENV、未重启。已询问插回USB，等回复后外置启动只读验证内部V3/8-bit DDR/50MHz，不无恢复入口直接换根盘布局。[产物与状态](evidence/firmware-47076789435-20261203/README.md)。

**WoWLAN本地加强验证发现并修复清理遗漏（2026-12-03）**：原厂只保存/恢复PIN_03_SEL，新候选未还原channel1触发/滤波。现arm保存EDGE_POL/FILTER到独占c9f0数据，cleanup仅恢复新增channel1字段，代码/状态不重叠、载荷仍0x2600。非零初态同模拟机9轮、unmask事件竞态、双事件优先/无事件fallback、有线hash回归、真实sender/receiver/task及封装回读通过。未连接/修改盒子；本机无ARM交叉工具链/Docker，不将本地模拟当真WoWLAN已通过。[实现/测试](WOWLAN-ADAPTATION-20261203.md#本地加强测试与清理缺陷修复)。

**WoWLAN两端适配候选完成，尚未部署（2026-12-03）**：用户要求开始适配。wireless0007本板+CPU限定的默认off CP host-wake及过滤errno；实验BL独立flag添加GPIO86→mux96/X7、IRQ9/slot2、reason5与清理。真实Thumb source/GPIO配置/向量先装后使能/先mask后publish/poll原epilogue/向量恢复及原有线回归通过；真实loader/task初始化覆盖c600..ca00、封装回读保留BL2/BL31/BL33。当前未ARM构建/物理wake/部署，不再PM，不无人值守写BL。下一配套模块构建与可恢复条件下端到端验证。[完整实现及验收](WOWLAN-ADAPTATION-20261203.md)。

**WoWLAN真实单轮未通过，timer恢复；无线恢复已成功（2026-12-03）**：用户授权无人值守先试。84d46e6f仅一次mem，20秒发无线MAC5包，实际睡49.538秒、exit_reg reason7=timer，非无线唤醒。0005 IRQ重放实际ret0，BT ACK/通道0/3/8均成功，Wi-Fi重新关联/网关3/3、BTfaultN。eMMC新增两CRC，恢复把旧DT50重放，已恢复临时25；timer0/tracernop。恢复UDP未达，但同bootSSH取回trace/dmesg/四CPU0丢失。离线真实BL301 callback无Wi-Fi source，非AO GPIO97；真实BL30配置97→mux0x6b，86才→Wi-Fi0x60。下一修CP host-wake输出＋BL GPIO/IRQ/slot/poll闭环，先离线验证，不重复睡或无人值守写BL。[原始证据/修复顺序](evidence/wowlan-recheck-20261203/README.md)。

**用户转入WoWLAN重新验证（2026-12-03）**：同84d46e6f无线通信/HCI正常，iw magic-packet开启并读回，启动CP config仍8c7931/Wi-Fi host-wake0。配置层通过，未休眠/发包；已询问当次异常是否能断电恢复，等待回复后才执行单次有线独立采集＋无线MAC Magic＋timer兜底。失败分wake入口与恢复链，不把有线WOL当无线通过，不叠加PM或盲开宏；eMMC临时验证仍待救援U盘。[当前计划和原始结果](evidence/wowlan-recheck-20261203/README.md)。

**优先免完整构建临时验证，待救援U盘（2026-12-03）**：实机只读确认旧内核已有V3 init/set_ios/IRQ及GXLX match data，可以研究用临时DTB验证V3/50MHz/8-bit DDR；先核对GXLX与专用GXLX2分支差异。当前只有内部eMMC、无USB/SD，不能热切根盘控制器；等待用户插回救援U盘后准备外置启动/只读试验。尚未制作临时DTB、未部署或重启；该路线不含0063新日志，也不替代正式构建验收。[待办](TODO.md)、[验收计划](EMMC-FACTORY-ALIGNMENT-20261203.md)。

**eMMC下一版按原厂组合直接验证（2026-12-03）**：用户明确要求V3+50MHz+8-bit DDR一起对齐，不再先做4-bit SDR。专用GXLX2 match/板级唯一参数、内部与AML转换保留DDR、V3恢复及首错快照已实现；主机真实初始化函数得到原厂CLOCK0x1000033c，派生DT检查通过。完整ARM构建和硬件尚待验证，当前eMMC旧内核/临时25MHz未动。下一配套构建→救援介质只读验证→稳定后读写/冷启/PM；通过就停止，失败按首错分离，不能同时排除两个因素。[实现与验收](EMMC-FACTORY-ALIGNMENT-20261203.md)。

**原机旧备份查到MMC V3布局失配，寿命未预警（2026-12-03）**：指定旧整盘重取gzip多DTB的P2911G条目，dtc真反编译，与历史副本一致；同备份原kernel恢复kallsyms并反汇编，probe对CPU0x26/0x2a显式设ctrl_ver3，执行V3 init；真实写DELAY1/2/ADJUST +4/+8/+c、CLOCK bit28/core3，不只是v3函数名。当前实机DTS绑定GXL旧data，CLOCK bit24/core2，按原厂布局实际always_on0/rx_delay4；旧日志/源码解释“rx_delay0/always_on1”只成立于错误旧布局假设，不能当正确硬件状态。原机实际50MHz/8-bit DDR，CE4-bit SDR；先修本板eMMC的V3描述并50MHz/4-bit SDR对照，再分别恢复宽度/DDR，暂不改SDIO/SD，不盲写延迟。当前Samsung8GTF4R寿命A/B01（0–10%已用档）、PRE_EOL01正常，不证明接口/供电健康。尚未换驱动/重启/新构建，临时25保留；V3失配是确定契约差异，CRC因果待实测。[来源、反汇编、参数和寿命](evidence/factory-mmc-20261203/README.md)。

**eMMC根因未明，限速候选暂不收尾构建（2026-12-03）**：用户质疑降速及启动性能。追加只读核对DAT2/BOOT2归EMMC、各数据线pull一致、NAND disabled、卡HS/52MHz能力及功率选择，未发现可直接修的pinmux/代码失配。50/25相关性仅说明余量问题，不解释成因；f9c是保守候选、当前临时25不代表最终方案。下一受控逐线采样窗口观测，不能直接并发改延迟MMIO；接HDMI后另取启动时序，旧87.733s含无HDMI等待61.46s，不能泛化。先不催用户为限速再构建。[复核与下一边界](evidence/emmc-frequency-20261203/README.md#用户质疑降频后的根因复核与构建建议更新)。

**eMMC 50/25/50对照与统一板级限速（2026-12-03）**：同84d46e6f，32MiB×4在50/25/25/50MHz新CRC=1/0/0/2，摘要全同；B与返回A均RX1起点，CLOCK仅divider变。另25MHz/RX3读32MiB和1MiB文件fsync/direct回读无新增错，当前临时25MHz/actual24.9，Kodi/网络/BT正常；未写BL/ENV/DTB或块设备。rxd_err=04七次均DAT2，缓存/实际配置一致，电气/采样根因未明。采用本板25MHz保守缓解，顺序读21→11MiB/s；唯一DTS宏同时驱动parent/vendor，内部/AML转换读编译cap而非强盖50，漏同步真实DTB提前拒绝。主机全补丁/源/cache/AML组件及真实DTC派生检查通过；新25MHz冷启RX0/PM与ARM image待构建验收，旧归档兼容仍显式50。下一合并原生IR/ARP后新commit decoder+image，保留缓存，不继续盲调相位。[实验、源码链路、回退/限制](evidence/emmc-frequency-20261203/README.md)。

**DNS整体故障判断已更正（2026-12-03）**：前轮仅example.com UDP超时却外推整个DNS异常。新矩阵盒子其他10域名/双网/双服务器40次NOERROR，系统getaddrinfo四项通过，Kodi镜像TLS/HTTP302。example.com UDP仍失败，但盒子两接口经223.5.5.5 TCP都成功；Mac同现象。TMDB有DNS响应但盒子/Mac HTTPS失败，不能把有应答当业务可用或据变化IP直接断言污染。配置未改，无需为测试域名改固件；具体链路丢弃点未定位。[原始矩阵、业务对照及结论边界](evidence/dns-scope-20261203/README.md)。此条覆盖下文旧的DNS整体失败表述。

**双网ARP代答对照与持久修复（2026-12-03）**：同84d46e6f，确见无线MAC替.11、有线MAC替.102回复；arp_ignore=1均抑制，恢复0后.102方向再次代答（.11方向恢复窗未复现）。最终正反控制：跨卡回答均0、正确MAC回复各2/2、两接口绑定ping均2/2。仅两接口参数已按标准sysctl持久化并入源码，镜像复制/缓存检查通过；不改MAC/地址/路由，不重启。解决实际观察的代答，不宣称路由器列表/前次丢包或DNS已修；新image重启仍待。[证据](evidence/todo-verification-20261203/README.md#补充双网跨接口arp代答已对照并落地)。

**新固件可独立验证项已核对（2026-12-03 15:45后）**：同84d46e6f，eth0真实DHCP ACK .11/43200、接口绑定ping3/3及router HTTP200；DHCP hostname为MiWiFi-RB06-srv但系统CoreELEC，列表未验。无线scan3.668s/前后通信、BT发现/单节点errors0、hwdb真实查询、NTP同步及上海时区通过。原生IR选表实际退出64（旧SSH转录/CR），源码已清理、主机真实copy及设备无用户键表加载37项通过，当前保留用户兜底、永久SYSTEM待下次image。**eMMC首32MiB直接读新CRC/CMD18各4，phase循环0→1→2→3→0；正确摘要不算稳定，已停读**。新首错配置已抓；外网DNS盒子与Mac均无响应，不归因有线驱动。无HDMI/SD/物理遥控，未播放或PM。[测试、错误、边界及下一项](evidence/todo-verification-20261203/README.md)，[更新TODO](TODO.md)。

**新image已配套部署并软启动（2026-12-03 15:26后）**：run47032240374/f718b9d7b0，boot84d46e6f，真实eMMC新内核/SYSTEM；保留配置与旧组，只调整ENV内initrd读长，BL/MPT/data不动。Kodi active/Home，中文11.0.105 enabled，新BT计数372/372/372、errors0/multi0，PSCI10000、Wi-Fi2/2；有线carrier1但绑定ping0/2待查。无HDMI HPD0，未播放/配对/PM；软件GUI87.733s含无显示器等待61.46s，不是画面验收。下一等用户接HDMI并明确方便再确认菜单/SDR及遥控。[来源、部署、回退和待验](evidence/firmware-47032240374-20261203/README.md)。覆盖下文早先“新补丁未部署”的运行状态，历史结论保留。

**中文+hwdb组合hook测试补齐（2026-12-03）**：CI临时树只复制旧hwdb helper导致新language脚本缺失，生产overlay无此遗漏。现测试统一从真实installer overlay布置全部资源，在macOS/Linux均先运行完整hook两次，外部hwdb生成器用限定替身；真实helper/中文唯一登记通过。Linux原生systemd/libsystemd验收仍保留，待云端；仅测试文档变化，不清构建缓存。[记录](CHINESE-UI-20261203.md#组合镜像钩子测试环境修正)。

**真实DTB校验已前置长编译（2026-12-03）**：Actions在fixture获取后独立host预处理/dtc编译本轮实际板DTS，并调用原validate全部检查，无需ARM工具链；默认和VDIN/source_trace均通过，注入20000反例实际编译后正确拒绝，本机单轮约1秒。最终ARM DTB校验保留，不能预判模块链接或硬件通过。[机制](BOARD-SOURCE-POLICY.md#长编译前的真实dtb预检)。

**板级来源统一，修复PSCI构建漏同步（2026-12-03）**：validate-board拒绝实际DTB继承20000；维护DTS已有10000但0003旧副本遗漏。现安装器/profile摘要/缓存键均从唯一boards DTS动态render，旧副本DTS不再参与构建输入；保留最终校验。故意过期副本和单改DTS回归、全补丁最终DTS逐字一致、缓存检查通过。ARM DTB及实机仍待新commit构建；未操作盒子。[规则](BOARD-SOURCE-POLICY.md)。

**文件整理交接快照（2026-12-03 10:24）**：只读核对5d710320、真实eMMC685、Kodi/BT/ConnMan active，HPD0，遥控paired/未连接；未触发测试或写盘。已集中记录全部功能、源码/部署差异、AML/救援门槛、文件位置和保留分类，纠正旧TODO仍指423/USB的混淆。用户要求尽快收尾，后续先文件整理。[完整交接入口](../device-guides/E900V21C-GXLX2/00-当前状态与整理索引-20261203.md)。

**简体中文离线预装/蓝牙本地化已落地（2026-12-03）**：用户说明系统语言列表无中文；原镜像未内置Kodi中文资源。已原样固定官方Omega 11.0.105 ZIP，image overlay登记Chinese (Simple)，保留用户偏好；settings0001补配对/PIN/确认/通知及常见错误翻译、调整重叠弹窗。仅CoreELEC-settings缓存失效，语言资源只需重组image；真实函数/资源/旧hook迁移和实际overlay主机检查通过，构建/界面渲染未验，未操作盒子。[用法与边界](CHINESE-UI-20261203.md)。

**BLE RX修复及边界计数已落地，未部署（2026-12-03）**：wireless0006按顺序交付所有节点、整批回收一次；只读统计批次/多包/提交/错误/TTY短写/TX失败，无载荷日志或参数变化。observer/trial保存前后计数，旧模块缺失记unavailable。GNU89/99真实函数边界矩阵、全补丁/installer、BT PM和无线缓存检查通过，ARM/实机待验。下一新模块先原参数基线，不能把RX修复与interval54同时改；用户暂不方便，未操作盒子。[实现、采集与验收](BLUETOOTH-REMOTE-20261203.md#后续本地落地rx批量修复与计数尚未部署)。

**BLE离线白盒完成，暂不做按键试验（2026-12-03）**：用户不方便，未再操作盒子。原函数复现UWE RX批次2/3仅上传首包却回收全批；全局SDIO RX池不受BT_RX_POOL_SIZE=1约束，实机失败窗口num尚未捕获，非已证根因。BlueZ断链清理可本地合成HID Unlikely error；末次Device Name读后9.597ms已有控制器ACL完成，5.01s后监督超时，不能把host TX或本地HID错误误当空口结果。参数缓存及重连链已追清；下一优先批次/交付计数证据，interval54候选保留未执行，等待用户方便。[复现、证据和边界](BLUETOOTH-REMOTE-20261203.md#用户离开后的离线白盒复核)。

**BLE latency0单独不足，下一单改interval（2026-12-03）**：有效5分钟窗口用户按键后，控制器报告10ms/latency0成功后紧接0x3e建立失败，ATT0/无输入，缓存自动恢复；不是稳定连接。对照此前成功首连67.5ms/0，已准备interval54/latency0策略，保持WiFi/timeout/bond，未执行。下轮用户方便再按键，不把无广播窗口当故障复现。[结果与单变量计划](BLUETOOTH-REMOTE-20261203.md)。

**蓝牙新配对/加密成功，后续5秒链路超时（2026-12-03）**：完整抓包NoInputNoOutput→AES成功，无需数字码；随后remote请求10ms/latency99/5s，GATT发现推进到Device Name读未返回，5.01s后reason08断链，未生成输入节点。旧2秒重连与本次配对成功后的掉链分开。已归档去密钥时间线，私有原包另存；准备标准API单变量latency99→0工具并完成只读接口/编码预检，未执行参数修改。下一先启动对照再请用户按键唤醒，已配对不再反复清记录。[证据与判据](BLUETOOTH-REMOTE-20261203.md)。

**蓝牙改用提前抓包，旧配对已备份后移除（2026-12-03）**：用户指出确认码窗口，已纠正无广播推断。GUI完整窗口捕获六次目标建链status0x02，未到认证/ATT，paired旧记录仍在但无输入。断言未连接、私有备份逐字一致后仅remove该遥控器，保留原GUI agent/服务/其他设备，主动LE发现已启动。当前等待用户重新Pair/确认码，不再向已移除缓存盲connect；结果尚待验。原始包/密钥只在设备私有目录。[当前状态](BLUETOOTH-REMOTE-20261203.md)。

**启动计时CI误报已修（2026-12-03）**：CI先prepare，测试却拿剥离脚本与已插入计时的参考工作树比较，导致Altered original boot commands。已同条件复现；改为git show固定CE提交并核对SHA作独立原始基线，同时覆盖pristine/prepared，两种参考完整检查通过。不改运行代码、不放宽一致性断言、不清缓存；下一同步提交重跑Actions，ARM/实机仍待验。[原因与验证](BOOT-TIMING-20261203.md)。

**蓝牙遥控器连接取消白盒定位（2026-12-03）**：目标联通BLE已paired/bonded/trusted，旧有效抓包可连接广播-38～-47dBm，建链命令accepted后约2.02秒取消，未到认证/ATT；旧HID读取错误属另一次连接不能混同。新boot5d710320，旧RAM包已失，缓存参数10ms/latency99/5s一致。源码check_pending_le_conn传2秒AUTOCONN，超时回调abort，尚待实机确认；独立5函数trace+私有持久btmon观察器已就绪，global nop不变。下一用户配对模式就绪后单次connect，不改配对/参数。[完整记录及停止条件](BLUETOOTH-REMOTE-20261203.md)。

**启动分段计时已入源码，待构建（2026-12-03）**：用户要求SoC至Kodi阶段统计。新增/init每步骤、platform HDMI/fb命令前后标记、Kodi GUI渲染及首次成功EGL/GUI后EGL标记、非阻塞有界收集与同boot JSON；不拿target或交换成功冒充电视亮屏。默认有界启用，e900_boot_timing=0关闭。BL30/BL301已有WOL移植不等于冷启动全覆盖，BL2/DDR/BL31/BL33计时和物理首帧仍显式缺项；本轮未改固件/设备。下一decoder+image含Kodi与新initrd，工具链保留；先统计再优化。[完整拓扑、数据、开关与边界](BOOT-TIMING-20261203.md)。

**eMMC启动链只读复核（2026-12-03）**：用户报告安卓标黑后重现。423同boot直接读取CRC有效ENV：hdmimode1080p50，CE vout1080p60；日志VIC31→16配置切换，有具体格式交接候选，尚无逐帧关联。Linux至kodi.target13.554s（不含BL/非菜单首帧），hwdb已跳过；晚期OSD901ms仅already-completing检查，原platform_init秒级等待已不再出现。保留SD/USB优先救援，未重启或写ENV。下一先核对/对齐模式再计BL各阶段，不盲换BL/删显示初始化。[当前路径与优化顺序](BOOT-CHAIN-20261203.md)。

**PHY预关闭源码已对齐，待新构建（2026-12-03）**：新增0062默认off开关 `gxlx2_suspend_phy_preoff`，目标板INT_MIN独立回调在整个legacy组之前使用原生PHY关闭操作，原resume不变、remove注销。与0061较晚位置分开，后者测试时保持off。实际调度/回调64组合×2轮GNU89/99检查通过；未部署、未追加实机操作。下一decoder+image后验证日志顺序、连续legacy恢复，再重启清manual sticky后单轮真实WOL；只把现有一次成功当隔离线索。[实现、判据、停止与恢复](HDMI-PHY-PREOFF-20261203.md)。

**本地PHY预关闭一次成功，范围为挂起外送瞬态（2026-12-03）**：423同电视/8bit，用户确认正常参考后原生PHY0→legacy1/1s/0，用户确认菜单正常；无mem/刷二进制/存储变更。相比原8bit legacy失败，支持提前断PHY可避免一次锁黑。但PHY提前到整个handler组/AVMUTE之前，不能仅归因PLL；源码0061位置更晚、不等价，仍未实测，不能改默认on。当前菜单正常、临时8bit/manual sticky，未再试。下一源码时点对齐和单变量分阶段，不重复盲PM。[原始结果与边界](evidence/tv-phy-preoff-20261203/README.md)。

**老电视8bit也复现黑屏；新PHY/PLL顺序隔离待构建（2026-12-03）**：用户重新要求电视兼容；423同端点1080p60/444只12→8bit，用户确认正常后单legacy周期仍黑，未mem。排除仅降色深足以修复；已请用户重启电视，当前临时8bit/manual sticky，未追加显示写入。源码early先扰PLL再关PHY，0061默认off仅GXLX2/direct/GXL按开关提前关PHY，64组合实际函数检查通过，已入decoder/CI，ARM/实机未验。不是此前已失败的跳过末尾reset。[原始证据/停点/判据](evidence/tv-8bit-20261203/README.md)。

**eMMC错误处理/观测已落实，临时降频未复现（2026-12-03）**：0060加入decoder/CI，复位失败保留suspended/errno且不标runtime active；power-up复位前/成功后及首次错误调相前配置快照。实际函数GNU89/99各路径、60补丁顺序/installer/缓存通过，ARM/实机新代码未验。旧423稳定phase1下50/25MHz各O_DIRECT32MiB全一致无新CRC，仅吞吐21.2→11MiB/s，已恢复50MHz、不设默认降频；未新PM。下一新构建单轮边界日志定因，不把稳定态无错当修复。[实测与范围](evidence/emmc-timing-20261203/README.md)。

**eMMC只读收敛：冷启phase0错→1后读稳定，PM复位返回被忽略（2026-12-03）**：423当前寄存器RXphase1/4bit/49.8MHz；boot/recovery固定8MiB各O_DIRECT两遍、共32MiB摘要一致且无新增CRC。白盒卡resume确实经过hw_reset→mmc_init_card，并非整条漏初始化；但_mmc_resume忽略reset返回、失败也可报成功，尚无实际返回捕获，不能当CRC根因。未改频/相位/存储、无新PM。下一卡初始化边界配置/返回值观测＋25MHz单变量对照，暂不写死phase1。[证据及完整判据](evidence/emmc-timing-20261203/README.md)。

**正常IRQ基线确认0→10001，修复已选入构建（2026-12-03）**：冷boot42370926正常无线/BTfaultN，GPIO同通道EDGE_POL0，故障c5=10001，触发模式不一致已对照。0005经IRQ API恢复原type已加入decoder/CI，真实helper+59条全补丁检查通过，ARM/实机未验，当前仍685。冷启也出现一次eMMC CMD18/-84、phase0→1后正常，不能仅归因resume，更不能直接判芯片坏。下一构建无线补丁、实机查ACK和IRQ恢复；存储相位另查。[基线及纠正](evidence/wcn-irq-polarity-20261203/README.md)。

**无线IRQ实际触发位不一致，等冷恢复基线（2026-12-03）**：c5失败态固定DT区域只读EDGE_POL10001、pin通道0=60，实际下降沿而WCN请求HIGH；恢复源码仅enable_irq，无重设类型。当前主动dump会关IRQ，不能据hi/零增量宣称IRQ先前已开启。已准备未启用候选0005，通过注册IRQ API恢复原type；真实helper GNU89/99通过，未选入构建。软重启被Kodi停止/eMMC CMD18 CRC阻塞，仍同boot，已请求用户冷上电，等待后先取正常四寄存器对照，不强制重启/不再PM。[配置/源码/候选与边界](evidence/wcn-irq-polarity-20261203/README.md)。

**路由保护已通过一轮真实WOL，有线无需手工救回（2026-12-03）**：软重启到c5fb748e，配置自动1/1、双网正常/BTfaultN起测；单mem、20.087秒Magic，固件returned0/睡18.982s。失链wlan0旧/24在前被标dead，未手动断无线，.11 ping3/3+实际SSH恢复。用户确认菜单/遥控正常；不据此验收WiFi或旧电视兼容。WCN仍fd09-110/POWER_SAVE超时，MMC6次CRC但无CMD18/EXT4失败；当前有线可操作、faultY、不再PM。7份RAM数据和清理回执实收。[完整验收与剩余](evidence/wol-ram-retry-20261203/README.md)。

**两接口均已启用失链路由保护（2026-12-03）**：按用户指出补eth0，与wlan0均ignore_routes_with_linkdown=1；本机标准加载读回1/1、有线carrier1和SSH正常。源码镜像复制检查通过；有线断线→无线接管尚未实测，不沿用无线A/B/A作为对称验收。[验证边界](evidence/route-order-20261203/README.md)。

**路由黑洞已做A/B/A复现并加保护（2026-12-03）**：cd3a32ee仅重建无线旧地址和路由顺序，无新PM/射频/MAC改动；失链wlan0/24在前时eth0收到5个ping却0应答、SSH失败；只将wlan0.ignore_routes_with_linkdown置1即走eth0、5/5+SSH恢复，再置0再断。保护已原生sysctl加载读回1并加入decoder镜像overlay，实际CE镜像复制/工具链保留通过。原始PM故障当时route快照缺失，因此复现不冒充当时直接观测；新保护后的真实WOL待验。仅有线原态已恢复，FD09/POWER_SAVE超时未修。[原始A/B/A及失败阶段纠正](evidence/route-order-20261203/README.md)。

**断开Wi-Fi即恢复有线SSH；未见MAC重复（2026-12-03）**：cd3a32ee用户GUI断开WiFi连接（Powered仍True），.11 ping2/2+rootSSH恢复，未重启服务/网卡/设备。原HCI faultY仍在。双网卡MAC不同、.11 DAD3次零响应、ARP扫描未见冲突；不改MAC。完整同boot内核现已取到，固件returned0、真实睡18.174s。故障时完整路由快照仍缺，坏无线/24回程为候选而非已证具体根因；下一补地址/路由/ETH入包同态快照，不重复盲PM。[证据及纠正](evidence/postwol-ssh-20261203/README.md)。

**本轮真实mem＋Magic提前返回，RAM trace已远程取全（2026-12-03）**：cd3a32ee，锁内存驻留程序绑定eth0，READY→GO→REQUEST握手后20.119秒5包Magic；约30秒mem返回、trace时钟暂停推算约18.09秒，早于45秒兜底，非仅屏保。UDP独立送回186924字节trace及统计/结果，四CPU0丢失；不依赖SSH。用户重启电视恢复菜单且IR有效；双网SSH仍超时/WiFi channel8ret-1，不算完整WOL通过。本轮远程未见MMC CRC，仍不排除上轮问题。下一查实际ETH RX/地址路由与服务，不再重复无差别PM。[原始数据与适用边界](evidence/wol-ram-20261203/README.md)。

**原厂遥控已恢复，独立构建漏拷已修（2026-12-03）**：源码/685原有备份37键B3，但SYSTEM缺文件且仍选通用B2表。真实两帧b3d2→临时Down→LIRC KEY_DOWN→加载原厂全表，用户确认都正常。补decoder image overlay复制键表+选表规则；真实CE镜像复制/工具链保留检查通过，新SYSTEM待构建。eth0真实目的自身MAC的Echo Reply已证2/2，首轮3包丢失未解释；同网段ARP混用不再当作有线不拿IP。[根因/证据/修复](evidence/network-ir-20261203/README.md)。

**冷恢复已上线，真实首故障trace取回（2026-12-03）**：新cd3a32ee通过Wi-Fi .102登录，Kodi/BT/ConnMan active、eth0 carrier1、无本boot存储错误，tracer nop/timer0。旧e9冻结trace已保存，四CPU0丢失：恢复HCI→enqueue→TX worker→sdio_pt_write均执行，其后到冻结无IRQ47/RXread/dispatch/BT callback；不能证明物理写返回/CP接收。MMC错误晚于BT超时，分开查；当前仍黑屏，未新PM。[完整补充与原始trace](evidence/wcn-wol-console-20261203/README.md)。

**单轮无Magic PM恢复：eMMC CRC错误（2026-12-03）**：e9同boot、timer45、仅一次mem；发送器等标记15秒超时，后续43.2秒检查拒绝补发，包数0，WOL未验。恢复fd09先可见缺ACK，其后eMMC CMD18/-84反复、connmand读/storage inode IO失败；仍收到PM exit。netconsole含丢printk，本机13函数trace未取到，不作已闭环声明。停止后续挂起，待用户冷恢复先取本机文件和确认存储。[完整远程证据/执行失误](evidence/wcn-wol-console-20261203/README.md)。

**当前全黑不是仅屏保（2026-12-02）**：e9本boot未PM；RPC唤醒屏保true→false后用户仍黑。实际Kodi截图完整向导，OSD独立完成60/s、CH3触发正常；这不证明OSD像素/HDMI有效。早期Kodi曾SIGSEGV自动重启，现RPC响应。现场及固定OSD/HDMI已归档，不先混入新WOL/复位。下一盒子保持本boot、独立显示器恢复对照（需用户协助）。[证据及边界](evidence/idle-black-20261202/README.md)。

**免编译WCN首故障冻结自测通过（2026-12-02）**：现有printk console条件traceoff支持BT quarantine报错触发，独立SELFTEST实测tracing_on1→0/count1→0，已清理并恢复原日志等级；console_suspend=N。13函数/SDIO IRQ可在原685模块上采集；未休眠、未换模块，不等于ACK修复或真实PM捕获。下一用户可冷恢复时仅一轮受控PM，核查TX→IRQ/RX最早缺口。[方法与原始记录](evidence/wcn-console-freeze-20261202/README.md)。

**完整WOL日志已取回，最早错误为BT fd09 ACK缺失（2026-12-02最新）**：f4a0c57b真实睡18.580s/固件ret0、仅一次mem，CP硬件wake0/RXready后BTfd09write12→2s超时；旧callback却ret0，随后WiFiPOWER_SAVE也超时。PM/脚本完整返回，四CPUtrace0丢失。新e9b62abb恢复正常，未再PM。wireless0004修假成功并加默认off首HCI故障冻结trace；主机sender/真实callback/全补丁/缓存通过，尚待ARM模块和实机。下一观察实际TX→IRQ/RX→opcode，不回头猜CP/HDMI。[全链时序/源码边界](evidence/wol685-state10000-20261202/README.md)。

**用户确认恢复黑屏/遥控无反应（2026-12-02最新）**：f4a0c57b新WOL轮功能恢复失败，双网IPv4及IPv6linklocal SSH均不可达；Mac netconsole已保存PM exit/Restarting tasks done/POWER_SAVE缺ACK。停止所有新挂起/发包，待用户冷恢复后第一项取该轮本地after/returned文件，不丢弃主机日志，不先归因显示或单独Wi-Fi。[现场补充](evidence/wol685-state10000-20261202/README.md)。

**0x10000部署后新WOL轮：全PM退出、Wi-Fi POWER_SAVE超时（2026-12-02最新）**：修正DT/诊断30已读回，f4a0c57b/receiver READY实收，使用单os.write只一轮。首Magic后约2.52s NIC LinkUp开始输出；其后POWER_SAVE缺ACK→主动dump→DMA warning→channel8ret-1→POST/PM exit（约9.76s）。双网SSH仍不可达，完整PSCI/CP早期日志待本机after文件，不能宣称最终WOL成功或全局PM死锁。已询问用户画面/遥控反馈，停后续挂起/发包。下一同boot本地证据/有线RX和WiFi响应链分别收敛。[实际远程证据](evidence/wol685-state10000-20261202/README.md)。

**恢复后取回真实日志，WOL试验作废并修正具体缺陷（2026-12-02最新）**：aftertrace/dmesg已落盘，2d70637d两次固件入口均-22/睡0秒，Magic在脚本已返回16.77秒后才发，根本没有测试真实WOL。第二次CPwake-74但全PM退出，不是已证全局resume死锁。新板DT继承0x20000，旧已验DT0x10000，修正已入源码并真实编DT读回；当前尚未部署。Python缓冲sysfs错误close重试复现两次写，新增单os.write工具/测试。新6eac8a18正常、netconsole READY和持续LIVE_RECHECK均Mac实收；本轮不再PM。下一新DT＋启动diagnostic30＋单写＋远程实收前置再试。[实际纠正证据](evidence/wol685-first-20261202/README.md)。

**新685首轮WOL未完成、保留现场（2026-12-02最新）**：用户明确验证WOL；2d70637d双无线开，固件timer45、仅一次mem服务，20秒后5包Magic。超预期timer窗口.11/.102仍不可达；用户仅反馈绿灯，不能确定进深睡/由Magic退出。未取回aftertrace，不算通过；等待菜单/方向键反馈，禁止叠加挂起/发包/电源。只读PM诊断参数0无法开30，准备期回滚记录保留。下一恢复后先收同boot栈/PM/WCN证据、清临时route/timer/trace。[记录与边界](evidence/wol685-first-20261202/README.md)。

**真实拔USB冷启动通过（2026-12-02最新）**：用户拔盘冷启到2d70637d，无USB/SD块设备，内核/内部FAT/SYSTEM/ext4均eMMC实证。Wi-Fi无需服务重启自动关联.102，绑定无线网关ping通过，supplicant completed/Scanning=false；BT UP/errors0/faultN，有线WOL g。新PM未测、画面未反馈；首启空配置扫描挂起未复现不等于永久根因解决。[证据](evidence/emmc-coldboot-no-usb-20261202/README.md)。

**Wi-Fi普通通信/扫描恢复，蓝牙发现基线通过（2026-12-02最新）**：四轮同boot493cb627对照：前两轮用户态挂起、新请求未进内核；仅重启supplicant后scan3完整驱动done→cfg80211 work→netlink完成；不再重启的scan4也3.6秒成功。原网络配置仅在盒子内恢复，wlan0 .102/绑定接口网关ping3/3；BT持久客户端发现5秒true/停止false、errors0/faultN，未配对。无PM/重启/BL/ENV写，USB优先不变。首启卡扫描永久根因未解决；新PM/WOL测试等用户可断电恢复回复，不自动挂起。[原始对照](evidence/radio-scan-convergence-20261202/README.md)。

**切回无线/PM修复，已取新构建基线（2026-12-02最新）**：用户要求AML资料记好后修WOL/BT/Wi-Fi；当前493cb627/eMMC685，USB优先不改。0002/0003模块标记实际存在，BT UP/errors0/faultN，有线WOL g。Wi-Fi无内部profile且supplicant持续scanning/BSS0，内核cached scan有热点、ConnMan无无线service；一次扫描客户端挂起后仅清理客户端，未reset/休眠。固定源码已取得，下一对驱动done/timeout→cfg80211工作→netlink→supplicant四阶段窄取证，不猜射频寄存器。新PM/配对测试仍需用户能恢复时协作。[当前唯一执行计划](RADIO-PM-REPAIR-20261202.md)。

**AML v4工具导入包已整理（2026-12-02最新）**：按用户要求，Downloads/E900V21C-CoreELEC-AML-v4-20261202包含277MiB AML v4 TEST.img、配套源码归档/manifest/SHA256/已有Windows工具/中文导入说明。没有访问盒子，当前USB优先配置不变。下一由用户Windows晶晨工具导入解析，再现场实际烧录验收；未验擦除组合不写成既定参数。[清单与边界](evidence/aml-delivery-v4-20261202/README.md)。

**按用户最终要求恢复USB优先（2026-12-02最新）**：当前USB三个入口已恢复原USB297 sha18a1bf…，备份/payload保留，FAT sync/ro。ENV未改、未重启；当前493cb627继续eMMC。后续插当前U盘启动优先USB297，拔盘走持久ENV/eMMC；覆盖上一轮临时内部优先桥接策略。物理拔盘冷启仍待用户回家。[记录](evidence/emmc-env-phase2-20261202/usb-priority-restored.json)。

**持久ENV软启动通过，U盘可保持连接（2026-12-02最新）**：用户授权ENV首64KiB，只改start_emmc_autoscript，尾部/其他变量/BL/MPT不变。USB三入口缺席、无SD的39b6af0e软启直接进eMMC，证ENV不依赖USB脚本。随后为当前U盘设内部优先/加载返回时USB297桥接，原脚本备份保留；新493cb627再次内部根，最终Kodi/BT/ConnMan active，ENV持久20c564…。物理U盘始终连接，冷启/真正拔盘和屏幕未验。v4候选已离线生成并往返，未真正线刷。[全部实证/回退](evidence/emmc-env-phase2-20261202/README.md)。

**三分区安装及内部根系统首启通过（2026-12-02最新）**：已获用户授权，5196742656字节全写/读回一致，BL/MPT/ENV摘要未变。新1fc63a45：raw boot内核→eMMC FAT/SYSTEM→eMMC ext4/storage均有实际挂载/读写证明，Kodi/BT/ConnMan active；未目视验屏幕。USB三入口已恢复297/FAT ro，无第三次重启；当前内部运行但引导触发来自USB，不算独立启动。下一仅修改ENV一个启动函数的64KiB记录（保留其他值）仍需授权；完整线刷待验。首启bootargs尾拼接已在构建器修正，未写ENV。[完整证据](evidence/emmc-internal-install-20261202/README.md)。

**三分区覆盖已获授权、正在执行（2026-12-02最新）**：用户明确“授权”；USB685显式MPT RW新3a2d7060，原USB297三入口已恢复、flash ro，BL/MPT/ENV写前摘要已保存。首轮容量ioctl在零写时停下；按32位用户态ABI修复并实机只读通过，v2唯一服务现执行完整三分区写/读回。尚不计安装或内部启动成功，不含ENV授权。[执行记录](evidence/emmc-internal-install-20261202/README.md)。

**安装器只读预检完成、候选v3（2026-12-02最新）**：685内核保持不变，离线FS零块改FILL(0)，不依赖DONT_CARE擦除语义；v3完整AML往返通过。默认只读安装器校验三组件/所有chunk、真实17分区和设备号、USB恢复系统及有线IPv4，在a56cdc03成功，块写0。主机临时文件验证apply边界/短IO/读回错停/零填充及持久日志；未在盒子运行apply、未重启、原297入口不动。三分区覆盖授权尚未回复，不能视goal自动继续为授权。[当前候选/预检证据](evidence/aml-candidate-20261202/README.md)。

**所需U-Boot长读/偏移通过（2026-12-02最新）**：新a56cdc03，29,073,920字节offset0及3,897,856字节offset29,077,504均与RO参考完整cmp.b一致；结果经cmdline带回。USB685/MPT RO运行，Kodi/BT active，有线.11恢复，用户区块写0；入口已还原297/flash ro、FAT参考清理。下一按[准确范围及回退方案](AML-INTERNAL-INSTALL-PLAN.md)取得三分区写入授权；未安装，不把读成功当内部启动。[实证](evidence/emmc-mpt685-ro-20261202/README.md)。

**685受控MPT只读实机通过（2026-12-02最新）**：新8dc2390a运行用户685构建，Wi-Fi .102/SSH、Kodi/BT active；17分区全部范围与RO匹配，直接挂载system/bootfiles成功，用户区块写统计0。4位49.8MHz，明确vendor maintenance skipped。原三USB入口已恢复、flash ro；当前685 MPT RO，下次回297。下一准确三分区写入/回退方案和授权，不再重做只读验证。[完整记录](evidence/emmc-mpt685-ro-20261202/README.md)。

**685构建已取得、首个完整AML离线生成（2026-12-02）**：用户唯一已编译68570169对应run46845869682成功，0059与四payload配对成立。277MiB候选pack/check/unpack字节比对通过，FAT/data sparse往返通过；旧内核挂载新文件系统文件也通过，未安装。收敛型号契约和构建脚本无需私有备份，后续离线打包代码不需重编内核。下一成套USB685的MPT RO枚举；尚未写新eMMC系统，正式线刷未验。[证据](evidence/aml-candidate-20261202/README.md) / [生成说明](../firmware/aml/README.md)。

**原297内核偏移映射/挂载通过（2026-12-02最新）**：用户纠正验证不应以前0059为前提。只用现有0053一次启动e3f7a096，对system/bootfiles用RO loop按MPT映射，ro,noload挂载成功，块写统计0，挂载/loop已清理。原入口恢复、flash ro、Kodi/BT active；当前仍raw RO，下次重启回正常DT。正式枚举与验证分开推进；持续goal已建立，下一分区镜像/ENV/AML生成。写入仍需具体方案授权。[实证](evidence/emmc-ro-mount-20261202/README.md)。

**受控eMMC MPT源码完成，待ARM（2026-12-02最新）**：0059新增显式e900_emmc_mpt=ro/rw，校验原MPT并枚举，跳过key/DTB/tuning/DDR维护；raw RO仍优先，错误不落旧分支。实际C GNU89/99、真实17表/模式与故障路径、完整补丁顺序和decoder安装通过；DT工具可派生4位50MHz且无DDR。未访问设备、未部署。现297不含0059，禁止直接配MPT DT；下一decoder+image后先MPT RO实测，不写盘。[契约/验证/部署门槛](CONTROLLED-EMMC-MPT-20261202.md)。

**U-Boot命名读四处通过（2026-12-02最新）**：一次最小启动，新e027c22f/trial6940172d1bce，store read reserved/boot/system/bootfiles各4KiB与备份cmp.b完整match，经cmdline取回；仅证明offset0/4KiB路径，长读/非零offset和内部启动仍未验。原USB三入口已恢复、flash ro、当前正常eMMC-disabled DT；无eMMC写命令/无第二次重启。Kodi等待disp_cap超时后active/BT active，未验屏幕。下一受控枚举与内部镜像/环境实现，暂不需要换BL。[执行证据](evidence/emmc-named-read-20261202/README.md)。

**备份离线收敛内部加载方案（2026-12-02最新）**：本轮无设备访问。实际BL33命令表有store/amlmmc named read及booti，无ext4load/fatwrite；优先named read→booti。新增backup-only planner校验MPT/env与slot容量，297的32MiB槽只余约508KiB，当前DT仍不能作内部正式DT。8位数据组完整，核心是在切8位后EXT_CSD复读失败再退4位，不认定硬件不支持。已准备16KiB命令读回对照胶囊，结果经kernel cmdline带回，未部署/重启。下一只需验证备份不能证明的U-Boot真实读路径，再实现正常枚举/内部挂载。[完整依据](evidence/emmc-offline-20261202/README.md)。

**eMMC只读实机通过，发现8位回退（2026-12-02最新）**：用户授权后一次重启，新abc29c5f识别7.28GiB/raw ro1，0053跳过厂商init；8位CMD8失败回退4位49.8MHz。64MiB O_DIRECT复读一致，BL前4MiB未变；实盘MPT17项与CRC有效env已取回。env有SD→USB→eMMC候选，但bootfiles实际ext、mmc1分区寻址未验。原USB三入口已恢复/flash ro，未二次重启，当前仍探测DT，下一次重启回正常DT。用户盘写统计0；无eMMC写入，未验屏幕。下一正式4位访问/分区暴露与内部加载设计，不再把“看不见eMMC”列未做。[证据与限制](evidence/emmc-probe-20261202/README.md)。

**eMMC实机预检完成，待可恢复探测启动（2026-12-02）**：当前cb7f1932 USB297无eMMC设备，DT disabled；运行内核含0053 guard符号。已从当前state10000 DT生成并逐属性核对6处eMMC变更，50MHz/禁HS200及save_para，文件只在tmp/本机。未部署/重启/写eMMC。下一一次RO探测软重启，已询问用户异常时物理恢复可用性，回复前不操作启动入口。[证据与停止/恢复判据](evidence/emmc-preflight-20261202/README.md)。

**AML制作输入接口已通（2026-12-02）**：新增aml-inputs.py，绑定同run来源与USB四文件摘要；prepare-aml-workspace新增payload-manifest，保留旧命令但拒绝混用。build297真实2.6.6容器往返10组件相同、四CE文件暂存通过；只为验证制作接口，不含最新PM修复。主机拒绝混run/改DT/缺角色检查通过，已入workflow。无实机操作；final_burn_image仍null，下一内部eMMC启动与分区集成。[原始证据](evidence/aml-inputs-20261202/README.md)。

**交付与研究路线分离（2026-12-02，用户澄清）**：新用户只需研究成果：对应版本源码、已验证完整AML和简短线刷说明；Android过渡/FTP/ADB/USB均属开发历史，不列新机必经步骤。入口与新用户操作单已重写；现有1.42GiB目录为开发归档，正式AML尚待产出。本轮无实机操作。

**PM主机检查云端缩进错误已修（2026-12-02）**：check-pm-radio-errors.py的resume测试main双层for补显式大括号，消除Linux Clang -Wmisleading-indentation；不关闭-Werror，不改内核/无线补丁与断言。本地主机timer/wake/resume三段GNU89/99执行通过，云端及ARM/实机仍待验证。

**同型号构建/刷机交付整理（2026-12-02）**：新增[交付大纲](../device-guides/E900V21C-GXLX2/交付与构建/00-总览与大纲.md)，固定源码、成功安卓/FTP/ADB/USB路线、AML组件与内部启动门槛、发布矩阵和独立证据归档。完整CE AML尚未实现，研究BL不默认给新机；本轮仅离线整理，无设备/云构建操作。

**三项PM修复源码已落实，待新内核/无线构建（最新）**：0058修GXLX2固件定时器旧寄存器残留，普通下一睡眠明确0；wireless0003修CP唤醒写错误被忽略/超时伪标已醒，并在clock/IRQ恢复后传播错误，补PM通道begin/end。BT0002有界等待仍保留。实际C路径GNU89/99、HCI/major和完整补丁顺序主机检查通过；未部署/未实测，缺ACK根因仍未确定。实机无新操作，下一decoder+image（含内核/无线）。[修复事实、边界和验收](RADIO-PM-REPAIR-20261202.md)。

**无包对照恢复收尾（最新）**：新cb7f1932 Kodi/蓝牙active，双网carrier与IP正常、Wi-Fi SSH可用，time_out0/tracer nop/临时路由已清；无包sleep49.533s对比发包轮1.596s支持提前网络唤醒。WCN恢复超时单列待修，不再挂起。

**无包深睡对照完成（最新）**：bf0ce4ce不发Magic，设timer45，实际sleep49.533s/ret0/POST完整，trace四CPU无丢失；相对上一发包轮sleep1.596s，支持Magic提前醒但reason仍0，尚未重复验收。WCN恢复超时依旧，Kodi/有线已恢复，取证后一次软重启清无线故障中，未改BL或追加挂起。[对照原始结果](evidence/build297/wol-control-bf0ce4ce/summary.json)。

**本轮已收尾并恢复正常在线（最新）**：单轮mem后真实深睡/发包紧随恢复有证据，最终WOL验收仍待对照。回程走故障Wi-Fi导致管理失联已条件式修复并保存原路由；取证后软件重启，新bf0ce4ce Kodi/BT/双网均正常，time_out0、tracer nop、临时host route无残留。未再次挂起。[完整本轮结果](evidence/build297/wol-deep-v2-1acc3769/summary.json)。

**已执行单轮真深睡，网络唤醒时间证据积极（最新）**：1acc3769固件ret0、sleep1.596s，首Magic后估算127ms退出，远早于timer45；reason0/无无包对照/静默不足使最终验收未完成。WCN POWER_SAVE再超时，但PM POST完整；SSH失联已由保存的wlan0回程和条件式eth0 host route修复确认。原始记录已取回，time_out0/tracer nop，BT masks移除，软件重启恢复无线中，不再挂起。[本轮证据](evidence/build297/wol-deep-v2-1acc3769/summary.json)。

**离场只读检查完成，未执行深睡（2026-12-02最新）**：新1acc3769运行约4h23m，Kodi/BT/双网正常、Wake-on g、错误计数0、tracer nop。旧800238ea只有采集准备，无完整WOL试验。新发现root suspend_reason读EPERM，源码为查询失败折叠，底层原因未定；time_out=0且定时退出未实测，不能作无人值守兜底。无新挂起/重启/eMMC写。[记录](WOL-DEPLOYMENT-REVIEW-20261201.md)。

**授权范围写入及首次软件重启通过（最新）**：仅user offset512/733184字节写候选，完整前4MiB读回匹配预览、范围外和EXT_CSD179不变。新800238ea SSH/双网在线，Kodi/BT/firmware均active，flash只读/tracer nop。备份和rollback留本机/USB。未测屏幕、未休眠，不宣称WOL通过；下一用户方便时单轮有线深睡试验。[写入/启动证据](evidence/build297/wol-live-write/deployment.json)。

**用户明确授权后已写候选，首启验收中（最新）**：Android c1d4be27，最新前4MiB仍匹配原基线、EXT_CSD179=0。仅user offset512/733184字节写入候选；完整4MiB读回逐字节匹配预览，SHA5f1b7325…，范围外/配置未变。原区备份与rollback已保留，USB内核已恢复。已请求重启，等待CE上线，未休眠。不能沿用前条“尚未写入”。[写入证据](evidence/build297/wol-live-write/deployment.json)。

**现行BL只读身份/回退核对完成，CE已恢复（最新）**：用户允许后临时Android root ADB，四启动视图前4MiB均与早期快照相同，偏移512的实际2096640字节容器精确匹配离线基线。EXT_CSD179=0。USB内核原名/脚本已恢复，新137a836c Kodi/BT均active。候选及本地写入范围预览已准备，尚无eMMC写授权，IRQ23仍待实测。[具体范围/恢复审阅](WOL-DEPLOYMENT-REVIEW-20261201.md)。

**WOL移植v2软件加载链闭环，未部署（最新）**：找到BL31发送器/BL30实际BL301接收器，实码copy/hash判定和九任务栈初始化仿真通过。新代码全移BL301扩展c600..c800，不再使用BL30 END后尾部；BL30仅两处BL，IRQ向量休眠时安装/恢复。完整FIP重包再提取验证未改三stage及新payload。余下IRQ23硬件路由/认证和部署恢复授权，未动设备。[最新布局/复现](../firmware/wol/README.md)。

**WOL最小移植离线候选完成，尚不可部署（最新）**：补BL30 IRQ23默认向量、guarded arm/disarm、BL301挂起source/poll，保留当前借用板级电源/DVFS。实际Thumb仿真及两段加密roundtrip通过；原始证据已归档。真实IRQ路由和END后尾部复制/生命周期未证明，产物明确NOT_FOR_FLASH，未动设备。下一追加载路径，非继续盲测mem。[源码/边界](../firmware/wol/README.md)。

**社区BL兼容性已核对（2026-12-01最新）**：Generic21含内部PHY IRQ23/槽10/返回10实现，能力为bit9（已纠正旧编号混用）。本机a400与社区a000、板级电压不同；本机BL30配置函数也无ETH使能分支，不能仅注入社区301。可移植，尚无可直接刷的已验证成品；本轮未动设备。[完整兼容表与最小路线](COMMUNITY-BL301-COMPATIBILITY-20261201.md)。

**原厂旧机BL已离线核对（2026-12-01最新）**：原厂容器确实与借用固件不同，但BL30解密正文完全相同；BL301不同，其get_wakeup_source回调66字节完全相同（mask d4/1d4无网络），原厂注册detect_key也无Wi-Fi/ETH专用退出。不能再把借用后快照称原厂，也无证据支持回刷原厂即可深睡WOL。本轮未动设备/刷写。[详细来源、地址和边界](FACTORY-BOOTLOADER-WAKE-20261201.md)。

**浅休眠Magic单次恢复（最新）**：66ae9e0d、BT关闭，freeze实际静默6.436秒，首Magic后约96ms退出machine_suspend，以太网事件0→1；PM返回0/POST完整，SSH/Kodi恢复，无POWER_SAVE超时。trace无丢失，BT配置已恢复。尚无无包对照/重复，深睡WOL仍未通过，未改持久策略。[原始证据与限制](SUSPEND-ISOLATION-20261129.md)。

**冷启动已恢复；下一单轮freeze对照尚未执行（2026-11-30）**：906b1669的mem试验被冷重启中断，after trace丢失，不能声称完成恢复对照。当前66ae9e0d双网/Kodi/BT正常、trace空闲。有线wakeup enabled/g；源码支持freeze绕开BL301并由MAC IRQ报告Linux唤醒，但IRQ上报无原因筛选，需严格验证退出晚于Magic。已请求用户确认可提供失败恢复协助，回复前不挂起。[计划与边界](SUSPEND-ISOLATION-20261129.md)。

**无需构建的WCN分段采集已就绪，等待冷上电（最新）**：实机函数/IRQ窄采集开启取回还原通过；最早为POWER_SAVE ACK缺失，CMD53超时在主动dump之后，不能倒置根因。脚本不触发PM，下一正常基准+BT关闭单轮追TX/PT/IRQ/RX/rsp首断点。用户确认后已sync/poweroff，等断电10秒上电；尚未再次休眠。[计划/修正](SUSPEND-ISOLATION-20261129.md)。

**BT关闭对照：PM/有线已恢复，下层SDIO/WCN失败（最新）**：同boot c2cb110c遥控后sleep126.192s、ret0、POST和suspend exit完整，SSH/Kodi恢复；Wi-Fi POWER_SAVE超时/WCN assert，随后CMD53超时，Wi-Fi无IP。定位分为BT无限等待阻塞全局与更下层无线恢复失败；0002尚未实机。trace已取回/清理，runtime masks移除，BT仍关闭、无线assert保留现场，不再休眠。[原始证据](SUSPEND-ISOLATION-20261129.md)。

**蓝牙防卡死源码修复完成，待ARM构建（最新）**：冷恢复c2cb110c，有线/Kodi正常。wireless0002限GXLX2：同步HCI完成等2秒、发送错误检查、single-flight及故障隔离/日志，不改BL。实际sender GNU89/99与完整主机检查通过；未部署。下一image增量只重建无线，保留内核/工具链，再单独验遥控resume/POST；不能把BT fault隔离当controller修复成功。[边界/验证](SUSPEND-ISOLATION-20261129.md)。

**已抓到恢复阻塞栈，优先修BT命令等待（最新）**：有线WOL包未恢复；遥控变绿后eth0 LinkUp，0057成功输出trace+D态栈。sdiohal设备resume未结束，worker卡hci_cmd_send_sync的无期限down；systemd-sleep等异步resume，SSH/Kodi仍冻结。已定位具体函数，下一核对BT RX完成并修无限等待；不继续猜显示/先刷BL。已请断电恢复，停止重试。[本轮完整证据](SUSPEND-ISOLATION-20261129.md)。

**固件唤醒能力接口已定位（最新）**：本机离线get_wakeup_source回调明确报告suspend mask1d4/poweroff d4，不含Wi-Fi5/PHY10；BL30确实请求并使用该表。网络缺口已从函数搜索收敛到能力表/IRQ转发契约。未改固件，下一对齐ABI再移植，停止默认深睡发包复测。[字段/反汇编](SUSPEND-ISOLATION-20261129.md)。

**社区WOL BL301已找到并对照（最新）**：官方amlogic-ng-on-gxl@62f9f40含有线PHY唤醒，但无已确认GXLX2/P291配置或Wi-Fi wake实现。社区入口1000a000、本机1000a400，电源/DVFS契约未对齐，不能直接注入Generic21。优先借实现、保留本机板级逻辑；仍需解决Linux恢复失联。无固件写入。[源码/差异](SUSPEND-ISOLATION-20261129.md)。

**已提取本机早期备份BL301并定位detect_key（最新）**：gxlimg离线解密成功，回调指针注册与字符串literal确认函数边界；该函数有遥控/按键/定时器/CEC退出，未发现Wi-Fi5/PHY10专用分支。只开BSP宏不足以据此承诺唤醒；下一交叉BL30其它入口。未改固件或休眠，证据/范围已入[SUSPEND记录](SUSPEND-ISOLATION-20261129.md)。

**无线唤醒路由对照（最新）**：已确认普通RX复用esmd3与host-wake使能是两个字段；借用安卓GPIO原始值与CE不同、编号空间未交叉验证，不能直接换针脚。公开GXL固件板型固定唤醒表不能代替本机P291证据。下一离线提取本机BL301/固件唤醒路由，再决定WL开关；无新实机休眠或GPIO修改。[来源/边界](SUSPEND-ISOLATION-20261129.md)。

**白盒明确发现BSP无线唤醒主机关闭（最新）**：f121bb60实际sdio_config8c7931，按真实union验证bit15 Wi-Fi wake=0、bit8 BT wake=1；AML UWE5621编译分支未启用WL_WAKE_HOST_EN。iw magic配置不等于底层主机唤醒配置。未盲开宏，先核对硬件/固件wake路由；遥控后恢复失联仍需另查。Kodi已active，无新休眠。[证据与边界](SUSPEND-ISOLATION-20261129.md)。

**WoWLAN失联后冷启动恢复（最新）**：新f121bb60，Wi-Fi102与SSH正常，OSD active；一绿一红同样出现、eth0未接线，灯态不能判无线故障。pstore/旧journal无证据，停止重复休眠，下一先解决恢复卡住时日志取回。[记录](SUSPEND-ISOLATION-20261129.md)。

**build297 WoWLAN本轮失联，停止重试（最新）**：用户允许后仅一次mem，10个无线Magic已发，等待后SSH102仍超时；未取到PM trace，不能判睡眠或唤醒通过。无有线日志，下一先用户断电恢复/保全现场，不再重复休眠。[记录](SUSPEND-ISOLATION-20261129.md)。

**build297无HDMI启动阻断已修（最新）**：同boot d89eb754，HPD0时补偿脚本不读写MMIO并成功跳过；部署可撤销服务覆盖后OSD/Kodi均active，原dispcap等待约62秒后放行。源码627dd09e47已落实，主机测试通过；未验显示，未休眠。下次新构建移除临时脚本覆盖。[修复与实测](SUSPEND-ISOLATION-20261129.md)。

**build297软重启已上线（最新）**：新d89eb754，Wi-Fi102恢复，Image/SYSTEM297及timeout30/state10000读回，未休眠。HPD0；OSD服务以AUTO1000080/IRQ0拒绝，Kodi依赖未启动，不能报告显示通过。先保留现场/证据，用户不在场不改寄存器或休眠。[结果](SUSPEND-ISOLATION-20261129.md)。

**build297已部署，未重启（2026-11-29最新）**：run46262246099/源码d124f216d4，新配套Image/SYSTEM/initrd及state10000试验DT已写入USB，0057 timeout30。完整296原位回退，295归档到数据区，FAT余38.1MiB；仍旧boot5a9de03c。用户仅Wi-Fi且只能冷重启、不看屏幕；等待确认后安全关机，先验网络启动，不自动休眠。无线保电不等于SSH持续在线，Wi-Fi-only仍有超时日志取回缺口。[部署/限制](SUSPEND-ISOLATION-20261129.md)。

**PM恢复超时转储源码就绪（0057，未构建/部署）**：默认关闭，显式参数才在PREPARE安排一次timer，POST取消；超时输出PM trace与D态任务，不重启/复位。原有trace点可按设备配对，仍需验证IRQ/NIC恢复后的实际取回。GNU89/99守卫和生命周期主机测试通过；下一需包含0057的新内核，然后按单轮矩阵观察，禁止直接重复旧无日志休眠。[边界与矩阵](SUSPEND-ISOLATION-20261129.md)。

**已断电恢复并撤回下次启动探针（2026-11-29）**：新5a9de03c SSH恢复，原Image296/DT20000的三个启动入口已还原；尚未重启，当前仍raw/state10000。pstore空、旧journal无持久化。已确认现有内核具备PM回调start/end与阶段trace，但尚缺卡住时取回机制；先补取回闭环，不再无日志休眠。WOL/WoWLAN未通过。[恢复和观测前置](SUSPEND-ISOLATION-20261129.md)。

**当前state10000唤醒后恢复不完整，需物理恢复**：857f68e7待机红灯、无线Magic未恢复，遥控电源使灯恢复；eth0 Link Up日志出现，但11/102 SSH握手超时、HDMI黑；USB SysRq-W无新输出。不能判完整resume或WoWLAN通过，当前不再实验。用户断电上电后先回原内核/DT，随后补PM恢复分段证据。[记录](SUSPEND-ISOLATION-20261129.md)。

**找到本机Android候选参数差异（2026-11-29最新）**：同E900V22E-YYFROM底包Android反汇编，psci_suspend_finisher硬编码10000，CE DT为20000且固件拒绝-2；函数号同c4000001。准备独立DT仅state改10000、逐属性核对，未部署。下一经用户准备后保持raw探针不变做单变量DT对照，非盲试SMC/换bootloader。[来源与计划](SUSPEND-ISOLATION-20261129.md)。

**原始固件状态已收敛：PSCI INVALID_PARAMS(-2)**：raw探针637437da一次mem得到-2、sleep0秒，先于Magic约4.9秒退出。不是WoWLAN唤醒成功，阻塞点为CPU_SUSPEND调用参数/固件约定。下一步对照原安卓与固件，不盲换state/SMC；具体哪个参数尚未确定。当前等画面反馈。[原始结果](SUSPEND-ISOLATION-20261129.md)。

**已取得首个错误码：CPU休眠返回-22（2026-11-29最新）**：log-only探针26090a27完整mem后恢复SSH，98.891710秒实际arm_cpuidle_suspend=-EINVAL、sleep0秒；PM exit早于Magic Packet约4.7秒。WoWLAN仍未验证，先查PSCI原始状态/实际参数，不据映射后-22盲改DT。外部netconsole有PM间隙，ret来自恢复dmesg。当前等屏幕反馈，不重复休眠。[原包与解释](SUSPEND-ISOLATION-20261129.md)。

**已上线，原入口恢复，暂停无日志休眠（2026-11-29最新）**：断电恢复1ffc82d8，有线/Wi-Fi均通；pstore空、journal不持久，未取到上轮PM返回码。三个原入口已撤回探针，下次启动回原内核，当前仍测试内核。后续先补可保留日志并区分记录与错误传播影响，再休眠，不宣称唤醒通过。[恢复记录](SUSPEND-ISOLATION-20261129.md)。

**当前等待断电恢复（返回值探针一轮失联）**：d73f4d0c菜单正常后WoWLAN休眠，定时无线包已发；黑屏红绿灯亮、Wi-Fi失联，接网线/遥控电源/一次有线Magic Packet均未恢复。未读到真实返回码，不宣称睡眠或唤醒成功。下一步用户断电上电后取pstore/上次journal并恢复原入口，不再次休眠。[原始时间线](SUSPEND-ISOLATION-20261129.md)。

**WoWLAN配置成功但CPU休眠立即返回（2026-11-29最新）**：新81b41c7b iw magic-packet已启用，真正PM exit早于首包，sleep0秒；AOC菜单恢复正常。cpuidle/state初始化存在、20000受Amlogic mask支持；旧gx_pm吞arm_cpuidle_suspend返回值。已准备单指令传出返回值的独立测试内核，未部署，等用户准备再重启一轮。[证据与下一步](SUSPEND-ISOLATION-20261129.md)。

**最新范围：只测WOL**：用户暂停AOC播放/其它整体回归，仅验证有线WOL；当前Wi-Fi管理、无网线，等待用户接回网线。先核对link/MAC，再清manual legacy sticky的重启前置，不能用在线发包或休眠立即返回代替唤醒通过。

**用户指定先验AOC整体链路（2026-11-29当前执行顺序）**：原电视兼容暂缓，不切回电视或继续色深隔离。以AOC1080p60/8bit＋原Image296＋Wi-Fi为基准，按[整体回归计划](AOC-REGRESSION-20261129.md)依次播放/Stop-replay/菜单/性能，再启动与休眠。当前boot手动legacy sticky已置，完整mem前先重启；无网线不验有线WOL。

**AOC显示器正常恢复（2026-11-29最新）**：用户更换AOC Q27P1B，Wi-Fi操作，新393409f2已回原Image296；同legacy周期正常返回，用户菜单正常。自动格式8bit，原电视12bit，因此不是纯显示器型号单变量结论。下一项回原电视固定8bit、保持同分辨率/线缆再周期，需先等用户准备。不把本次记WOL/完整休眠通过。[对照台账](SUSPEND-ISOLATION-20261129.md)。

**末尾reset隔离未恢复（2026-11-29最新）**：独立单指令测试内核20d89b99启动菜单正常，legacy挂起/恢复确认跳过末尾reset（swrstzreq消失），用户仍黑。不能将0056升级为默认修复；旧优先候选已测试但不足以避免故障。已安排恢复原入口，不自动再触发。[结果](SUSPEND-ISOLATION-20261129.md)。

**独立AVMUTE/PHY均正常，优先查末尾复位（2026-11-29最新）**：正常菜单态分别单测AVMUTE SET→CLR与PHY off→on，用户均确认正常；legacy完整回调仍黑。白盒+时序日志显示fake PLL位于PHY关闭期，正式mode-set已开启PHY/ENCP后又执行hw_reset_dbg，产生时钟开关/reset pulse及输入配置清零恢复；此操作优先于继续猜PLL。尚未独立验证该helper，不能认定根因。[判据与证据](SUSPEND-ISOLATION-20261129.md)。

**休眠触发收敛到legacy回调组（2026-11-29最新）**：电视重启可恢复、换其它盒子也黑，纠正之前把彩条黑直接归为盒子下游异常。用户确认正常后，f371f657只执行early_suspend_trigger 1→等1秒→0，无CPU/完整设备PM，正常返回但用户全黑；该回调组足以复现。尚未区分具体handler，不继续盲测mem。[隔离记录及sticky标记](SUSPEND-ISOLATION-20261129.md)。

**编码器彩条仍黑（2026-11-29最新）**：断电新dd6686d9仍黑；原display/bist测试接口Oops，已用独立安全debug bist1920成功执行，读回ENCP测试使能1/MDSEL1、活动路由ENCP，用户全黑；已关闭测试。下游没有有效像素校准，排查重心下移但不宣称HDMI损坏。AVMUTE0仅OFF不等于接收端解除静音，下一候选显式CLR需先等用户确认。[证据与边界](BUILD296-EXTENDED-REGRESSION-20261129.md)。

**WOL试验后全黑，停止扰动（2026-11-29最新）**：休眠在Magic Packet前立即返回，未验证WOL；之后软/真实冷启动、restart kodi仍全黑。当前a24076f3 SSH/Kodi active、OSD完成增长不代表画面正常；普通SDIO49.8MHz已恢复，eMMC禁用。白盒确认legacy early/late显示恢复实际执行，不能只看HDMI普通PM回调。[两条命令及边界](SUSPEND-KODI-WHITEBOX-20261129.md)。0054/0055和50项主机检查通过，ARM/硬件未验。

**HDMI软/冷启动通过、开始SDR25对照（2026-11-29，当前）**：HEVC首播及再次播放用户确认正常，活跃Stop那轮仅解码数据正常。HDMI全程软重启boot0e9bd81b、真实断电boote00faaa2菜单均确认正常；无连续1秒OSD等待，补偿already-completing。Linux起算target分别20.120/11.309s，不是整机菜单时间。经用户确认继续，当前激活独立SDR25@50 DT，保留原入口回退；只改变UHS模式能力，等待新boot与SDIO实际模式/联网结果。WOL尚未休眠，eMMC无0053仍关闭。见[扩展回归记录](BUILD296-EXTENDED-REGRESSION-20261129.md)。

**扩展回归已重新授权（2026-11-29，当前）**：用户要求HEVC、HDMI全程软/冷启动，并将UHS/WOL/eMMC纳入验证，已确认人在设备旁能断电恢复。旧WOL暂缓不再作为本轮禁止项。当前boot680fd2d2普通50MHz+临时major加载顺序基准；HEVC SDR首播用户确认正常、活跃Stop/replay硬解168帧/错误0，重播画面待反馈，再进软重启。UHS试验DT只暂存未激活；WOL仅配置读回，未睡眠；eMMC无0053构建先不启用，仍不写盘。见[明确顺序、恢复和判据](BUILD296-EXTENDED-REGRESSION-20261129.md)。

**major255冲突临时解除（2026-11-29，当前）**：用户要求临时处理，加入可撤销modprobe softdep和modules-load顺序覆盖（stream_input先于WCN）；用户同意软重启后boot680fd2d2，amstream255、wcnlog498、解码节点/mesonstream绑定恢复，Wi-Fi自动重连且无线网关3包无损，Kodi/OSD active。用户允许H.264首播后已实际硬解720p30，328帧/丢帧及错误0；用户确认首播流畅；经允许进行EOF后重播，393帧/丢帧及错误0，用户确认重播流畅，未做活跃Stop对照。现机仍原build296二进制，源码动态major补丁尚未构建部署；新固件验收后再移除临时配置。未写eMMC/env/SD。见[临时配置与实测](WCNLOG-AMSTREAM-MAJOR-20261129.md)。

**build296回归发现确定的设备号冲突（2026-11-29，当前）**：新USB boot738332e0已确认。HDMI开机plugout、62秒plugin，已有HDMI监视脚本重启Kodi后OSD完成持续增长，用户确认菜单；不是一直有HDMI条件下的OSD失败验收。hwdb跳过重建、Wi-Fi自动重连及无线网关通信通过，BT仅控制器未配对。H.264首播无法打开解码器，确认wcnlog与amstream都固定major255，前者先注册导致mesonstream -EBUSY、amstream节点缺失。新增无线补丁改WCN默认major0走已有动态分配，主机检查通过，ARM/实机未验。当前失败播放已结束，不自动重播；没有卸载WCN/重载媒体或写eMMC。见[源码根因与下一轮判据](WCNLOG-AMSTREAM-MAJOR-20261129.md)。

**USB回归关机已执行（2026-11-29）**：用户回复“执行吧”后sync/poweroff，SSH由远端断开。已请等待约10秒后断电、取SD、保留USB/有线/HDMI上电，等待用户操作。build296是否成功启动和菜单尚未验证；没有写eMMC/env。

**旧版构建USB回归准备（2026-11-29，当前）**：按用户要求先验已成功run46177203143/源码1e236f28ce，新配套build296含0048～0052与hwdb、不含0053。USB文件及入口已部署，保留295回退、294归档到USB数据区，余96.2MiB；SD救援不动，eMMC/env未写。当前仍SD boot60d9258b，旧image OSD补偿因AUTO=0拒绝导致Kodi依赖失败；本轮不改旧SD寄存器。已询问用户方便重启观察，等待回复后安全关机取SD、启动USB新构建。没有把SD运行+USB已接入当成同插优先级验收。见[回归计划与部署证据](BUILD296-REGRESSION-20261129.md)。

**AML烧录包准备（2026-11-29）**：用户要求开始制作，已对E900V22E-YYFROM底包执行实际解包/打包/校验/再解包，10内容组件一致；CE待整合文件/已测HS DT和工具落在`../aml-burn-work/`。白盒发现eMMC厂商初始化可写调谐/修复key，新增默认关闭的Linux0053及专用离线DTB作为只读备份前置。47项workflow主机检查通过，ARM待验；未部署新内核、未写eMMC/env、未重启。下一步含0053的decoder/image构建后再安排探测，尚无可烧录的CE成品。见[详细制作与验证](AML-BURN-PACKAGE.md)。

**SD救援菜单确认（2026-11-29）**：用户确认修正旧依赖后界面正常。SD独立启动及菜单通过；SD/USB优先级、eMMC访问未验。已单独整理[制作、更新与恢复手册](SD-RESCUE-GUIDE.md)，明确实体卡/脚本/原始img区别；USB旧img不可直接当最终成品复用。当前未做新实机操作。

**SD独立引导通过、Kodi依赖修正（2026-11-29）**：新boot d6222caf，cmdline sd295、FLASH/STORAGE均来自mmcblk0救援UUID。用户报告停logo，查明多复制的旧Kodi drop-in Requires不存在的runtime OSD service；SYSTEM内置image service已recovered。已备份并移除旧依赖，用户允许后start Kodi为active，等待菜单反馈。制作脚本已修，USB原始img尚未同步修正；SD/USB优先级及eMMC访问仍未验。见[详情](SD-RESCUE-20261129.md)。

**SD独立启动测试准备（2026-11-29）**：用户回复“方便”后已执行`sync && systemctl poweroff`，SSH由远端断开。已请用户等待关机后断电、拔USB、保留SD/网线重新上电。当前等待物理操作，尚无SD启动结果；未写eMMC或修改env。

**SD救援写入完成（2026-11-29，当前）**：用户明确允许覆盖约2GB旧SD后，限定SD类型/容量/原UUID及USB根系统，再卸载并写入1536MiB救援镜像。刷新块缓存后全量读回SHA256一致（321.7秒），FAT/ext4 UUID符合预期，原文件备份仍在USB。未写eMMC/持久env、未重启；当前USB build295同boot b32af6c0继续运行。已询问用户是否准备好安全关机、拔USB、SD独立上电，等回复后操作；独立引导及优先级尚未验证。见[结果](SD-RESCUE-20261129.md)。

**SD救援准备（2026-11-29）**：用户要求开始，现机约2GB SD含旧文件，已备份到USB（归档193159168字节并列目录通过）。已在USB生成1536MiB build295独立UUID救援镜像，loop全部释放；等待同意覆盖实体SD。尚未写SD/eMMC或重启，SD独立启动及优先级未验，首版仍禁用eMMC。USB日常入口不变；下一步先写卡/读回，再另等用户准备好验证SD启动。见[方案与证据](SD-RESCUE-20261129.md)。

**四周裁切只读核查（2026-11-29）**：build295当前输出1080p60、fb0可见1920×1080、Kodi实时skinzoom=0、无保存的分辨率校准，fb0 scale/free_scale关闭。用户观察电视四边遮挡，待电视过扫描/点对点设置对照，尚不能排除驱动；未改显示或重启。蓝牙仅控制器识别，配对与遥控功能标记未验证并暂停。见[TODO](TODO.md)。

下一轮顺序见[当前TODO](TODO.md)：已更新build295无线实测、0050可用基准、0051/0052 UHS源码与待验矩阵；蓝牙配对仍按用户要求暂缓。WOL本次测试已由用户取消，不自行休眠/关机。

**UHS调谐算法修正（2026-11-29，当前）**：用户要求继续修UHS，新增Linux0052仅GXLX2 SDIO保留原DAT1，从通过窗口选中点（含全窗），实际写相位后追加40次CMD19 pattern确认，失败沿0051恢复；不再追求全窗“锐化”。真实函数及pattern matcher注入检查通过，46项主机检查通过；离线SDR25/50/104测试DT生成器真实DTC及逐属性比较通过。默认非UHS、现盒子不变；下一步含0051/0052的decoder/image ARM构建后按矩阵验证，不能宣称UHS已可用。见[算法与测试工具](UHS-SDIO-20261129.md)。

**UHS首项修正（2026-11-29）**：Linux0051仅GXLX2 SDIO限制4位DAT1扫描，防15→16污染邻位/回绕死循环；失败恢复旧DELAY/ADJUST并返回真实错误，补模式/电压意图/窗口日志。默认0050仍不启UHS。46项主机检查通过，ARM与UHS实机待验；白盒确认SDIO电压切换返回0不代表实际切换，下一轮应先SDR25隔离UHS协商，再查SDR50/104调谐。现盒子不动。见[修正、原理及矩阵](UHS-SDIO-20261129.md)。

**可用无线基准落地（2026-11-29）**：按用户要求新增Linux0050固定SDIO父/子50MHz、去UHS caps，SYSTEM modules-load.d主动加载sprdwl_ng打破枚举依赖环，保留原udev带起BT。编译DTB/验证、补丁顺序及实际overlay检查通过；新镜像自动启动待验。盒子保持已测Wi-Fi不变，不重启。接下来独立修GXLX2 SDIO调谐边界，默认不开放未验UHS。见[源码基准](UWE5621-WIRELESS-20261128.md)。

**Wi-Fi实际通信通过（2026-11-29，当前）**：用户电视连接后，同b32af6c0的wlan0获192.168.31.102、5GHz5825MHz；绑定wlan0的两组10ping均无丢包、外网HTTP204、局域网16MiB传输约74.4Mbps，RX/TX错误0，未借eth0通信。临时测试服务器已关，蓝牙配对按用户要求未做。50MHz无UHS DT及主动加载仍是运行时验证，待落地源码/自动加载并回归，长期/2.4GHz连接未验。见[实测](BUILD295-WIRELESS-20261129.md)。

**无线普通高速模式推进（2026-11-29，当前）**：用户授权软重启后新b32af6c0，50MHz上限不变仅去UHS caps，SDIO枚举/WCN固件ready/wlan0/BT控制器均出现，Wi-Fi扫描成功；BT实际配对未验。用户指定先不配蓝牙、改验Wi-Fi联网；已请求目标网络或电视连接，等待回复后检查DHCP及绑定wlan0通信，eth0保持。DT仍为临时对照，主动加载尚未持久，非自动启动验收。见[本轮结果](BUILD295-WIRELESS-20261129.md)。

**无线50MHz对照（2026-11-29，当前）**：用户重启后新f160f93f SSH恢复，50MHz DT确认生效；单次sprdwl_ng加载约6s有限返回，SDIO调谐全窗转空窗失败、WCN rescan超时，无设备/hci0。不是Wi-Fi可用，modprobe退出0不代表射频成功。保存本boot完整日志；下一项保持50MHz只关闭继承UHS caps，需用户确认再次重启后执行，尚未部署。见[对照结果](BUILD295-WIRELESS-20261129.md)。

**build295无线测试（2026-11-29，当前）**：用户授权部署重启后，新fc9a3767在线，SYSTEM295/Image295配套且无线模块存在、OSD镜像补偿recovered（菜单反馈待回）。SDIO host存在但芯片未枚举；手动加载sprdwl_ng卡在200MHz调谐全窗循环，源代码4位d1_dly<16存在回绕路径。已保存现场、准备只降SDIO父/子频率50MHz的DTB对照，尚未部署；已询问菜单状态和下一次重启，等用户明确回复。保留FLASH的build294回退，无eMMC/显示操作。见[部署、故障及停止条件](BUILD295-WIRELESS-20261129.md)。

**有线WOL启用（2026-11-28，用户指定）**：同787ad4a9 ethtool从d改g成功，wakeup=enabled；安装开机自动启用服务，当前服务success且重复设置跳过，未休眠/关机。源码overlay带同功能；新0049与板DTS补旧GXL internal PHY消费的wol=1，编译DTB/验证通过。当前旧DT未热改，完整唤醒未实测，尤其厂商shutdown仍可关闭PHY；纠正旧审计把G12A mac_wol分支直接套本机的推论。见[配置、MAC与验收边界](WOL-20261128.md)。

**OSD早期恢复源码修正（2026-11-28，用户指定）**：新增Linux0048，仅GXLX2记录总线发布前的OSD start意图，ready notifier在video回调之后通过原rdma_config恢复CH3；用现有OSD锁串行start/stop/回调，释放前取消并注销，检查活跃状态与真实DMA范围；保留SYSTEM补偿和内核禁用开关。增加原OSD等待超时日志，未缩短等待/改CTRL/共享reset。45项主机检查通过，尚未ARM构建或实机部署；不能宣称超时已消失。下一步新decoder/image验同boot早期恢复、完成持续增长、补偿零写和可见菜单，再验播放/重播。见[实现、锁序、开关与验收](OSD-EARLY-REARM-20261128.md)。

**hwdb预生成落地（2026-11-28，用户同意）**：decoder在SYSTEM压缩前根据最终vendor规则预生成hwdb；保留用户规则触发/run重建，未mask服务。Ubuntu构建器补装工具，镜像层变更保留内核/工具链缓存。主机保护检查、既有检查，以及盒子/tmp内真实255生成/查询/条件验证通过；未覆盖系统文件、未重启，真实Ubuntu249→新ARM镜像与启动节省仍待构建验收。见[实现、证据边界与回退](HWDB-PREBUILD-20261128.md)。

**引导链研究（2026-11-28，只读）**：同787ad4a9归档完整启动日志。hwdb重建在关键链上实测3.150s；initramfs的platform_init/FB操作存在多处约1秒间隔，源码OSD等待超时1000ms与已知CH3直到17秒才恢复相符，但逐调用耗时尚未采集，未认定所有间隔同因。已按U-Boot/内核/initramfs/systemd/Kodi划分证据和下一轮测量，未更改用户当前构建或设备。见[引导链、时间线与优化顺序](BOOT-CHAIN-20261128.md)。

**重启补偿验收与源码集成（2026-11-28，当前）**：build294软重启boot787ad4a9，Kodi前oneshot从AUTO0x120/独立OSD计数0恢复CH3，计数12→26、后续4593→4655，用户确认“正常”。Linux+systemd目标17.569s，不含U-Boot或上电到画面测量。按用户要求将同一补偿纳入decoder的SYSTEM overlay和Kodi依赖，默认正常引导wait0/log4；源码契约绑定固定revision与布局，保留现场状态保护和禁用开关。43项主机检查通过，overlay更新保留已编译内核/工具链。现盒子未再更改/重启；下一步decoder + image构建后验收新镜像，不把一次旧镜像软重启成功当通用内核根修或断电/热插拔验收。见[原始证据、镜像路径及回退](OSD-BOOT-RECOVERY-20261128.md)。下列条目保留历史现场，已被本条结果更新。

**OSD单次恢复成功、用户要求先保持（2026-11-28，当前终点）**：用户同意观察后，只恢复CH3 AUTO触发/方向，0x120→0x010001a0；OSD独立完成0→61→123，读回AUTO014001e0（回调后CH2也配置）。无CTRL/共享reset/分辨率变化，用户反馈“还行，先这样吧”。已停止继续调整/重启/播放，保持该会话，保存原包后断开SSH。当前运行时恢复不跨重启，尚未实现持久初始化重放；启动快速配置仍在盒子上，源码默认未启用该候选。见[恢复结果和暂停边界](OSD-STARTUP-RDMA-20261128.md)。

**菜单迟到收敛到OSD RDMA（2026-11-28，当前）**：同2a016423，无屏保仍迟到。独立OSD完成0，视频IRQ每秒+60；CH3表地址有效，AUTO=0x120（缺CH3触发与写方向），reset仅2。源码证明OSD表地址走原生接口，触发却经晚发布codec dispatcher，0.5/0.9/1.17s早期设置先于1.338s发布而丢弃，且未重放；overflow>500会CPU直写，吻合晚出菜单。最小CH3恢复脚本已准备，尚未执行，等待用户观察确认；不写CTRL/共享复位/切分辨率。见[源链、实机寄存器与下一项](OSD-STARTUP-RDMA-20261128.md)。

**第二轮菜单迟到/偏暗（2026-11-28，当前）**：同0db732f8，无额外显示操作，用户稍后报告菜单出现但很暗；反馈后uptime234.58s，精确首帧时间未获。RPC屏保/DPMS均false，配置确有3分钟dim，不能据配置直接判当下省电。207.067s有fb update_table_item overflow/rdma_cnt0，尚未建立因果。已请用户轻按方向键一次看亮度是否恢复，等待反馈；不重启/改寄存器。见[菜单迟到与偏暗记录](BOOT-SPEED-20261128.md)。

**快速启动同配置复测（2026-11-28，当前现场）**：首次快速启动用户稍后报告画面自行恢复，要求同配置软重启；未执行回退。新boot0db732f8，自动初始化1.330s、Kodi目标约17.061s（不含U-Boot）；用户再次报黑。只读：HDMI HPD1/AVMUTE0/1080p60，Kodi Home，屏保/DPMS false，无vdec；VSync与RDMA IRQ约每秒+61。只说明时序/软件活跃，未证明有效图像。当前保留现场，未继续改显示/播放/重启；源码默认仍未带入该候选。见[第二轮证据](BOOT-SPEED-20261128.md)。

**启动优化未通过（2026-11-28，当前）**：用户请求优化并同意观察重启；build294不换内核/SYSTEM，试验wait=0/log4及取消Kodi阻塞等网络。新bootf01e34cc，1.334s初始化complete、Kodi active/Home，但用户报告界面黑。仅只读保存，未继续改显示/播放/重启；已请求回退重启，等回复。源码默认启动脚本已撤回本轮试改，失败候选不进正常构建。下一项先恢复之前正常菜单，不继续性能叠加。见[启动阶段、失败现场及回退](BOOT-SPEED-20261128.md)。

**build294部署完成（2026-11-28，用户指定）**：成功run46126690423/源码491fb30742（全legacy+关闭态减负+HEVC DMC修复）已部署，原始内核/SYSTEM配套，仅DTB带已测TF启用。新bootd94c005b，SSH在线、TF自动挂载，显式硬件初始化complete，用户确认菜单“正常”。保留293H回退，flash余44.6MiB。不含后加UWE无线接入，未做新视频/颜色回归；诊断启动wait=1仍保留，后续重启需记录日志后释放。遥控慢半拍用户要求暂停，无效dirty0配置已回退；不把红外正常延迟当已证实结论。见[版本、部署与实机记录](BUILD294-DEPLOY-20261128.md)及[遥控阶段记录](REMOTE-LATENCY-20261128.md)。

**TF卡启用（2026-11-28，用户另行要求）**：源码启用SD_EMMC_B，核对P291 CARD_6检测/3.3V配置；现机旧293H仅改原DTB status，备份后软件重启。新boot91eb4cd5，status=okay、meson_mmc_probe成功且driver绑定，SSH恢复；随后用户插卡，1.89GiB SD卡热插枚举、vfat自动rw挂载通过；8MiB随机数据O_DIRECT写+fsync/直接读回SHA256一致，临时文件已清理，无新增I/O错误。仅验该卡基础读写，未覆盖其它卡或长期压力。未升级内核/SYSTEM、未改显示寄存器、未写eMMC。详见[配置与原始证据](TF-CARD-20261128.md)。

**无线接入（2026-11-28，用户另行要求）**：基于491fb30742复用CE pinned UWE5621 SDIO Wi-Fi/BT包，启用本板SDIO A及参考GPIO，配套修复可选BT host-wake和隐藏构建目录漏装模块，未操作设备网络/电源。主机与DTB检查通过，ARM构建/无线实测待验；不改变HEVC DMC/legacy显示基准结论。见[无线接入及待验项](UWE5621-WIRELESS-20261128.md)。

**本次整屏黑恢复（2026-11-28，单bit因果验证）**：用户允许后，同b6444de0/旧293H、无活动player，只将DMC_REQ_CTRL deef→dfef（仅bit8），不重启/播放/唤醒屏保。OSD/普通/共享IRQ恢复推进，STATUS读请求回Idle/pending清零，watchdog reset_count停19927；后续REQ仍dfef、IRQ持续增长。用户确认“恢复了”。确认本现场准入位的恢复因果，源码HEVCB错分支与之吻合；原EOF清位瞬间未录，不混同旧SDR/CSC故障。media0004已修防清位但未编译/部署，旧293H再放HEVC可能复发。下一项最新decoder/image构建，部署前保存基准，首播前核对bit8，再验EOF/Stop/replay及菜单；当前不再操作播放。见[原包与验收边界](HEVC-DMC-BIT8-20261128.md)。

**HEVC DMC bit8候选收敛（2026-11-28）**：只读STATUS9b0a/FIFO2020/pending0，按相近GXL文档解为OSD通道3的AXI读请求未服务；RDMA gate位开、表地址在RAM范围。发现media0003只修VLD，HEVC enable/disable仍因CPU>=G12给GXLX2加bit8，而GXL表bit8是VPU读0。实机运行DT基址核对后REQ_CTRL=deef，bit4/8/13均关，与HEVC EOF及共享取表停滞吻合。新增默认media0004仅排除GXLX2 HEVCB、保留bit8，真实C函数及相关主机检查通过；ARM/实际恢复仍待证。下一项准备仅OR bit8（deef→dfef）的恢复试验，尚未获这一写入授权，不重启/播放。见[源码、状态、修正与判据](HEVC-DMC-BIT8-20261128.md)。

**CTRL单次恢复未奏效（2026-11-28，用户已授权这一项）**：同b6444de0/293H，核对CTRL0及burst3/3后只写fc，首次读回fc，但OSD/普通/共享RDMA IRQ均不增；watchdog持续复位使CTRL又回0。约4.81秒VSync+289/reset+14，按预定失败分支显式恢复0、读回0并停止，无重启/播放/Back。只证明单次恢复不足；没有持续保持fc的对照，不能全面排除配置问题。下一步离线追STATUS/AXI及复位重配置，不自行叠加其它位。见[原包与结果](293H-MENU-BLACK-20261128.md)。

**293H无重启续查（2026-11-28）**：故障稳态0.4秒软件窗25行无溢出：CH1/CH3仍准备表、无完成，VSync+25/reset+1，共享IRQ不动。固定RDMA读回CH1/3地址范围和VSync触发已配置，CTRL0、STATUS9b0a（完成位0）；不是配置函数没被调用。fb0 DRAM中有Videos菜单/缩略图/时钟，图偏暗，不能代替新鲜扫描像素或HDMI。源码probe应配CTRLfc，external reset不重配、ISR也有整字写者；没有正常CTRL参考，不认定根因。已准备单次恢复同probe CTRL配置试验，未获寄存器写入授权、未执行，仍不重启。见[被动窗口、读回、图像与试验](293H-MENU-BLACK-20261128.md)。

**293H整屏黑现场（2026-11-28）**：设备仍旧293H/SYSTEM293、boot b6444de0，新0045/0046未部署。无活动视频，Kodi/Videos窗口响应；HDMI HPD1/AVMUTE0，磁盘未满。用户允许单次Back后屏保从true变false，但用户确认仍全黑。03:25:00→03:26:32 OSD IRQ恒80643、共享RDMA IRQ恒161267，普通RDMA IRQ恒80634/configured增长，VSync277523→283036；watchdog重复reset21且OSD restart0。支持共享RDMA完成链停滞，非单纯屏保；无正常→异常采集，不能定位具体寄存器。暂停性能/实机变更，保存现场后等待用户是否允许重启恢复并建立正常参考。见[完整记录](293H-MENU-BLACK-20261128.md)。

**性能第一轮（2026-11-28）**：基于d47662d38c，默认decoder新增0046，只减少关闭态诊断开销：GEN3 inline地址/预算过滤，debug及playback/submit先看开关再查CPU。保留硬件写入/CSC/RDMA和活动采集语义；未加LUT缓存。主机20万组关闭态调用CPU查询400000→0，活动日志/预算保持，O2内联确认；现有38项+新增1项检查通过。无设备动作，不能宣称实机CPU/流畅度已改善。下一项ARM image构建及全legacy画面回归，再在采集关闭条件建立性能基线。详见[性能记录](PERFORMANCE-20261128.md)。

**全legacy复核（2026-11-28）**：未发现59eaf0b682生产补丁的新错误；纠正主机测试“多输出组合”原为空循环的覆盖表述，改为执行video_process/matrix_update两段真实输出尾部。73728种LCD/HDMI/dummy、帧/格式/路径/range/BS/3DLUT组合在gnu89/gnu99通过：GXLX2无G12尾部调用，其余CPU调用参数与基准相同。生产补丁未改，未操作盒子，完整ARM/颜色验收仍待完成。详见[复核记录](ALL-OUTPUT-LEGACY-BASELINE-20261128.md)。

**全输出legacy切换（2026-11-28，用户指定）**：切换前基准e5cefe4d9b，基准清单独立提交51e67ef98e。默认decoder新增0045，49处CSC/PQ/CM/VADJ选择回落pre-G12，覆盖五格式helper、idle/动态更新和LCD尾部，不按HDMI限定；14个HDR2入口及直接histogram初始化对GXLX2早退，防止旁路。其它CPU谓词/写体保持，CPU身份不变。新增实际谓词/guard主机测试通过；本轮未访问已关机盒子。下一项完整ARM image构建，之后从SDR正常参考做无隔离开关回归，再分别验HDR10/HLG颜色；非HDMI硬件能力仍未验证。见[基准、范围、回退与验收](ALL-OUTPUT-LEGACY-BASELINE-20261128.md)。

**legacy覆盖续审（2026-11-28）**：默认0044只覆盖五个SDR入口；五个格式helper仍选G12，293H额外覆盖其中HDR10/HLG两个。新增确认`get_hist`旁路可能配置HDR2/写读取索引，不能叫纯读；动态HDR更新、idle SDR策略及相邻PQ/VADJ仍有独立G12选择。POST2非LCD尾部已有底层guard，不重复报遗漏。OSD legacy缓存的消费者受reset/osd_ver/shadow条件控制，不能以缓存已写证明硬件已提交。仅源码审查，无设备动作/内核改动。下一项按293H真实legacy VIDEO矩阵/LUT/mux事务建立预期写序及有界采集，先解释偏灰；不批量替换CPU判断。见[完整覆盖清单](LEGACY-ROUTING-COVERAGE-20261128.md)。

**293H HLG仍偏灰（2026-11-28，当前结果）**：两额外helper分支切换后，用户确认可见彩条但仍偏灰、主观稍改善。mode2/csc_en7，HDR2请求和区域word在已保存前缀均0，legacy矩阵/LUT写者出现，支持路径切换但颜色未通过。65536条overflow1，三legacy LUT端口52446条为主体，不能当完整窗口。只读归档完成，未再操作播放/参数；HDR10在293H未测。下一步先查legacy LUT使能/矩阵路由和配置调用来源，解决有界观测，不调饱和度掩盖结果。见[293H结果](BUILD293H-HDR-HELPER-TRIAL-20261128.md)。


**293H两个格式helper实验（2026-11-28，进行中）**：用户授权继续，在293L五处选择外仅新增HDR10/HLG各一处NOP走legacy入口，源候选0046未安装。原hash/opcode与ARM64反汇编核对、重复生成与错误源拒绝通过。USB新bootd6929b25，原293/293L回退保留，余44.7MiB；新日志READY后释放init，首播前hdr_mode2，Open HLG一次。cur_signal_type为HLG、mode5、解码推进错误0；画面及实际写者结果未判定。下一步仅等用户反馈并读原包，不自动重播。详见[293H实验](BUILD293H-HDR-HELPER-TRIAL-20261128.md)。


**剩余G12调用核实（2026-11-28）**：确认HLG自动匹配后`video_process→hlg_process`内部CPU>=G12分支再次调用VD1 HLG_SDR/OSD HDR_BYPASS，真实index137–140与CTRL index146=e05f匹配。不同于Stop bypass的1c040，不混同单bit原因。HDR10/hdr10p/HLG→HDR/SDR→HDR四个helper也有源码可达G12入口，未假称本轮执行。完整栈真实谓词和原包核验通过，无设备动作。下一项可在用户授权下仅额外切换HDR10/HLG两个helper做低成本实验，不能据黑屏断言SoC无HDR能力。详见[函数级审计](HDR-G12-HELPER-AUDIT-20261128.md)。


**HDR10/HLG实测（2026-11-28，当前结果）**：293L上两者HEVC Main10解码、PQ/HLG识别成立，默认hdr_mode0均偏灰（HLG更灰），HDR→SDR未通过；接收端EDID无HDR能力，未验证直通。用户授权只改当前HLG hdr_mode0→2后黑屏；4499条无溢出，PROC_MATCH=5，真实VD1 HLG_SDR+OSD HDR_BYPASS及HDR2写者命中，对应尚未转换的hlg_process内部G12分支。不能据此判芯片无HDR硬件。黑屏后仅只读，设备保持hdr_mode2/flush0，无重播/恢复。下一步若继续先核对格式helper，不能简单默认mode2。见[格式结果与原包](HDR-FORMAT-VALIDATION-20261128.md)。


**legacy CSC正式源码候选（2026-11-28，当前步骤）**：将293L通过的五处选择原样源码化为默认decoder补丁`0044-gxlx2-legacy-sdr-csc-routing.patch`，仅限GXLX2，未安装cache-deferral候选。五个实际谓词host测试确认其它CPU ID0..127不变；全部helper/write body不变，完整补丁应用、HDR/debug/init/采集/缓存回归通过。HDR10/HLG/SDR→HDR专用helper仍有独立G12分支，已列表，不宣称全HDR修复。下一项源码ARM构建decoder/image，source_trace关、VDIN沿用开启；本轮未触发构建或操作设备。详见[正式修复与格式边界](LEGACY-CSC-FIX-20261128.md)。


**低成本legacy实机通过（2026-11-28，当前结果）**：用户要求最小成本试验，固定Build293仅改五处分支生成293L，不全编译。新boot6df8d570，用户确认首播与默认Stop/replay均正常；未屏蔽HDR，flush=0。3067/280/14778/168行齐全无溢出；Stop实际走legacy矩阵/LUT控制，无HDR2请求/区域软件写入，CTRL保持d05f，FIFO变化。与默认A黑屏、Stop禁HDR的B正常一致，支持所测SDR legacy路由；不是全HDR或重复验收。五处源等价候选0045不进入默认构建，原293可回退。下一步正式源码化和格式能力审查；本轮不再播放。详见[legacy实测](BUILD293-LEGACY-CSC-TRIAL-20261128.md)。


**HDR白盒写序收敛（2026-11-28）**：用户要求优先白盒、暂不加实验入口。本地执行固定源码CTRL RMW，精确复现d05f→1c040；这是bypass主动配置，不是随机损坏/软件RMW错值。差异bits0/1/2/3/4/12/16，bit13无变化；LUT payload不上传，但enable改变仍可参与故障。A独有79地址=VD1 39+OSD 39+wrap1，clock gate与矩阵也在候选范围。legacy_vpp与G12 HDR选择存在软件能力分类不一致，硬件适用性仍待证。测试通过，无设备动作/新内核补丁。详见[白盒写序](BUILD293-HDR-WHITEBOX-WRITES-20261128.md)。


**Stop HDR因果隔离B组（2026-11-28，当前结果）**：同Build293、新boot2dac9312，首播用户确认正常；仅Stop异步清理期间disable_flush_flag=1，Open之前恢复0。用户确认重播正常。6374/222/12329/280行无溢出；VD1/OSD HDR_DISABLED实际命中，整段无HDR bank软件写入，HDR CTRL保持d05f、矩阵0、FIFO恢复变化；最终flush0。默认A组重播黑屏且CTRL=1c040。支持触发范围收敛到Stop HDR家族事务，但全局开关同时拦VD1/OSD及相关入口，未定位单模块/单bit，单次非永久修复验收。下一步拆分VD1与OSD写者，先准备选择实验，默认关闭；本轮不继续操作播放。详见[B组结果](BUILD293-STOP-HDR-RESULT-20261128.md)。


**Build293白盒跟进（2026-11-28）**：确认首播也未执行HDR事务；Stop fake FORCE_SIGNAL执行HDR_BYPASS，重播仅return2/7不代表重配。发现hold前信号缓存被消费，真实C前缀复现成立；但相同SDR metadata反例证明仅延后缓存不够。0044仅保存在candidates，不进入默认构建。下一项准备使用现有disable_flush_flag仅隔离Stop HDR家族事务的受控B组，需新正常基准、用户先许可；无需重编，尚未操作设备。范围/停止条件见[白盒与实验计划](BUILD293-CSC-WHITEBOX-20261128.md)。


**Build293实测（2026-11-28，当前步骤）**：run46047603617/fb2ea8ae69已部署，USB余100.2MiB，292回退保留。API2；用户确认首播正常、Stop/replay黑屏。独立正常参考与连续Stop→replay及黑态窗口均齐全、无溢出，4438/276/10025/222行。Stop批506写HDR CTRL=1c040及矩阵，重播无新VD1 HDR请求/CTRL写，黑态读回保持该值，正常d05f；GEN2/GEN3/FIFO配置及采样PPS稳态相同。只确认差异与软件写者，未证因果。首轮发现sysfs末尾空行解析bug，Python已修并回归，在独立新boot完成有效对照。下一步离线追踪Stop CSC/HDR调用与重播返回路径，不改寄存器、不重复播放。详见[实测记录](BUILD293-RESULT-20261128.md)。


**对照完整性补修（2026-11-28，当前步骤）**：全Stop→replay写入追溯修复phase3截断；软件onoff/global/disable状态路径差异不再被帧计数去噪一并忽略；source5采样在MMIO前领取归属token，旧代/旧phase迟到读回丢弃，合法RDMA跨phase提交保留。API2与八项核心寄存器验证拒绝旧范围并写入数据契约；此前导出损坏不阻止outcome只读留证，未配对/身份不明不宣布未复现；原导出解析损坏不阻止独立只读留证，只有first设置一次音量。生产C和反例主机测试通过，本轮未操作设备，ARM/实机仍待验证。下一步构建最新decoder/image，再按文档一次正常→Stop/replay→反馈后快照对照，不新增猜测性寄存器修复。

**对照目标审查修复（2026-11-28，当前执行入口）**：固定同boot/同视频、用户确认正常→Stop/replay→用户确认结果。新增outcome只读采样，将确认结果后的稳态与启动窗口分开；正常原页在Stop前校验，并在同代连续窗口内记录Stop前参考；异常重播缺调用/溢出保留partial和missing供定位，不能因故障路径未成功而拒绝分析。两组采样条件一致、保留零值，不用FIFO数值决定正常/黑屏；录制冻结/满额禁止新媒体动作，核对实际Stop/Open发送避免Stop-only误判。0043另补quiet遗漏的GEN2/GEN3/MIF FIFO/matrix四项已有安全读回（固定27项），需构建最新版本。对应反例与真实C hook测试通过，未操作盒子。下一步只做新构建实测，不写修复寄存器、不新增猜测隔离。见[新版步骤](PLAYBACK-AUDIT-20261127.md)与[目标审查](PLAYBACK-CAPTURE-REVIEW-20261128.md)。

**后续采集审查（2026-11-28，已修）**：对`17e7e7285d`复核发现session实为禁用/reset也可推进的生命周期epoch，已拆开注册epoch/显示epoch，避免齐全记录被旧provider过滤器误删；RPC加入总deadline、累计字节上限和增量UTF-8，慢轮询不能绕过超时；连续Stop owner导出后仅phase3补采受保护HDMI端点。相应反例主机测试通过，0043内核未变，未连接或操作盒子。详见[审查记录](PLAYBACK-CAPTURE-REVIEW-20261128.md)。ARM/实机仍待验证。

**采集器二次审查（2026-11-28，已修）**：审查`1ec2c80db9`发现强制HDR/PPS真实配置会误拒合法显式返回、比较器可接受同boot混用阶段、preflight遗漏实验残留。现将“观察到跳过”与“缺事件”分开；加连续generation/时序/工具hash/策略/播放会话关联，正常参考与重播读回单独比较，并拒绝遗留GEN3/OSD/G12-MIF实验、活动pixel/edge与verbose通道。反例主机测试通过。本次仅用户态及文档修订，0043内核补丁未变，未操作盒子；ARM/实机仍待完成。见[二次审查](PLAYBACK-CAPTURE-REVIEW-20261128.md)。

**采集修复已实施（2026-11-28，尚未部署）**：新增0043活动期append-only导出/API标识、65536条有界缓冲、同代phase切换重新分配安全读预算；ring-only读回不再执行逐帧pr_info。新增`e900-playback-session.py`：显示事件/配对DCU-PPS/VD1 HDR/读回门槛，独立用户确认正常参考，Stop异步边界超时阻止重播，同代连续Stop→replay，RPC boottime，保存失败记录。旧compare明确不完整，不能接受Build292作为完整转换。详见[新版采集步骤](PLAYBACK-AUDIT-20261127.md)。主机回归、补丁应用、缓存复用通过；需要重新构建decoder/image，尚无ARM编译/实测结果。本轮未操作设备，不宣称黑屏已修。

**Build292严格审查（2026-11-28，覆盖下方原报告）**：判定为“复现有效、转换采集不完整”，详见[严格审查](BUILD292-STRICT-REVIEW-20261128.md)。除首播/重播过早冻结，还确认Stop after disable=0、replay before disable=1：异步清理跨过未记录间隙。没有独立正常稳态参考，不能把Stop初段当作完整正常基线；17项地址同值不能排除MIF/PPS/混合。4096容量及实际首帧hook可达性待验证，“无需重编”撤回为条件判断。下一轮先修执行门槛，取得Stop前正常参考，再无间隙覆盖异步清理/重播配置；未满足则不触发故障。本次审查仅本地读码/核对原页，未访问或操作盒子。

**Build292实测（2026-11-28）**：同boot `1fc94561` 初始化释放成功（status2），HDR实验N、hold0、RDMA1,0、音量0。用户确认首播彩条正常，真实Stop后重播黑屏。first/stop/replay分别617/72/267行、均无溢出；黑屏稳定期另采1617行、无溢出，解码2181帧且无错误。首播/重播采集按decoder出现冻结过早，未覆盖DCU/PPS/HDR初始化；不能将缺事件归因漏调用。Stop开始仍活动窗口读回与稳定黑屏对比：MIF/PPS/misc所采配置相同；FIFO非零→0；HDR CTRL d05f→1c040，3802/3804/380e 0→4000000、3806 0→400；HDMI HPD1、AVMUTE0、同模式。此参考属于Stop初段，不伪称单独稳定正常基线。原始时间线/RPC/快照及限制见[evidence/build292/summary.json](evidence/build292/summary.json)。未改寄存器、未执行HDR恢复实验；最后状态为持续黑屏播放。下一轮先修正采集冻结条件为实际首帧及下游配置覆盖，保留全窗口后再找最早异常写者，无需因此重编内核；再次重启/播放需按用户在场约束确认。

**Build292部署（2026-11-28）**：用户授权部署run45936122839 / `7c378a97a9`，配套Image/SYSTEM/initrd/DTB已写入U盘版本化文件，新boot `1fc94561-e738-488d-a2ca-4695586ab346`，内核Nov27 04:08:36。FAT剩余100.7MB，原文件保留、旧启动脚本备份在`/storage/e900-build292/previous`，未写eMMC。新playback接口可用（generation0、4096容量、overflow0），HDR恢复实验N，No vdec；网络日志已确认READY。目前init状态1，等待用户许可释放初始化及首播，尚未进行播放验证。原始部署材料与网络日志：本地`../trial-build292/`。

**范围收敛（2026-11-27）**：用户要求不重复排查已有正常证据的Canvas源帧。本轮停止增加Canvas读取，保留历史正常/持续更新结论及其boot范围；VDIN目标缓冲区有效性与源Canvas是两件事，前者不再阻塞下游函数/配置对比。0042补充DCU/PPS实际提前返回与CSC/HDR七条返回原因，避免把外层返回误判为配置已执行。

**部署约束更新（2026-11-27）**：用户要求全链路观测补齐后再部署，当前暂停部署。0041进一步补DCU/PPS调用进入/返回、四项HDR矩阵系数实际读回，比较器输出带原始行定位的函数/寄存器候选；尚无新固件实机数据，不能宣布已锁定根因。见[全链路覆盖与门槛](FULL-CHAIN-OBSERVABILITY-20261127.md)：0039/0040已补HDR/格式器/PPS实际配置、HDMI端状态与VDIN同帧槽关联，完整VDIN及相关主机回归通过；ARM构建、物理Canvas地址与中间像素端口实机校准仍未知，不把代码实现当作校准完成。

**首播/重播观测补齐（2026-11-27，源码阶段）**：见[成对观测说明](PLAYBACK-AUDIT-20261127.md)。新0038独立有界时间线关联provider/首帧/真实关层/onoff与帧计数、PPS/CSC/HDR调用、普通RDMA准备与IRQ、OSD可变表及关键允许地址直接分派，活动态安全读回5项MIF/VPP。原0035接口不变；用户态分first/stop/replay采集原页并比较。ARM编译、部署和实机三段配对尚未完成；不是宣称全部寄存器/所有写者/每级像素已覆盖。当前盒子仍Claude固件，本轮没有重启或播放。

**当前进展（2026-11-27）**：用户授权实施默认关闭的HDR恢复单变量实验。Claude的0037(bit12触发)和0038(计数赋1)已审查，不能作为根因已定位/修复已验证，详见[审查报告](CLAUDE-PATCH-REVIEW-20261127.md)。旧判断原文保留于[历史记录](CLAUDE-CLAIMS-20261126-HISTORY.md)。

代码与盒子当前均以Claude版本为起点；实机只读核对为4.9.269、编译时间Nov26 15:36:29 UTC，boot `dc859e23`、init=2、global=1、hold=0、No vdec。尚未部署新的实验。

源码已实施：[HDR恢复实验](HDR-RECOVERY-EXPERIMENT-20261127.md)。0038计数hack已移除；0037替换为真实global边沿触发、仅GXLX2/VD1/同播放会话的一次重配，默认关闭并记录请求/消费/取消及调用。状态函数主机测试、整套Linux补丁应用及原HDR写序检查通过；下一项为ARM构建，尚未部署。主机验证、ARM构建、部署、实测分开报告。测试使用同一新构建开关关闭/开启的独立新boot对照；Claude现有固件不是关闭组。VDIN静态回采有效性缺口保留，最终画面需用户确认。

**历史 A1 实验参考**：首轮[A1结果](A1-RESULT-20261125.md)：boot `fec930cf`全窗口保持混合位，短期动态彩条，未获物理电视反馈。独立新boot [A1复核](A1-REPEAT-20261125.md)为**PARTIAL**：boot `e8a5f96c`混合位实际保持，但用户明确电视黑屏；after和一次无扰动补采共四张原包的完成计数/时间戳推进，彩条像素hash完全相同。

**准备进度**：离线A1证据检查器已审计，历史默认脉冲作为负对照被正确拒绝；原包/PNG及原始页核验通过，见[检查器审计](A1-GATE-AUDIT-20261125.md)。两轮A1均未涉及新内核构建，第二轮的真实电视反馈与静态回采已使“hold3避免黑屏”的主张失效。

**独立复核更新**：用户要求不沿用旧结论，已逐批复核原始数据与固定源码，见[2026-11-25独立审查](INDEPENDENT-REVIEW-20261125.md)。短脉冲恢复期提交已补齐；当前优先级改为在已有观测下区分“混合硬件关/开”与“软件关闭的PPS/HDR副作用”，不再无限等待全部中间像素探针校准。下一项建议是现有hold3＋mode2实际生效验证（未执行）。证据支持此调整：两轮实际恢复VSync起连续14个phase0样本FIFO为0；最终写值交集仅23个地址，另79个转换地址无正常基准，不能称全配置一致。本轮未操作设备。


- 当前设备已部署Build291：run45533200279，源码b54e57ddb9；0035/0036及VDIN回采已编译启动。USB启动，无eMMC写入。
- boot `9bde700f-2779-4f49-90c0-b3ed885624c8`：用户确认首播彩条正常，并在回采开启后再次确认正常。
- 无输出切换正控完成：mode2记录512行，guard=0；提交表1636行、overflow=0；四张输出回环图均为彩条且时间戳/完成计数推进，移动白条变化。首播另采1142行提交，无溢出。
- 同一boot/播放/VDIN会话的默认关闭1秒再恢复已完成：前两帧彩条，后两帧为新鲜全黑图；162条寄存器记录完整、guard=0。提交表4064条后溢出，缺恢复窗口，明确不是完整提交证据。物理电视切换后的状态尚未问询。
- PPS/CSC隔离开关仍暂缓、未实现；不启用像素选择器，不改GEN3策略、不写eMMC。
- 正控原始数据位于本地`../trial-build291/passive-control.json`及`passive-control-images/`；精简证据见[正控摘要](evidence/build291-passive-summary.json)、[前帧](evidence/build291-passive-before_0.png)、[后帧](evidence/build291-passive-after_1.png)。

## 当前思路与数据是否足够

现有数据足以确认真实故障及Canvas到legacy ENCP输出回环之间的大区间，不足以指认某一级或某个触发寄存器。历史成对图像、Build290寄存器记录和最新目视分别保留其boot/场景，不能拼成同一时刻的完整链路。

代码层本轮已补无像素选择器连续状态、MIF实际准备表覆盖及同一会话输出回采，28项主机检查通过；Build291已取得0035/0036新内核的无切换正控数据。长轮提交溢出缺恢复期；后续短轮1472行无溢出，已补齐恢复期提交，第二张异常图像超时仍保留为缺口。像素点新鲜度未校准，不用非零值宣布该级正常。

Build291已完成只观察回采正控及一次正常→关闭→恢复图像/寄存器对照；恢复期准备表已由短脉冲补齐，当前按顶部独立审查执行因果拆分。需要初始系数时，在首次播放前用已有提交记录器另采初始化表，不伪造过去写入。找恢复后未恢复的状态及最早失去有效新帧的位置；正常的关闭变化不是故障本身。数据仍缺时明确记缺失，不自动转猜PPS/CSC。

## 白盒发现摘要：不是黑屏根因清单

|编号|源码确认的内容|进展与结论限制|
|---|---|---|
|W01|video_global_output_store只改global_output；get_video_enabled同时依赖enabled和global_output，故会驱动PPS重刷、CSC关层/fake SDR等副作用|不只是混合位切换；旧边界已观察到PPS/CSC次数变化，但尚未证明哪项写入致因|
|W02|primary_render_frame按new_vpp_setting/AFBC条件配DCU；get_video_enabled=false时可在没有新配置时重刷scaler|恢复global_output不等于全初始化。已有普通DCU/PPS重配对照未恢复，不能再将“补一次重配”当未验证的新办法|
|W03|运行时vpp_set_super_scaler_regs对SR专属控制原有能力保护缺口，首轮初始化保护不覆盖此路径|0030已修复并随Build290构建启动，黑屏仍在；独立保护缺陷不等于根因|
|W04|RDMA管理器看门狗跨通道共享，OSD完成可清零共享计数而掩盖视频通道停滞|已加0032独立视频超时重提；IRQ健康时仍可黑屏，不继续把所有失败归因RDMA未运行|
|W05|GXLX2数值ID会进入部分cpu_after_eq(G12A)的CSC/HDR分支；HDR_BYPASS仍配置矩阵/LUT|确认了实际调用，不证明GXLX2不能使用该路径。首播与关闭请求相同，恢复跳过也可能是合法变化检测，不强制CPU别名或整块改路由|
|W06|旧普通stage记录在enabled=0时跳过；旧持续edge能覆盖关闭窗口，但会编程像素选择器|0036已解耦为mode2，主机证明选择器/颜色寄存器访问为0；Build291已完成正控与162行关闭/恢复记录。不是“以前没有关闭期记录”|
|W07|旧capture-ready采图前会通过共享时钟API开钟|联合回采已禁止这一步；否则可能改变待观察状态。尚无证据说共享时钟就是根因|
|W08|PPS系数使用plain rdma_write_reg连续追加，非按地址去重；GEN寄存器的bit17源码命名BUSY|不再用“系数被软件去重”或“BUSY变化是漏写使能”作为无证据解释；实际硬件执行仍待提交/状态对照|
|W09|冲突槽分配循环以i检查空槽却以k写入，原函数主机输入可复现覆盖占用槽/有空槽却失败；读表优先级也有不一致|槽分配问题独立复现，读优先级语义未最终核实；都没有实机触发证据，草稿未混入本轮固件|

细节见[混合关闭/恢复白盒审计](BLEND-SOURCE-AUDIT-20261125.md)。PPS/CSC根因、G12路径硬件不兼容、GEN3 bit12/13致黑屏，仍均未证实。

## 线索台账

|编号|证据与范围|已确认|不能据此声称|后续|
|---|---|---|---|---|
|L01|目视boot f5ee55c0，证据[visual](evidence/build290-visual-held-black.json)|无像素探针也发生真实黑屏|探针造成了全部故障|保留为主复现|
|L02|Build290 boot48c9d7f3，关闭/恢复前后Canvas图均有彩条，白块位置变化|该实验中Canvas内容仍更新|不同boot的截图构成同一时刻完整链路|新轮按boot分别关联|
|L03|黑屏后VPP_MISC live/shadow/requested均100054b0；enabled/saved/global=1|恢复后混合配置和软件使能有值|硬件吞吐、时钟、复位、握手均正常|记录关闭期间实际使能，见D1|
|L04|VD1内存字段ON，VPU驱动报告664MHz，已观察门控/路由值未变|没有观察到这些配置关断|所有电源域/物理时钟正常|仅在差异证据指向时展开|
|L05|RDMA IRQ持续推进时仍黑屏；手工重提未恢复；0032已内置|完全无完成中断不是当前故障的必要条件|IRQ证明每个寄存器写值落地|结合0035软件表，保留硬件执行限制|
|L06|同次普通边界54条记录，关闭期PPS重刷5次、fake/CSC post各1次|两个候选副作用确实走过|分支计数证明实际写值正确或它就是根因|先D5对照，支持后才隔离|
|L07|首播与关闭的HDR请求参数相同；恢复时状态ON但post计数未增|变化检测可跳过后续配置|必然漏初始化或必须强制GXL/G12分支|不改HDR策略，先D5对照|
|L08|global_offset原值0 0重写，日志确认DCU/PPS重配，采样未恢复|这项普通重配不是已验证的恢复办法|暂停关闭期PPS重刷也一定无效|不重复该试验；与E1区分|
|L09|GEN3=33/3033在正常或黑屏状态均出现；黑屏目视后两者也交替|该整字值不是充分故障判据|bit12/13已知含义或应继续清位|停止盲试GEN3掩码|
|L10|VD1 GEN差bit17，源码命名VDIF_BUSY；bit0、bit29仍1|不能把bit17动态变化当漏写使能|BUSY=1说明持续产出有效像素|作为状态线索，不写回状态位|
|L11|固定点保留彩条值，下一次同点采样全零|非零值不能证明持续有效数据|据此排除某级硬件或宣布画面恢复|目视为主；新鲜度未校准前像素值辅助|
|L12|FIFO_STATUS出现0、drop_vc累计99，缺完整位语义/基线增量|这些数值被观察到|FIFO具体哪一级已停，或本轮丢99次写|没有增量/位定义前不立新根因|
|L13|上游冲突槽分配i/k问题可主机复现；读表优先级不一致尚待语义核对|存在独立软件疑点|已证明触发当前黑屏|草稿在trial-build290，不并入本轮修复|
|L14|0030运行时SR能力保护已构建启动，故障仍在|能力保护修复不等于黑屏已解决|应撤销已确认保护或扩大整族替换|保留保护，不当作新实验变量|
|L15|前轮HDR2测试在菜单状态读0x3800=0x0001c040，误判为"正常态不变"；本轮确认播放中0x3800=0x0000d05f（激活）|播放时HDR2_CTRL处于激活状态，脉冲后变bypass且未恢复|前轮"HDR2不是根因"结论基于错误前提|已纠正，见L16|
|L16|VPP差分测试boot d49e20f2：7个寄存器变化，0x3800从0x0000d05f→0x0001c040，0x3802/04/06/0e从0变非零；0x1d25/1d28归零|HDR2配置在脉冲后确实未恢复；VPP FIFO状态归零|HDR2未恢复是黑屏充分根因|已做写回验证，见L17|
|L17|手动写回0x3800=0x0000d05f及0x3802/04/06/0e=0成功，但vpp_fifo仍为0，用户确认画面依然黑屏|HDR2配置未恢复不是黑屏的充分根因，只是副作用之一|HDR2是唯一问题或已定位根因|转向VPP管线停止的真正原因|
|L18|0x1d25正常播放0x01df01b8，黑屏后0且无法写回；解码器正常、MIF canvas地址持续更新、VPP_MISC混合位已恢复|解码器有帧、MIF活跃、混合位正确，但VPP无输出；0x1d25疑似VPP状态寄存器|0x1d25是配置寄存器或写回它能恢复画面|排查VPP输出控制路径和enable逻辑|
|L19|差分扫描VD1 MIF区域(0x1a50-0x1a62)无变化；VD1_IF0_GEN_REG bit0=1 (enabled)|MIF配置在脉冲前后一致，enable位正常|MIF disable导致黑屏|问题在MIF到VPP之间的数据流阻断|
|L20|✅ 根因定位完成，创建3个内核补丁：强制HDR2重配(linux-20)、**VPP重启**(linux-21核心)、Stop状态清理(linux-22)|VPP处理单元停止是根本原因，HDR2 bypass是副作用；L17写回测试证明单独恢复HDR2不足|补丁基于理论分析创建，未实测源码|下一步：用户构建测试，验证补丁应用和实际效果|

原始资料：[Build290记录](BUILD290-VALIDATION.md)、[关闭边界](evidence/build290-global-output-edge.json)、[两轮保留位记录](evidence/build290-hold-controls.json)、[历史判断及纠正](VD1-VPP-CONVERGENCE-HISTORY.md)、[VPP差分测试](../trial-build291/experiments/VPP-REGDIFF-20261126/EXPERIMENT-RECORD.md)、[修复方案](BLACK-SCREEN-FIX-PLAN.md)。

## 对已做保留位试验的严格结论

仪器轮中VPP_MISC全程100054b0；固定值曾保持，但重新采样失去参考，默认门控控制组因此**没有执行**。不能将其写成完整A/B。

目视轮确认设置hold=3仍触发黑屏，但关闭期间未同步读取VPP_MISC，不能将“写入hold=3”直接等同“该目视轮已逐帧证明硬件两位始终保持”。D1必须补齐这一点。当前可靠结论是故障不以像素探针为必要前提，尚不能据此完全排除混合路径。

## 先补齐观测：当前执行顺序

上一版把PPS/CSC隔离开关排在观测补齐之前，顺序已纠正。当前缺少能定位最早异常的数据，不能宣称“探查能力已做好，只差实机”。

|顺序|工作|要取得的证据与边界|当前状态|
|---|---|---|---|
|D1|无像素选择器的关闭期状态记录|同一boot、同一VSync边界记录MIF/格式器、PPS控制/尺寸、blend的实际配置及软件状态。覆盖受控global_output关闭窗口；不写像素选择器，不在真实Stop/掉电状态读寄存器。尽量复用既有安全读取；能力未核实地址不盲读|Build291 ARM已通过，mode2正控512行；转换162行覆盖关闭/恢复，guard=0，未写像素选择器|
|D2|实际准备表及生命周期关联|0035扩展既有VD1 MIF/GEN2/GEN3和路由软件表覆盖；保留顺序、重复系数、批次/IRQ/取消/溢出。与D1用boot和内核时间关联；表准备/IRQ仍不等于逐字硬件执行|Build291长轮溢出；短轮1472行/36批无溢出，恢复期已覆盖。普通manager之外写者仍不完整|
|D3|明确图像/新鲜度证据|当前固定点不能作为阶段通过判据。优先以用户目视和经过当前版本正控的完整图像回采作两端证据；中间探针未通过新鲜度/无扰动校准时，只保留原始读值、标为未知|Build291四帧正控及用户回采开启后正常确认通过；转换前两帧正常/后两帧新鲜全黑；中间点新鲜度仍未知|
|D4|验证记录器本身|默认关闭/其他CPU行为不变；活动global关闭与真正Stop边界区分；错代、满缓冲、无有效帧、选择器未恢复须明确报告；保留不开观测的目视对照。完成后提交，再统一构建|28项主机检查和ARM构建通过；正控、mode2转换及短轮完整提交有效，图像第二帧超时如实标记|
|D5|同一启动的正常→异常采集与差分|先确认首次正常画面，再做一次默认关闭/恢复；保存关闭前、关闭中、恢复后的状态及提交。按时序列出第一个有证据的变化、是否恢复及最早失去新鲜数据的边界|短轮恢复表已补齐；正常双帧、异常单帧＋用户黑屏确认，第二张超时。允许据此开展限定因果拆分，不宣称根因已定|

D5分析不允许把“寄存器值相同”写成该级像素通过；若最早变化仍不能解释数据流，明确标记未定位，补针对该边界的证据，不自动转向HDR。不同boot、不同采样方式不拼成一条完整链路。

## 隔离候选：观测之后，当前暂缓

PPS关闭期重刷、CSC关闭处理、MIF/格式器恢复、GO_FIELD/握手均仍是候选。只有D5把异常边界或具体配置差异指向某路径，才选择该路径做单变量阻断。开关能避免黑屏也不等于该模块已被证明有缺陷。

若D5支持PPS/CSC方向，可复用下方预先约定的矩阵；它是条件方案，**不是当前无条件要全部执行的清单**。隔离必须限定活动非本地未压缩VD1的global_output诊断窗口，保留正常首播、恢复配置和真实Stop/掉电处理，并提供guard及实际跳过计数。关闭期hold实际生效证据属于D1，不能再省略。

## 条件矩阵：仅在观测支持PPS/CSC方向后执行

先满足D5的证据门槛，才执行所选候选的必要组；不盲目跑完四组。所有组固定同一镜像、同一长片、同一视频/HDMI模式、hold=3、global_output脉冲1秒、音量0；不开像素探针。每组新boot，从首次播放开始，用户确认基准正常后才执行脉冲；不把软件reboot写成真正断电冷启动。

|编号|关闭期PPS重刷|关闭期CSC处理|要验证什么|状态|
|---|---|---|---|---|
|E0|正常执行|正常执行|新构建默认行为仍能复现；同时证明关闭期hold实际有效|旧290目视已黑；新构建及D1待验证|
|E1|仅暂停此窗口|正常执行|阻断PPS重刷能否阻止故障|未执行|
|E2|正常执行|仅暂停此窗口|阻断CSC关闭处理能否阻止故障|未执行|
|E3|暂停|暂停|仅在E1/E2均黑时，检查组合阻断是否必要|未执行|

结果解释预先固定：

- E1正常、E2黑：先沿被跳过的PPS调用和提交差异找原因，不宣布整个PPS有缺陷。
- E1黑、E2正常：先沿被跳过的CSC处理找原因，不直接替换CPU族或整个HDR实现。
- E1/E2都正常：任一阻断均能破坏触发条件，可能是交互；不是两个独立缺陷的证明。先做重复性及提交差异核对。
- E1/E2都黑、E3正常：组合阻断才有效，核实覆盖和共同作用，不凭结果编造某个寄存器语义。
- E3仍黑，且跳过计数和guard均有效：这两个**被覆盖的关闭路径**不足以解释全部故障，转查MIF/格式器/GO_FIELD/其他关闭副作用；不能排除整块PPS/HDR硬件。
- E0不再复现：停止比较其他组，先确认默认行为/观察开销/环境是否变化，不能把任意隔离开关宣布成修复。

## 每轮记录、停止条件和验收

每轮追加结果，不覆盖旧数据。至少保存：run/commit、boot-id、组号、所有原值与实验参数、用户基准和恢复后反馈、视频时间/脉冲时间、实际guard/跳过次数、关闭期使能证据、准备表/IRQ/取消、解码计数和错误、原始dmesg、清理状态。不同boot不拼成一次链路证据。

需要用户目视时先停下来等明确回复；不要一边问一边切换。使用20分钟同源长片，避免再把60秒结束混入试验。基准不正常或视频已结束时不执行脉冲、不直接重播冒充首次播放。某组黑屏后不继续在同一boot叠加下一组。

探针代次被替换、选择器未恢复、帧释放/真正关层、guard未命中：停止相应诊断，不用其排除候选。缓冲溢出或日志缺失：保留画面反馈，但不能把不完整日志当完整提交序列。每轮按安全顺序恢复global_output=1、hold=0及隔离开关默认值；是否停止播放应与当前取证阶段一致并记录。始终不写eMMC。

某个开关能避免黑屏只代表候选收敛，不是最终修复。必须找到具体状态/写入/顺序差异，做最小源码修复，再在隔离开关全关闭时复测global_output关闭/恢复和Stop/replay，多次通过并由用户确认视频及菜单，才宣布问题解决。

## 后续结果台账

|日期/boot|组号|基准目视|实际隔离/hold证据|恢复后目视|证据完整度|下一项|
|---|---|---|---|---|---|---|
|2026-11-25 / f5ee55c0|旧290，hold=3|彩条正常|参数已写；关闭期实际混合位未同步采样|用户确认黑屏|目视有效，关闭期hold验证待补|D1—D5|

回环校准脚本默认稀疏像素探针已关闭，避免与无像素选择器的对照混用；后续优先回采正常与异常图像，不要求用户逐轮代报可由有效回采直接判断的内容。首次正控及物理HDMI一致性仍需必要目视确认。

0036实现说明：[无像素选择器的寄存器对照](REGISTER-ONLY-TRANSITIONS.md)。联合回采脚本已补齐前后各两帧及无开钟模式，28项主机检查通过。本轮未操作设备、未改显示策略、未增加隔离开关；没有新增实机根因结论。

每完成一轮先更新本表和证据链接，再决定下一项。不得把“未执行”“证据缺失”和“已排除”混写。


### Build291：同会话正控与默认转换（2026-11-25）

证据：[正控摘要](evidence/build291-passive-summary.json)、[转换摘要](evidence/build291-transition-summary.json)、[恢复后全黑图](evidence/build291-transition-black.png)。原始报告和四帧原包分别保存在本地`../trial-build291/passive-control*`、`../trial-build291/transition-images*`及设备`/storage/e900-build291/`。没有启用隔离开关或像素选择器，hold=0、GEN3实验=N、音量0。

- 用户确认首播正常；开启VDIN后再次确认正常。正控前后四帧彩条、移动标记变化，completion从37到2252推进；正控没有写global_output。
- 转换前两帧彩条，恢复后两帧RGB全部0，completion为8966、9457，时间戳不同。证明同一已校准ENCP回环仍交付新帧，但内容变黑；不是把无IRQ/超时当黑帧。它不证明物理HDMI接收端状态。
- mode2共162行：关闭首行为index8/stamp4295050075，恢复首行为index130/stamp4295050329。实际VPP_MISC在下一VSync从100054b0到100010b0，恢复后回100054b0。最后四个phase0中MIF/格式器/采样到的PPS尺寸、相位、路由、门控与前值相同；vpp_fifo由变化变为0。使能和配置恢复不能证明像素吞吐恢复，FIFO未解码位义不单独指认根因。
- 关闭期PPS调用计数0→62，CSC post/fake各0→1；恢复后不再增长。这是执行轨迹，不直接证明这些调用致因。
- 提交表48批/4064行后overflow=1，最后stamp4295050258，早于恢复4295050329。保留关闭前及前44个大表，**恢复期提交缺失**，不能宣布所有配置写入均已对比。
- 已保留的44份关闭期PPS表，其两个系数索引及66字系数流与首播三份一致。HSC_REGION34_STARTP（1d11）在首播就已出现077f和077f077f，关闭期为后者；不能把它当“只在故障出现的新值”。实际硬件逐字执行仍未知。

本轮收敛：当前版本同一会话已建立正常与异常图像锚点，并核实混合位真实关闭/恢复；新增中间配置观察未发现稳定的恢复后差值。下一项先补恢复期提交窗口（优先缩短受控关闭时长使4096行足够，需新正常基准；本黑态不追加试验），再决定是否存在漏写/不同系数/取消。不能因表溢出就猜测PPS/CSC根因或要求立即重构建。设备最后global_output=1、hold=0、GEN3实验=N，回采会话及视频未被重启；切换后物理屏幕未单独确认。


### 恢复期补采准备

用户已明确允许软件重启并以0.2秒脉冲补采。采集器新增参数已通过窗口/无效值无副作用检查，提交`ff35217cd3`，已仅部署脚本，无需新固件构建。新boot `b8356d5d-a96f-405e-ad16-74121e661f92`，收到netconsole READY后才释放视频初始化；首播与VDIN仅启动一次，联合采集必须先取得新鲜正常彩条参考才允许输出切换。结果使用`/storage/e900-build291-short/`独立目录，保留上一轮证据。0.2秒与1秒刺激长度不同，若未复现不称为修复。


补采控制通道记录：本boot两次`kodi-send PlayMedia`均没有启动解码，未启动VDIN、未切换输出；失败报告保留为baseline-start-attempt1/2.json。不能把第二次也归因为启动服务未就绪，UDP指令没有回执。随后改用TCP JSON-RPC `Application.SetVolume`、`Player.Open`并检查成功回执，首次真正解码启动成功；初始提交763行，overflow=0。没有为了循环片段重启解码器。


### 0.2秒补采结果：恢复期提交已补齐，故障仍复现

证据：[摘要](evidence/build291-short-summary.json)、[完整转换记录](evidence/build291-short-transition.json.gz)、[首播提交](evidence/build291-short-initial-submit.json.gz)、[正常帧](evidence/build291-short-before_0.png)、[恢复后黑帧](evidence/build291-short-after_0.png)。boot为b8356d5d；本地原始数据`../trial-build291/short/`。

- 用户明确反馈切换后黑屏。正常参考双帧有效；恢复后取得一帧全黑，completion1139、timestamp4294947854，比正常参考494/4294943825新。**第二张回采脚本15秒超时**，image_evidence_complete=false；不是完整黑帧对，不能从超时直接断言IRQ停滞。
- mode2共66行、guard=0，覆盖关/恢复。提交1472行/36批、overflow=0，恢复期提交已覆盖；35批有软件关联IRQ，最后一批仍pending，无取消记录。prepared/IRQ不等于逐字硬件执行证明。
- 初始与转换共有寄存器的最后提交值，仅Canvas地址1a51/1a52不同（轮换帧地址）；不能将该比较扩大到未覆盖寄存器。14份转换PPS系数流均与首播三份66字流完全相同；未发现软件准备表的系数丢失/错序。恢复批18仍完整重刷PPS；批19提交VPP_MISC=100054b0且随后有关联IRQ，实际读值也恢复。
- 实际采样MIF/格式器/PPS配置的恢复末窗与前窗一致，持续差值是vpp_fifo读值归0；缺位义/有效吞吐证据，不能据此定位具体FIFO或归因。
- 关闭首批5中同时有78次HDR2寄存器提交及PPS/混合关闭。**首播提交记录无HDR2写入**，因此缺正常态HDR2配置基准，不能说这78次值与正常不同或已证明漏恢复。现有csc_post/fake计数只证明调用执行过。
- 保持现场：global_output=1、hold=0、GEN3实验=N；解码帧数3786、软件/硬件错误计数0，VDIN未重启、未补开钟，未再播放或重启设备。

D2恢复期缓冲缺口本轮已补足。当前没有已证实的恢复漏写或根因；下一步离线逐批审计正常初始、关闭首批、恢复批18/19，重点区分已有数值相同的PPS重刷、没有正常基准的HDR配置与未观测的直接写入。先明确缺失基准怎样从现有安全读取/软件路径取得，不能因剩余疑点变少就直接跳过整块模块或改寄存器。若再需设备重启或目视协助，先取得回复。
