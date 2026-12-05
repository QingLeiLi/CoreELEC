# 默认 DI 新构建仍黑：完成中断窗口

2026-12-06，同新boot c7decc5a，用户确认仍黑；未重启、未重播、未切旁路/IRQ触发类型/寄存器。仅把已构建的限流 e900_di_trace 短时开两次（4秒、8秒），finally均恢复N。

## 已观察

- DI运行策略已生效，但不是画面验收：actual2a/policy21/legacy1，bypass0。
- 首次后期窗口（uptime297秒）seq1/ready0/busy1/done0，timeout475→479。ARB=82000f0f、HOLD=801f001f、MTN=a0202015、CLK=fef60001、INTR=012c0003。相比旧版ARB0/HOLD0/MTN202015/CLK80000000，新写值符合legacy分支意图；不能据此宣称硬件已完全正确初始化。
- 后续8秒固定窗口uptime491.93→499.94，Player.GetItem均为CCTV17-高清，GIC78/LinuxIRQ42 pre_di计数11→11。日志反复submit/timeout，seq1、ready0、busy1、done0不变，INTR低两位始终3，无此窗口irq-entry日志。解码器仍16帧，硬件错误0，不能由这一采样推断整个直播无错误。
- 较早播放是CCTV-4欧洲高清，之后频道发生变化。不可把两频道/两窗口拼成一个首帧时间线。IRQ全boot计数非0（先见6，随后7/9/11），不是“IRQ从未触发”；当前窗口无增长才是可比观察。

## 白盒与边界

固定源码deinterlace.c注释明确DI_INTR_CTRL位0/1为NRWR/MTNWR硬件完成置位、写1清除；位16/17为相应mask、0启用。012c0003的低两位置位且两mask均0；这是寄存器状态，不证明当前重试帧完成或新鲜像素有效。

同源码de_irq在pre_de_busy=1且未屏蔽的相应完成位置位时会选flag=1，随后清中断、关闭pre MIF、busy=0、process_done=1并触发后续处理。故优先范围是完成状态→中断传递/handler→软件完成交接，而非先改HDMI或解码格式。尚未证明具体根因或可以安全替换的中断模式。

当前设备树DI interrupts为SPI46/上升沿、SPI6/上升沿，/proc显示Edge。原同树普通GXL兼容设备也使用相同46/6/edge声明；不能仅看Edge就认定设备树错或直接改电平。新策略intr_mode0与原G12路径3的硬件意义仍需资料/首帧证据，不以CPU编号反推寄存器字段。

## 下一项

当前日志是在故障后才启用，没有首帧IRQ/提交顺序。下一经用户允许，提前打开同一限流日志，再仅对同频道Stop→Play一次，采集首次submit、irq-entry中的busy/flag/mask及timeout顺序并关联播放项/boot/内核时间；不改任何DI策略或硬件寄存器。属于补齐首次时序观察，不是用重复黑屏证明新假设。若无法覆盖首次到达/收尾，先补观测，再选IRQ控制模式的单变量试验；不盲目继续全局legacy或旁路。


## 首帧补采已完成（用户确认方便后，唯一一次Stop→Play）

同boot、同CCTV17-高清（channelid1）；RPC Stop成功并确认无ActivePlayer，再Open同channelid。诊断在Stop之前开启，结束finally恢复N；没有改IRQ/DI策略/寄存器，没有第二次重播。目视结果仍待用户反馈，不用遥测替代。

- 791.664883：唯一irq-entry，seq0/ready0/busy0/done0，INTR=01fe0000，完成位0。
- 791.671485：首次submit，seq1/busy1/timeout0，INTR=012c0000，完成位仍0。
- 791.731356：首次timeout（约59.87ms后），seq1/ready0/busy1/done0，INTR=012c0003，低两位新置位。其后反复超时/重试，同状态不前进。
- 整组IRQ计数17→18，只增加上述提交前那一次；首次submit之后未记录到irq-entry。submit/timeout均成功捕获，不存在完全没抓到首帧的问题；记录是顺序采样，尚非完整硬件中断波形。

这比故障后快照更进一步：源码定义的完成位在首次提交后由0变3，而对应完成IRQ没有进入驱动观测点。下一白盒优先DI_INTR_CTRL输出控制、IRQ线/触发与投递；handler收尾不是首个已观察异常，HDMI/Canvas暂不扩查。高两位[intr_mode]的硬件意义尚无可信寄存器定义，不能把0/3或Edge/Level任意替换直接当修复。

原始result、完整压缩dmesg、筛选时序、DI和decoder状态保存在di-first-replay。现有故障态继续保留，等待用户目视结果；不自动重播或叠加新试验。

## 用户授权临时恢复观看

用户指出上次IPTV有画面，已核对旧记录：当时CCTV-1音画通过使用bypass_all1，收尾恢复0；本轮新默认0失败不能抹去旧旁路阳性。用户“继续”授权恢复旁路后，Stop确认停止、保存0、临时设1并读回，PVR打开channelid44/CCTV-1高清。两秒decoder28→128，drop/fra err/hw err均0。原始记录在盒子 `/storage/e900-validation-47465732933/di-bypass-recovery`。用户目视待反馈；当前保留临时旁路1、诊断N，未永久写入/未修复默认DI，不能自动叠加下一试验或恢复0打断观察。

### 用户确认

用户回复“正常”，确认本次新构建CCTV-1旁路画面正常；没有另外取得独立声音反馈，不扩大为音频/全部频道/默认DI通过。按临时恢复观看目的保留bypass_all1，不停止播放或恢复0。此为运行时参数，未加入源码或持久模块配置，重启默认仍为0。新旧构建均有旁路阳性；当前优先故障点仍为DI完成中断投递，非全局HDMI输出故障。
