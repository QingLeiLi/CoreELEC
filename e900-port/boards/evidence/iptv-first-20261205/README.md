# IPTV首次播放：网络收流与DI故障分离

2026-12-05，bootb20a456f，系统20261204061256。用户将有线换光猫IPTV专口；eth0 DHCP192.168.1.5/24、网关192.168.1.1，Wi-Fi管理192.168.31.102。默认互联网查询走eth0，主机管理走wlan0；本轮未调整路由。

先绑定eth0/指定本机地址加入组播，AF_PACKET观察实际目标：CCTV1 239.3.1.129:8008，CCTV14 239.3.1.65:8132，卡酷239.3.1.189:8000，均5秒约5MB，实际源61.135.101.91/93。说明可直接收到这些频道，无需本轮额外认证；不是所有频道验收。列表参考qwerttvv/Beijing-IPTV的IPTV-Unicom-Multicast.m3u。

用户确认方便后Player.Open rtp://239.3.1.65:8132，音量0。用户反馈残缺绿屏闪过后黑屏。没有追加重播/重启/寄存器改变。首次日志读取被自动审批额度拒绝；用户要求再试后只读成功。

Kodi日志：H264 codec27，Amlogic硬解成功打开，音频MP2；显示切至1080p50，随后音频stalled/视频GetPicture约41秒未获帧。硬解sysfs1920x1080/25fps、frame count16/error0；计数不证明下游正常。内核DI持续wait1 timeout，DI_INTR_CTRL0x812c0000/60ms，AFBCD0_MISC_CTRL0。源码deinterlace.c di_pre_trigger_work确认此日志来自pre_de_busy等待完成超时，不能从AFBCD=0单独判断根因。

同频道同时只读旁路采样8秒，剥离RTP为TS；6687RTP包，无观测序号缺口、无重复/乱序、TS同步错误0、payload连续计数异常0，样本8800092字节。采样未保持额外join，依赖当时Kodi现有membership；此结论仅该8秒窗口，不能排除之前收流问题。

电脑FFmpeg9.0.2解码：H264 High yuv420p top first1920x1080/25fps/50fields，约8.7Mbps，MP2 stereo。截图实际为CCTV14台标/1080/50I测试图与正常中央画面，非绿块/全黑；8秒解出188帧。样本起始位于直播中途会缺PPS，尾部截断有单帧MB错误，不能写成完全无解码错误；中段正常像素与连续收流支持优先定位DI。原TS和截图仅本地保留../iptv-setup-20261205，不将广播片段加入源码仓库。

下一项：先读实际DI bypass开关及原值，设计仅临时旁路DI的单变量对照；用户确认方便后再停止/重播。成功可缩到DI，不能立刻宣布具体寄存器或永久关闭DI；失败继续对照同段本地播放/逐阶段观测。尚未执行旁路，未配完整M3U/EPG，IPTV业务尚未验收。
