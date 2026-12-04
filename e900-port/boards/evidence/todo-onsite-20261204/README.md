# 现场逐项TODO验收（2026-12-04）

用户已到设备旁并要求逐项验收。最新基准、原包目录和结果见session.json。当前同boot、HDMI HPD1、BT已连接、空余3.3GiB；仍含临时MTU模块，不能冒充新SYSTEM的蓝牙源码验收。

顺序：先安全蓝牙按键（OK/主页/菜单/媒体音量等依实物逐个），再遥控器普通待机重连、显示播放/屏保、原生IR默认、双网拔线接管、实卡/救援介质；整机冷启动和有线WOL最后做。冷启动会丢掉当前临时蓝牙模块，必须记录基准变化，不能把其后的原模块结果混进当前键测。需要看屏幕/按键/插拔/断电时逐项等用户明确回复。

无线WoWLAN候选和ATT正式源候选尚未部署，本轮不无条件勾选；没有实卡/救援介质时相应项记录待提供。电源键可能关机/休眠，暂不作为普通键盲测。

15分钟只读BT观察器已启动，不修改配对/连接参数。第1项OK：已提示用户遮IR，在不直接播放的菜单入口按一次确认，等待功能反馈和同窗HID报告。尚无新通过项，不复用上一轮返回键反馈冒充本轮全键通过。原始btsnoop含潜在密钥，仅在设备私有目录保存。

## 用户调整优先级：不做逐键体力验收

用户明确跳过逐键，认为不是卡点。已结束15分钟按键观察，未新增OK或其他键通过记录，也不反复要求用户验普通键。优先MTU源码/构建链和已配对重连，休眠/WOL另行安排。

## MTU已接入源码，未替换当前设备

canonical patch `patches/bluez/0001-opt-in-att-mtu23.patch`，候选重复实现已删除；decoder将其放入上游packages/network/bluez/patches。新增补丁仅失效bluez包，保持兼容内核/工具链，基础profile不选补丁。

镜像默认服务drop-in 30-e900-att-mtu.conf通过ExecStartPre运行e900-bt-att-policy.sh，读取coreelec-dt-id精确E900板型，写/run环境文件；默认仅此板开启E900_BT_ATT_MTU23=1，其他/未知板型关闭。/storage/.config/e900-bt-att-mtu23写0可关闭，1可开启（仍须板型匹配），无效配置关闭并报诊断。该策略当前作用于该板BlueZ进程的LE ATT，不依赖某一遥控器MAC，可能降低其他BLE设备的长属性吞吐，其他BLE设备仍需回归；返回键规则则另行精确限定型号。

固定BlueZ官方tag5.75解析到249216dce21f97d92144f0f72cc8b97f25203184，其gatt-helpers.c Git blob和SHA256与已使用发行源码逐字一致；fixtures已纳入构建前抓取与校验。实际exchange/response函数测试、精确板型和override矩阵、镜像接线与bluez-only失效、全部补丁顺序/installer重复保护、缓存回归均通过。CI提前运行check-bt-att-mtu.py，不等ARM完整构建末尾才检查。

在实际旧系统以独立oneshot验证ExecStartPre写文件→ExecStart读取EnvironmentFile，得到E900_BT_ATT_MTU23=1，临时检查unit已移除；未重启bluez，不将此作为新BlueZ代码部署通过。当前盒子继续加载2d626d临时模块，ARM新BlueZ编译、源实现替代改包后的配对/重连仍待验。

## 已配对重连原参数：失败点在MTU之前

用户明确方便，提前抓包后只断开目标遥控器，保留bond、不休眠盒子。手动Disconnect完成reason0x16。随后只发一次标准DBus Connect意图（BlueZ内部仍有多次自动controller尝试，不应把一次API调用写成单次HCI建链）。用户普通按方向键反馈无菜单反应、灯亮约2秒。

6次Create使用8/8/99/500，多数2秒取消/Complete02；65.575415一次status0后1.221ms立即Disconnect reason3e，features随后status02。收到type1定向和type0普通广播，不能简写成只在定向广播失败。未到加密/ATT，无理由归因MTU或HID映射。本轮manual断开与遥控器自然待机不同，自动待机重连另测。

下一对照保留当前新bond/MTU模块/默认GAP，仅缓存初次建链54/54/0/500，连接后不覆盖remote参数。基于前几轮可用的54/0初连与现原生8/99链路已可维持，区分初连合同与加密/ATT路径；不清密钥/重新Pair。脚本initial54-only.py派生标准MGMT试验，fresh socket自动恢复原8/8/99/500；去掉后续HCI2013覆盖，不能将它写成强制54/0稳定策略。私有记录interval54-latency0-1796316678，已确认ready并请用户普通按键。若仍只在建链前失败，不据此无限重做同一组或猜键表。

## 初连54/0保留bond：已到加密等待，主机主动中断

用户无反应/灯2秒，但协议实际向前：LE成功、Remote Features成功、LE Start Encryption接受，2.555秒后host HCI Disconnect，最后reason0x22。**没有Encryption Change/Auth Complete结果事件、没有ATT。**不能拿旧试验的0x06硬套本轮，不能继续称本轮未到加密。MGMT monitor没有在HCI断开前的用户空间Disconnect命令，候选为内核自动回收/安全超时，还缺直接调用证据。

盒子内对比最近一次成功配对SMP分发：遥控器发来的LTK/EDiv/Rand精确匹配host LongTermKey；host发出的则匹配Peripheral/SlaveLongTermKey。只导出布尔比较，密钥未导出。排除host缓存明显拿错这组分发字段，但没有空口证据证明peer长期保存和实际LL加密行为。缓存已自动恢复8/8/99/500，新bond保留。

下一不再变参数，提前扩大独立ftrace到hci_conn_timeout/hci_disconnect/hci_le_start_enc/l2cap_chan_timeout/smp_timeout及既有abort链。实际可用函数已查验，观察器启动耗时超过短轮询（不是无采集硬测），待ready存在才启动同初连54/0 trial。原包/trace目录1796316917，用户按键前已请求就绪；待确定是谁触发host断开。若未进入加密，本轮不覆盖目标，不据此作timeout根因结论。

## 同初连54/0再次尝试：旧bond加密和ATT恢复成功

本轮interval54-latency0-1796316947：LE成功12491.535538，hci_le_start_enc在12491.997973来自smp_ltk_encrypt；随后Encryption Change status0、MTU响应23，ATT26，remote更新8/99成功。没有重新Pair/清key，没有后续参数覆盖；缓存自动恢复8/8/99/500，检查时Connected=yes。**证明旧bond可以复用，不支持“遥控器一定丢了key”或“8/99一定不能维持”的绝对结论。**当前请用户确认菜单功能，尚未将此写成重复通过的重连修复。

扩展trace确有l2cap_chan_timeout12489.683179和hci_conn_timeout12489.683240，但都早于成功连接12491.535538；不能拿它们解释本轮成功连接被断开，也不能倒用作上一轮主动断开的直接证据。此次原故障未复现，错误路径调用原因仍待捕获。已保存trace，当前不主动断开成功连接。

用户后续确认“恢复了”：本轮同bond重连的加密/ATT/菜单端到端通过一次；原加密等待中止的间歇性故障及自动待机重复性仍未解决，未将54/0初连策略持久化。保留当前可用连接，下一现场项转双网接管。

## 有线拔线→无线接管通过（待插回验证）

先确认两接口carrier1、网关通信，独立无线SSH已建立，默认出口eth0/.11；用户拔网线后eth0 carrier0/wlan0 carrier1，所有eth0路由已移除，1.1.1.1路由查询转wlan0/.102。无线绑定网关3/3、SSH实际执行命令通过，Mac新建.102:22连接收到SSH banner，避免仅依赖旧TCP连接假象。只证明LAN和路由接管，不把route get当外网应用可达。

现已请用户插回网线，恢复eth0默认优先、两网通信仍待核对；完整往返验收后再勾总项。拔线阶段没有改MAC、IP或路由保护。

用户插回网线后01:02:23：两carrier均1，eth0恢复.11，默认出口eth0；有线/无线各网关3/3，两地址新TCP22都有SSH banner。实际有线→无线→有线完整往返通过，不修改路由/MAC/配置。该项不再待重复物理拔线；路由器界面列表仍可单独按MAC核对，不影响已证DHCP/通信结果。

## TF识别/读写通过，救援启动分开

用户插卡后新mmcblk1/typeSD、2025848832字节，实际4-bit high-speed49.8MHz，FAT与ext4救援分区正常挂载。两次16MiB O_DIRECT读取约1.09/1.06秒、SHA一致；ext4独立1MiB临时文件fsync约0.98秒，direct回读匹配，临时文件已删。未改引导/既有文件，日志无本次插卡/读写CRC或IO错误。此小样本不代替长测或UHS；速率约15MiB/s，仅描述本卡。

卡上RESCUE.txt标build295、eMMC访问禁用，payload为旧救援系统；不能把本次枚举读写当作新BL下救援启动成功。实际救援启动/外置优先级另测，会切换旧内核和蓝牙基准。当前/tmp/SSH的临时模块重启会丢，需要先保存才能安排冷启动，不悄然改变已验状态。

## eMMC冷启动准备及新boot，物理电源确认待补

用户回复yiqu，按已取TF处理，实际mmcblk1消失且无救援挂载。先保存原sprdbt和2d626d临时模块到/storage/.cache/e900-runtime-baseline-20261204并核对SHA，保存旧boot/挂载/错误基准、sync后调度正常poweroff。没有安装开机自动模块替换，不写BL/ENV。

随后SSH状态不一致，重建有线会话后发现新boot cc247f4f，运行约1分钟；旧run模块/临时服务消失。已询问用户是否确实断电上电，**尚未获得回答，不勾冷启动、也不直接认定自动重启**。新boot明确从eMMC运行，V3/controller3/chip2a、DDR8bit49.8MHz，原MPT17分区、failed units0；完整CRC计数和短读对照待物理确认后继续。TF未插回，当前无线/蓝牙已恢复SYSTEM原模块，不能用旧临时MTU的按键验收冒充新boot已可用。

用户明确“没有”断电：前boot转cc247f4f不是人工冷启，本项未通过。pstore原日志已留设备私有poweroff-previous-console.private，最后明确`reboot: Power down`；因此Linux确已执行关机分支、之后又回到运行，但仅凭pstore不能认定BL/唤醒源/watchdog具体是哪一个。该关机返回问题另记TODO，不再重复poweroff来假冒冷启。

改以正常systemctl halt安排停机（不走poweroff固件请求），待两接口SSH协议响应均超时后，已提示用户断电10秒再上电、网线/HDMI保留、TF/U盘不插。当前等待“已上电”及菜单反馈；下一核对新boot、eMMC DDR8/49.8、CRC/IO和短读，不能在用户反馈前勾选。

## 真正eMMC断电冷启动通过

用户按提示实际断电约10秒再上电，并确认菜单正常。新boot b5f8a45e-a265-4272-849d-5174fbce195c；无TF/U盘，从eMMC /flash和/storage启动，V3/controller3/chip2a、DDR52/8bit/1.8V、目标50MHz实际49.8。两次/dev/boot 32MiB O_DIRECT读约66.35/65.97MiB/s，均与部署前原摘要e81a0...一致；独立1MiB普通文件fsync/direct回读一致、临时文件删除，CRC/req-failed/EXT4-error/IO-error前后全0。没有写原始分区或探寄存器。

启动日志另有SDIO初始化resp_timeout，属于无线控制器，不纳入eMMC通过/失败归因；无线UHS仍单独待验。用户菜单反馈只证明本轮显示正常，不代替新boot蓝牙/播放验收。当前SYSTEM原BT模块，先前MTU临时模块已丢但完整保存在/storage/.cache/e900-runtime-baseline-20261204，未自动装回。

冷启总项可勾，本次只是一轮，长期稳定仍由后续使用观察；poweroff后自行返回运行仍独立未修。下一现场救援SD实际启动/取出回eMMC：已请用户重新插现有TF，先不重启。需核对原卡UUID/入口和实际挂载来源，不能只看插卡或有菜单宣布从SD启动。

## 救援启动按用户要求延期；当前SDR播放通过

用户明确“这个先不验了”，指救援卡启动：本轮延期，未插卡启动、未改引导，不把延期当失败。

当前b5f8a45e eMMC系统/storage/videos为空，已从本机现有已知素材复制H264/HEVC SDR各60秒到该目录，无覆盖旧文件。Kodi HTTP未开，不改远程访问设置，改用既有本地TCP9090接口，保存原音频状态后保持静音；因此本轮不包含声音验收。

用户依次确认H264首播正常流畅→实际Stop/同片Open重播正常流畅；HEVC首播正常流畅→实际Stop/同片Open重播正常流畅→最终Stop主菜单正常。RPC均实际回OK、播放器状态吻合。H264硬解ammvdec_h264-00、HEVC amvdec_h265，1280x720/30；H264首播及HEVC首播/重播的drop/frame error/hw error均0。最终播放器空，GUI Home10000且用户目视正常。H264重播没有独立保存decoder计数，不冒称该阶段计数已测。

只勾本轮720p SDR首播/Stop-replay/菜单恢复，不扩展成所有硬解格式/4K/HDR、自然EOF、音频或长稳通过。源RPC回执仍在设备/storage/.cache/e900-onsite-network。下一有线WOL/显示恢复已取得用户方便观察及断电恢复确认，默认HDMI策略N、HCI faultN、time_out0，准备单次mem、20秒Magic、45秒定时退出；尚未收到返回前不宣布通过。

## 当前旧电视：默认策略真实休眠后锁黑再现

用户确认可观察/断电恢复后，HDMI0061phy_first=N、0062preoff=N、faultN、timer0，以独立host接收READY/REQUEST后20秒发3个有线Magic，设备设置45秒定时退出。真实深睡19.280秒（boottime-monotonic差一致），相同boot恢复，eMMC DDR8/49.8复原，BT faultN、三radio通道恢复ret0，Kodi/ConnMan/BlueZ active，timer清0，双网各网关2/2/SSH恢复。RETURN UDP因瞬时ENETUNREACH未送达，从tmpfs通过SSH取回，不能把host缺返回当未唤醒。

SCPI suspend_reason读EPERM、CEC记录0，**本轮有线Magic发出与提前返回时间相符，45秒timer未到，但没有独立读出firmware reason10**。不把同一时间关联扩大成完全排除其它唤醒源。原始kmsg保存在设备私有/storage/.cache/e900-onsite-wol-20261204；去敏结果和可复现脚本见wol-default。

用户反馈旧电视黑屏。只读状态：HPD1/ready1/VIC16/AVMUTE0、Kodi Home10000无播放器。使能/配置不证明有效像素，不能据此宣称HDMI输出完整无故障。停止追加动作，按用户确认仅电视断电重启后菜单恢复，与已知旧电视接收端兼容现象一致。

下一单变量为已编译0062 gxlx2_suspend_phy_preoff=Y，0061仍N，直接真实mem/WOL而不触发manual legacy，避免sysfs_trigger sticky。实际开关已读回，guard/回调日志必须命中；旧电视正常参考由用户刚确认，20秒Magic/45秒退出、原视频模式均不改。新独立token/端口/目录/run/e900-onsite-wol-preoff，当前对照执行中，等待系统返回及用户画面，不能提前宣布修复。

## CI前置测试环境误报修正

云端E900_VDIN_CAPTURE=1/E900_SOURCE_TRACE=0下，check-bt-att-mtu.py访问baseline/identify/hdmi时继承decoder专用诊断设置，触发installer的正确拒绝。以相同环境本地复现相同RuntimeError后修复：仅跨profile比较用mock.patch.dict局部设两诊断0；另外覆盖VDIN-only/source-only/both，要求decoder保留BlueZ补丁、其他profile仍抛含decoder board profile的错误。生产selected_patches和运行补丁不改，不让CI通过而放松guard。

外部环境1/0、0/1、1/1下完整真实BlueZ函数/板型/镜像接线/缓存失效检查均通过；此前缺省检查已过，修复后再验缺省。该修正不改变固件二进制、不清工具链缓存；ARM构建和正式源码镜像硬件仍待验。重新构建需要包含新测试提交，不仅重跑仍指向旧提交的任务。

## 0062真实休眠对照单轮通过（用户已确认）

用户确认旧电视正常参考后，0062preoff=Y、0061phy_first=N读回；同mem/Magic时间流程，没有manual legacy。日志实际preoff before legacy handlers begin918.869280/done918.869286，内核真实睡19.349秒，eMMC reset0/DDR8/49.8恢复，BT faultN、timer0。用户明确回复“正常”，不需要本轮再次重启电视。结果见wol-preoff/summary.json。

默认N→旧电视黑屏；电视独立断电恢复后仅0062改Y→正常。这是同设备、同boot的有效单变量正控，支持挂起前关PHY的接收端兼容方向；**仅一次通过，不宣称PLL已证根因、所有电视已兼容或可稳定重复**。当前运行时Y，源码开关仍默认off，尚未添加自动启用策略。重复验收及正式默认范围另行安排，不在用户转查CI时继续休眠。

本轮主机host-events和原脚本已在本机，returned JSON/关键回调日志此前通过SSH实际读出；完整原始kmsg仍在设备/run/e900-onsite-wol-preoff。本次尝试复制至设备持久目录并下载，被自动审批的使用额度限制拦截，命令**未执行**，不是安全性拒绝。summary已明确使用实际工具输出转录，不能把它标成原始包已完整归档。后续恢复工具额度后应优先归档，重启前避免丢失原始文件。

## 用户要求旧电视修复默认启用

在0062=Y真实mem唤醒后菜单正常的基础上，用户明确要求启用。源码0062默认true已落实；原GXLX2/directHDMI/GXL三重guard与运行时关闭开关保留，0061仍off。测试从真实源码声明取得初始值，验证默认开启及显式关闭，不只在测试里手动写Y。旧文“默认仍off/等待启用决定”属于此前历史，当前以本条为准；连续复验/新默认镜像仍未验证。

用户重贴的CI日志仍包含旧第99行无mock隔离断言及旧PENDING文案，说明不是已修测试版本。修复提交0674d81a32已经存在；再次按云端VDIN1/source0运行完整测试通过。需要云端构建checkout包含该修复及后续默认启用提交，而不是仅rerun旧commit任务。无需改变VDIN/source选项，不为此丢弃兼容构建缓存。
