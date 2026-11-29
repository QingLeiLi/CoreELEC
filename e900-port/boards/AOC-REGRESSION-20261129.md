# AOC整体链路计划（用户已暂停，当前仅WOL）

用户2026-11-29明确要求先使用当前AOC验证整体链路，原电视后续再兼容。本页为当前执行顺序；不因历史TODO继续切回原电视、强制8bit或追修电视兼容性。

## 固定基准

- USB build296，原Image296/SYSTEM296；单指令reset试验入口已撤销，原内核SHA7ee8022414597aee2036b67eec69acff40107eb6ce47e99631a9b6d2de78ac9b。
- AOC Q27P1B，1080p60/YUV444/8bit/SDR；CEC7f，菜单用户确认正常。原电视12bit失败是另一端点/格式组合，不能合并判断。
- Wi-Fi192.168.31.102，无网线。SDIO普通SD high-speed actual49.8MHz，非UHS。保留media-before-WCN临时顺序修复。
- boot393409f2已执行manual early_suspend_trigger，虽然读0，sysfs_trigger内部sticky=1；完整PM/休眠前必须重启，不能在此boot直接测完整mem。
- 不写eMMC/env，不自动配对BT、改SD/UHS、恢复电视兼容矩阵。

## 整体链路顺序与验收

1. 已完成只读基准：boot/cmdline/显示、网络、媒体设备、内存、视频片源。当前无vdec，Kodi active，可用内存约733MiB。实际图像以用户反馈为准。
2. SDR H.264：固定60秒片源首播，取真实vdec与丢帧/错误、CPU和内存；用户确认画面/流畅度。再经回复测试活跃Stop/replay，并确认菜单返回。与之前EOF重播区别记录。
3. SDR HEVC：同源60秒片源，按相同步骤，确认结束后OSD/菜单和无线仍可用；无需重跑Canvas已证部分的低层hook。
4. 音频/遥控基础确认（保持静音，只有用户明确允许才调整音量）、长片连续播放及停止，检查CPU、丢帧/错误/内存压力，避免用高开销像素观测当性能基准。
5. 接HDMI软重启：先确认用户方便，核对新boot、OSD完成、菜单、无线自动重连；这也清除手动legacy sticky标记。实际断电冷启动、HDMI热插拔需另等物理操作回复。
6. 完整mem休眠/恢复仅在新boot、正常画面及恢复条件明确后另轮实施；旧日志立即返回不能算WOL。当前无网线，不能验证有线WOL，Wi-Fi可SSH不等于支持WoWLAN；不把不可能的网络唤醒列作当前通过项。
7. TF基础识别/读写要等用户插卡确认；不自动覆盖救援卡。蓝牙配对按原用户要求仍标未验证，若用户重启此项才继续。
8. UHS、eMMC：现版缺0054/0053，不能在此盒子上将源码主机通过当实机通过。等新构建再独立做SDR25协商/只读eMMC；当前eMMC保持禁用。

每次播放/重启/挂起前先得到用户观察回复。黑屏立即停止，先保存结果，不叠加下一实验。不要求为已排除环节反复构建或全链抓像素；目前目标是AOC上的端到端可用性和稳定性验收。

## 暂缓：原电视兼容

已有事实：legacy链可复现接收端持续黑，其他盒子也黑，电视断电恢复；CEC-off仍黑，正常/黑35个寄存器终态相同；单项AVMUTE、PHY正常；跳过末尾reset仍黑。AOC同原内核legacy链一次通过。未来先区分原电视8/12bit及同线差异，再分析瞬态；现在不继续。完整证据见SUSPEND-ISOLATION-20261129.md。

## 当前进度

- [x] AOC菜单与legacy挂起/恢复一次正常（非整机休眠）。
- [x] 当前原内核/Wi-Fi普通高速/内存/片源只读基准。
- [ ] 本轮AOC H.264、HEVC活跃Stop/replay、性能/菜单返回。
- [ ] AOC软/冷启动、热插拔与完整mem挂起。

后续逐项补结果，不继承原电视的画面反馈替代AOC本轮。

## 用户最新收窄范围：仅WOL

用户明确“只测wol就行”，上述播放/性能/其它整体回归全部暂停，不继续安排。当前无网线，已配置的有线WOL需用户接回网线后才能实测；Wi-Fi只作为管理通道，不当作WoWLAN已支持。等用户接线再核对eth0 link/MAC/WOL开关。当前manual legacy sticky仍需正常重启清除后才可进行完整mem，重启/休眠需要观察时先等用户回复。新0055尚未部署，若再次立即返回，在Magic Packet前退出则记无效唤醒试验，不重复认作WOL通过。

## Wi-Fi唤醒能力纠正

现场iw phy显示WoWLAN支持disconnect、magic packet、anything；iw phy phy0 wowlan show当前disabled。wlan0 MAC48:7e:48:12:8e:eb，设备为platform/unisoc_wifi，device/power无wakeup属性。驱动能力声明存在，因此“必须接网线才可验证网络唤醒”过于绝对；可另测WoWLAN，但SDIO/固件供电和平台唤醒中断链路尚未证明，不能按iw声明直接算可用。当前仅只读核查，未开启WoWLAN或休眠。
