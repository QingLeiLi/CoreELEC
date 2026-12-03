# E900V21C 当前待办

更新：2026-12-03。执行入口仍为[当前结果台账](VD1-VPP-CONVERGENCE.md)。以下最新状态覆盖后面的历史待办；历史构建号、授权范围和未勾选项不代表当前实机状态。需要用户物理协助时先等回复。

## 最新验证清单（2026-12-03 15:45后）

实际eMMC f718/run47032240374，boot84d46e6f。用户要求检查所有可独立验证项；本轮不重启、不挂起、不操作BL/ENV/块设备写、不调频率/相位。详细原始证据：[TODO验证记录](evidence/todo-verification-20261203/README.md)。

- [x] 新image软启动、Kodi active/Home；中文11.0.105 enabled，PSCI实际10000；镜像已部署，不能沿用下文“未构建”。
- [x] 有线DHCP抓包：router192.168.31.1向02:c9:28:d4:bc:8f ACK `.11`/43200秒；接口绑定ping3/3、路由器HTTP200。前次ping0/2原因未捕获，不宣布永久修复。列表显示待用户核对：DHCP名称为MiWiFi-RB06-srv，与系统名CoreELEC不同，优先按MAC查询。
- [x] 双网ARP代答：实机发现Wi-Fi替.11、eth0替.102回答。arp_ignore=1对照抑制，.102方向A/B/A复现；最终正确网卡应答正控均2/2、跨卡代答均0，双网ping均2/2。运行持久化与源码已同步；新image重启/路由器UI尚未验，不扩大为所有联网异常已修。
- [x] 无线普通联网/扫描：3.668秒scan完成，前后wlan0绑定网关2/2。短暂有线重连期间Wi-Fi管理保持。
- [x] 蓝牙基础发现开启/自动结束，单节点收发计数增长、错误0/fault N；未清bond或修改连接参数。
- [x] hwdb实际bin匹配构建manifest，真实systemd-hwdb查询通过、启动跳过重建。
- [x] 自动时间同步TimeserverSynced=true/TimeUpdates=auto；Kodi正式入口持久化上海时区。
- [x] 原生IR缺陷复现：旧SYSTEM选表含SSH转录/CR，真实ir-keytable退出64；清理后从SYSTEM键表加载37项，逐项匹配，用户副本已恢复。源码/镜像复制检查已修；运行SYSTEM尚需下次image重组，本机保留原覆盖兜底。
- [x] **eMMC频率相关CRC已有效对照**：同boot50/25/25/50MHz各读32MiB，新CRC为1/0/0/2；B和返回A都从RX1开始，仅分频变化。额外25MHz/RX3读32MiB+1MiB文件fsync/O_DIRECT回读通过，错误不增。当前运行临时25MHz；此前板级唯一宏及全部内部/AML派生改25MHz（现被下述原厂组合取代），预编DTB/父子漏同步负例、源码顺序/缓存检查通过。[证据与代价](evidence/emmc-frequency-20261203/README.md)。
- [x] **原机旧备份DTS/内核及寿命核对**：从指定旧整盘重取P2911G DTB并dtc反编译；原机日志实证50MHz/8-bit DDR。原kernel反汇编证明CPU0x26/0x2a显式ctrl_ver3、真实V3寄存器布局（always_on bit28/core3），当前CE GXL绑定却用旧布局bit24/core2。寿命A/B01、预警01，无寿命耗尽证据。[来源与差异](evidence/factory-mmc-20261203/README.md)。
- [x] **eMMC原厂组合源码对齐**：按用户最新要求，V3+50MHz+8-bit DDR一起实现，专用GXLX2 match只作用于eMMC；板级唯一参数及内部/AML派生不再静默转4-bit SDR。真实V3初始化函数/恢复边界/候选DTB主机检查通过，尚非硬件通过。[实现与下一步](EMMC-FACTORY-ALIGNMENT-20261203.md)。
- [x] **WoWLAN重新核查配置层**：同84d46e6f Wi-Fi通信/HCI正常，iw magic-packet由disabled开启并读回，临时设置已保留；WCN启动配置仍0x8c7931，Wi-Fi host-wake bit15=0。未休眠/发包/重启，不算无线唤醒通过。
- [x] **WoWLAN单轮重验已完成，未通过**：用户明确授权无人值守先试。仅一次mem/无线MAC5包，真实睡49.538秒，固定exit_reg原因7=timer；无无线包唤醒。恢复IRQ type重放成功、BT ACK完整/Wi-Fi网关3/3，端到端恢复本轮通过。eMMC新增2次CRC，PM将临时25重置50，已恢复25；timer0/tracernop。UDP恢复日志未送达，但同boot SSH取回完整trace/dmesg，0丢失。[实测与新白盒](evidence/wowlan-recheck-20261203/README.md)。
- [x] **WoWLAN两端离线候选已实现**：wireless0007仅本板/GXLX2 opt-in CP host-wake默认off，过滤命令errno可观测；实验BL追加GPIOX7/IRQ9/slot2，真实reason5原厂退出，清pending/恢复vector。真实Thumb GPIO/IRQ/poll/cleanup、原有线回归、receiver全0x2600/task保留与封装回读通过；未部署。[源码/产物/限制](WOWLAN-ADAPTATION-20261203.md)。
- [x] **WoWLAN本地加强测试/清理修复**：发现并修复新channel1的触发类型/滤波未还原，独占状态区c9f0..ca00保存、只恢复bits1/17与filter4..7。非零初态同机9轮、unmask新事件保留、Wi-Fi/ETH同时事件及无事件fallback、BL31真实sender/receiver/task区域/封装回读通过；默认wired载荷hash不变。未连接/修改盒子，本机无ARM工具链/Docker，物理验证仍待。[详情](WOWLAN-ADAPTATION-20261203.md#本地加强测试与清理缺陷修复)。
- [ ] **WoWLAN配套构建及硬件验收**：ARM无线模块→off基准→可恢复时配对实验BL和CP opt-in→实际过滤返回/CP输出→单次mem无线Magic/reason5→无包不自动醒/恢复通信；当前不能宣布修复。无人值守不写新BL，旧系统保持在线。
- [x] **免完整构建临时验证可行性**：SSH只读确认现有4.9.269内核含`meson_mmc_clk_init_v3`、`meson_mmc_set_ios_v3`、`meson_mmc_irq_thread_v3`及`mmc_data_gxlx`。当前仅eMMC块设备，/flash与/storage均在内部盘，尚无USB/SD救援介质；未修改配置或重启。
- [ ] **优先临时验证原厂组合，等待插回救援U盘**：先核对现有GXLX match与新GXLX2描述的可达驱动分支差异，准备独立临时DTB使用现有GXLX V3绑定、50MHz/8-bit DDR；保留原启动入口，从外置系统启动、只读启用eMMC并核实真实模式，再做固定区域读取/CRC对照。不能在线解绑承载根盘的控制器。临时DTB尚未制作或部署；旧内核不含0063新增日志，需沿用已有日志/安全读取。临时通过也不替代新GXLX2绑定、日志及完整镜像的正式验收。
- [x] **云构建47076789435/61df产物已准备**：真实Image含V3驱动、构建DTB板检查通过，配套约198MiB暂存/storage/e900-validation-47076789435/new，生成外置只读probe DTB/脚本。此版不含后续WoWLAN0007；未改flash/ENV/BL、未新内核启动。[状态](evidence/firmware-47076789435-20261203/README.md)。
- [x] **47076789435内部软启及V3短测通过**：用户明确授权不等USB直接升级/重启。新ab350b4b，controller3/chip2a，实际8bit DDR52/1.8V/49.8MHz；两次32MiB O_DIRECT摘要正确约66MiB/s，1MiB fsync/direct回读正确，CRC/IO全0。Kodi/BT/ConnMan active，双接口网关2/2，BTfaultN。BL/MPT/ENV不写、USB优先不变。当前原厂组合保留，不继续调相位。[实测与回退](evidence/firmware-47076789435-20261203/README.md#已实际部署软重启并验证)。
- [x] **V3/DDR真实休眠恢复通过一轮**：ab350b4b仅一次mem，实际睡18.965秒、reason10有线PHY唤醒，reset ret0且恢复8bit DDR52/1.8V/49.8MHz；CRC/IO全0。恢复后2×32MiB直接读摘要正确约64MiB/s，1MiB fsync/direct回读正确；双网网关各2/2、BTfaultN、服务active、timer0/tracernop。恢复UDP曾ENETUNREACH，但同bootSSH完整取证、trace0丢失。[实测](evidence/emmc-v3-resume-20261203/README.md)。
- [ ] **原厂组合剩余验收**：断电冷启动和长期观察；不再为已通过软启/单轮恢复盲调参数。HPD0，画面/遥控/播放仍待用户现场。此版不含新WoWLAN0007。
- [x] **新原厂组合镜像首轮验收**：47076789435已实际内部启动和短读写通过，替代原“等待构建/部署”；后续冷启动/PM见上项。旧f718/临时25MHz已不是当前系统。
- [x] **DNS范围已复核，纠正整体故障判断**：此前仅example.com查询超时。盒子其他10域名/双网双服务器40次UDP均NOERROR；系统getaddrinfo4/4通过，Kodi镜像TLS→HTTP302。没有修改DNS或固件。[完整对照](evidence/dns-scope-20261203/README.md)。
- [ ] **特定域名/外站仍异常**：example.com UDP在Mac/盒子超时，而223.5.5.5 TCP正常；TMDB有DNS响应但盒子/Mac HTTPS失败，不能宣称刮削可用或直接断言DNS污染。保留原配置，按具体失败服务排查。
- [ ] 原生IR永久镜像：下次仅重组image纳入干净rc_maps，保留工具链/内核；再验无用户覆盖开机加载。当前头less原生文件加载验证不等于用户真实按键。
- [ ] HDMI/SDR首播重播、中文实际页面：当前HPD0，等接HDMI及用户明确方便。
- [ ] BLE遥控实际连接/输入及多节点RX批次：需用户唤醒/配对，基础发现不代替HID验收。
- [ ] TF/SD/UHS与救援启动：当前无外置卡/盘，需介质及恢复协助。
- [ ] 新无线IRQ恢复、旧电视PHY恢复与真实WOL：新源码已部署，但本轮不挂起；先满足存储/网络基线且用户可恢复现场后再测。
- [ ] ROM/BL上电计时、Windows完整AML线刷及第二机验收仍待，不能由本轮headless验证替代。

下面保留上午及更早原始台账，**不作为当前版本/待构建状态**。

**12月3日10:24历史核对**：当前boot为`5d710320-4f74-47bc-80e5-2904df1b1b95`，实际eMMC685，Kodi/BT/ConnMan active，联通遥控paired但未连接；HDMI HPD=0。BT新RX修复/统计和中文源码尚未部署。完整功能状态、未验收项与文件保留位置统一见[当前状态与整理索引](../device-guides/E900V21C-GXLX2/00-当前状态与整理索引-20261203.md)。下面423及USB295/297条目是较早记录，不应再作为当前现场。

## 上午原始问题台账（历史，由下面新增的最新验证清单覆盖）

当前运行：eMMC上的68570169构建；冷启动boot `42370926-fbbc-4651-9785-0eb11f0e4551`。没有部署新无线0004/0005。本轮只记录状态，不新增测试、休眠、重启或刷写。

| 问题 | 已确定的事实 | 已做处理 | 下一步及验收边界 |
| --- | --- | --- | --- |
| **Wi-Fi / 蓝牙唤醒后失效** | BT fd09缺ACK→隔离，随后WiFi POWER_SAVE超时；恢复发送到SDIO写函数，其后缺IRQ/RX。正常GPIO IRQ触发位0、故障10001，同通道从高电平变下降沿 | wireless0004处理BT假成功/故障冻结；0005恢复IRQ原请求类型，已入decoder构建，提交 `d9594c36a6`；主机/补丁/缓存检查通过 | **待构建和部署**，先核对恢复触发位、物理SDIO返回/IRQ/RX/ACK，再验WiFi关联与实际通信、BT控制/配对；不能把候选当已修好。[证据](evidence/wcn-irq-polarity-20261203/README.md) |
| **eMMC读时序不稳定** | 冷启动有CMD18/-84 CRC重试、rx_phase0→1；唤醒后也有CRC，可恶化为大量读取失败并卡住Kodi停止/软重启 | 已归档日志，当前50MHz目标/实际49.8MHz、4bit；**未修改持久存储配置** | 当前O_DIRECT固定区域32MiB重复摘要一致、无新CRC；实际RXphase1（冷启0失败重试到1）。白盒发现卡resume忽略hw_reset返回，尚未证其为CRC根因。0060已入构建：检查复位错误并记录边界/首错配置，主机检查通过。稳定phase1下50/25MHz各32MiB无新错、已恢复50MHz，未证降频修复；下一新构建真实PM日志定位；对照冷启动及恢复后只读一致性/错误计数。尚未证明芯片物理损坏，不能限定为只在resume发生。[冷启动与失败现场](evidence/wcn-irq-polarity-20261203/README.md) |
| **旧电视恢复后锁黑** | 盒子仍运行，单独断电重启电视可恢复；用户12-03重新要求兼容，8bit对照仍失败 | 与WOL/射频问题分开；未新改HDMI寄存器 | 本地原生PHY预关闭后legacy恢复一次正常（用户确认），无预关闭8bit仍黑；当前菜单正常。预关闭早于整个handler/AVMUTE，非仅PLL因果；0061时点不同仍未验；0062已新增整个legacy组前的独立开关，默认off，主机实际调度检查通过、待decoder+image构建/连续恢复及真实WOL。[验收计划](HDMI-PHY-PREOFF-20261203.md)。manual sticky须重启盒子后才能完整PM。[当前现场](evidence/idle-black-20261202/README.md) |
| **失效无线路由拖累有线ping/SSH** | 同boot A/B/A：失链wlan0直连路由抢有线回包；开保护恢复、关保护再次失败；MAC不变，无MAC冲突证据 | eth0/wlan0 `ignore_routes_with_linkdown=1`，已持久化并入镜像；`ec7ef172b7` / `706d292450` | **一轮真实WOL已通过有线ping3/3+实际SSH**，无线失链但路由dead不再劫持回包。反向有线断线→无线接管仍未实测；不等于修了射频。[A/B/A](evidence/route-order-20261203/README.md) |
| **原厂红外映射未进入SYSTEM** | 源码早有备份提取B3键表，但独立云构建只带上游通用表；运行SYSTEM缺文件 | 原厂37键临时用户覆盖已由用户确认全部正常；`29db47cf41`补镜像overlay及加载规则，真实复制测试通过 | **新SYSTEM待构建验收**：检查原生文件/选表，撤销字节一致的用户覆盖后验默认路径。新机器不应手工导入。[根因及证据](evidence/network-ir-20261203/README.md) |

- [x] 一轮真实mem睡18.982秒，Magic提前唤醒，有线ping/SSH和用户反馈菜单/IR正常；证据提交 `564b2ce0e4`。[验收范围](evidence/wol-ram-retry-20261203/README.md)
- [ ] 新无线IRQ恢复补丁的ARM构建与真实PM验证。
- [ ] eMMC采样/时序问题定位并修复；在其稳定前不宣布完整内部系统可交付。
- [ ] WiFi/BT恢复、真实传输和BT配对/控制验收；普通冷启动工作不等于休眠恢复正常。
- [ ] 新SYSTEM原生键表、双接口保护的无手工覆盖验收。

- [ ] 新启动分段计时验收：decoder+image须包含新initrd和Kodi补丁，核对同boot JSON/同pid GUI交换并对齐电视录像；前Linux BL阶段尚缺安全计时导出，不把WOL钩子当冷启动覆盖。[实现说明](BOOT-TIMING-20261203.md)。
- [ ] 启动链：先验证U-Boot 1080p50→CE1080p60模式统一，计时冷启动检测/外部扫描；保留救援优先和OSD兜底，详见[最新只读检查](BOOT-CHAIN-20261203.md)。

## 历史任务记录（以下保留原日期，以上表为准）

## 1. 下一份完整镜像：构建与部署

- [ ] 使用包含Linux0053及本次AML探测修正的源码构建：**decoder + image，VDIN capture勾选，source_trace不勾**。已经开始的旧任务不含后续提交，不必为此取消。
- [ ] 云端确认hwdb实际生成/查询测试及ARM完整构建通过。主机检查通过不能替代这两项。
- [ ] 产物完成后，保留build294可回退入口，确认U盘空间，配套部署内核、initrd、SYSTEM及新DTB；不写eMMC。
- [ ] 需要观察启动时先等用户确认，再重启；本次未自动安排实机操作。

本轮相关源码已提交：

| 提交 | 内容 | 当前验证状态 |
|---|---|---|
| `6cfd9267ed` | SYSTEM内置OSD开机补偿 | build294运行时服务及build295内置版已运行；295首轮菜单用户确认正常 |
| `57e63a7f17` | 可恢复的跳过网络等待 | 现机同配置运行，新镜像待验 |
| `e83b70224c` | 打包时预生成hwdb | 主机保护检查、盒子/tmp原生生成/读取/条件通过；Ubuntu工具及新镜像待验 |
| `7ef5d316a3` | Linux0048早期OSD重放及超时日志 | 45项主机检查通过，ARM与实机待验 |
| `4e672cb09e` | WOL自动启用、Linux0049内置PHY休眠保电 | 294时wol=g/服务启用；新DT及实际唤醒待验，未在295复核当前开关 |
| `ce1a98a660` | Linux0050：已测50MHz普通SD高速＋主动加载UWE | 相同参数运行时已测通；新镜像自动加载/跨重启重连待验 |
| `ec43704cad` | Linux0051：限制调谐边界、失败恢复及日志 | 主机检查通过；被0052继续改进，ARM/实机待验 |
| `789e9fd5f8` | Linux0052：通过窗口选点＋40次真实调谐确认 | 46项主机检查通过，尚未ARM构建/实测UHS；正常默认不启UHS |

无线驱动接入、TF启用、全legacy显示、HEVC DMC bit8修复及关闭态诊断减负也已入源码；现机为build295（run46154210925/源码57e63a7f17），已部署无线；未包含后来hwdb、OSD0048、WOL0049、无线0050～0052。当前DT是295运行时派生的50MHz非UHS对照。

## 2. 新镜像首轮验收：先启动和显示

- [ ] **OSD**：核对同boot总线就绪后重放日志/status、OSD独立完成计数；SYSTEM补偿应already-completing且零写。确认菜单自行正常出现。[详细判据](OSD-EARLY-REARM-20261128.md)
- [ ] **超时与启动速度**：对比platform_init约1秒停顿是否减少、e900-osd-wait日志、systemd关键链；记录实际菜单可见时间，不以kodi.target代替画面。[基准](BOOT-CHAIN-20261128.md)
- [ ] **hwdb**：确认SYSTEM预生成库和manifest存在、无用户规则时重建服务跳过；用户*.hwdb仍触发重建，默认README不触发。[说明](HWDB-PREBUILD-20261128.md)
- [ ] **基础回归**：IR按键、TF识别/读写、有线网络、NTP/上海时区、屏保保留，确认没有新回归。
- [ ] **播放**：依次验SDR H.264/HEVC首播、EOF、Stop/replay、菜单返回；特别核对HEVC结束后DMC bit8及OSD完成持续推进。逐轮等待用户反馈，不连续盲播。
- [ ] 菜单和播放稳定后，再单独验断电启动、无HDMI启动/热插拔，不把一次软重启成功写成全部场景通过。

## 3. 无线与蓝牙遥控器

最新实机：build295、boot `b32af6c0-62cb-45d9-b4af-5b3e4b01595f`，临时50MHz非UHS DT。稳定默认已落地，新UHS算法和离线测试工具已提交；现机不再自动改动。[完整UHS状态](UHS-SDIO-20261129.md)。

- [x] 三个UWE模块、SDIO枚举、WCN固件ready、wlan0、ttyBT0和hci0已在295验证。[部署/原始记录](BUILD295-WIRELESS-20261129.md)
- [x] Wi-Fi扫描、5GHz关联、DHCP地址192.168.31.102、绑定wlan0的网关/外网通信；16MiB局域网下载约74.4Mbps，错误计数0。有线保留。
- [x] 可用参数和主动加载已入源码：0050及modules-load.d。现机仍是手动modprobe后连接，不能算新镜像自动加载通过。
- [x] UHS调谐本身已修源码：0052不再移动DAT1追求失败边界，保留原delay、选择通过窗口中点、最终40/40调谐数据匹配才接受；失败复用0051恢复配置。主机注入验证命令错误/数据损坏均拒绝。
- [ ] 构建含0050/0051/0052的完整镜像，先验普通模式自动加载、已存Wi-Fi重连、IR/菜单/TF基础回归。
- [ ] UHS实机：保持可回退基准，先SDR25@50隔离UHS协商，再SDR50、SDR104逐档时钟。使用`make-sdio-uhs-trial.py`生成独立DTB，核对实际模式/频率/窗口/最终40次确认和真实联网；不要用旧295内核重跑200MHz死循环。[试验矩阵](UHS-SDIO-20261129.md)
- [ ] 2.4GHz实际连接、上传/长期吞吐、断线重连、休眠恢复与Wi-Fi/BT共存；当前仅5GHz基本通信，不能扩大验收。
- [ ] **蓝牙功能未验证**：控制器已识别；配对、遥控按键、重连及多盒子记忆能力均未验证，按用户要求暂停。
- [ ] 面向其它机器复用前确认Wi-Fi/BT地址唯一稳定、板级复位/时钟、校准与天线配置；现MAC读回不等于出厂唯一性证明。

## 4. 仍未解决的显示问题与性能

- [ ] **电视四周裁切/缩放**（2026-11-29）：用户观察四边遮挡。只读检查：HDMI=1080p60hz，fb0可见1920×1080（虚拟1920×3240为多缓冲高度），Kodi实时skinzoom=0，guisettings无resolutions校准，fb0 scale/free_scale均0。EDID为KOA/TV_MONITOR，不能据此确认具体电视型号。当前未发现Kodi主动放大配置；优先对照电视过扫描/点对点设置，再决定是否需Kodi视频校准。尚未对照电视菜单或实际输出像素，不能宣称已排除驱动；未修改显示设置。参考：[Kodi显示与校准说明](https://kodi.wiki/view/Settings/System/Display)。

- [ ] **HDR10/HLG偏灰**：全legacy路径已入源码，但颜色未验收；以固定片源、色彩配置和同会话证据继续查矩阵/LUT/范围/tone mapping，不恢复已被证伪的试法。[基准与边界](ALL-OUTPUT-LEGACY-BASELINE-20261128.md)
- [ ] 稳定播放后，在采集关闭时测CPU、帧丢失、内存和I/O；再决定是否关闭VDIN做精简镜像。编译启用采集能力不等于正在抓帧。
- [ ] U-Boot阶段尚无可靠耗时：确认当前环境及可用计时命令，再量USB扫描/内核读取；不按Android logo显示时长猜测、不直接更换bootloader。

## 5. SD救援与eMMC迁移前置（2026-11-29新增）

- [x] 用现机build295制作1536MiB独立UUID的SD救援镜像，原SD文件已备份到USB；随后经用户同意已写实体卡并全量读回通过。[方案及状态](SD-RESCUE-20261129.md)
- [x] 用户同意覆盖旧SD，1536MiB写入及刷新缓存后全量SHA256读回一致；分区UUID符合预期，未重启。
- [x] SD独立引导及两个分区来源已确认（boot d6222caf）；首次因制作时冗余Kodi依赖停logo，已持久移除并经用户同意启动Kodi，active，用户确认菜单正常。
- [ ] SD/USB同插验证优先级；当前SD扫描优先级未验。USB原始救援img仍含旧依赖，复用前需修正/重生成。
- [ ] SD独立引导通过后启用eMMC，先只读确认分区并备份；本次救援首版仍禁用eMMC。
- [ ] eMMC迁移独立实施；保留厂商bootloader和SD/USB救援入口，尚未写入。

## AML烧录包制作（已授权制作，未授权烧录）

- [x] 已知可启动安卓底包解包；实际AML打包/检查/再解包，10个组件一致；待整合CE build295 payload及工具已准备。[制作说明](AML-BURN-PACKAGE.md)
- [x] Linux0053只读原始eMMC探测入口和离线专用DTB；47项workflow主机检查通过，尚未ARM构建、未部署，默认eMMC仍关闭。
- [ ] 构建包含0053的decoder/image配套产物，再另经用户准备好后启用专用探测入口；命令行必须带e900_emmc_probe_ro=1，不能将探测DTB配旧内核。
- [ ] 只读备份现机MPT/env/bootloader、确定内部加载和设备密钥保留策略；然后生成/验收最终CE AML。当前没有可烧录CE成品，不使用Android往返镜像充当。

## 6. 暂缓，不自动恢复执行

- **WOL实测**：此前取消，2026-11-29用户已重新授权本轮验证；按[扩展回归计划](BUILD296-EXTENDED-REGRESSION-20261129.md)先测mem休眠，尚未开始。历史基准：wol=g且自动启用已安装；新DT带PHY保电后，用户在设备旁并确认可恢复时，先测休眠唤醒/USB根恢复，再另查关机PHY remove和BL301。不能承诺关机可唤醒。[记录](WOL-20261128.md)
- **IR慢半拍**：按用户要求暂停，无效dirty-region配置已撤销。[记录](REMOTE-LATENCY-20261128.md)
- **写eMMC、替换U-Boot**：尚未实施，当前继续USB启动；系统回归完成后再独立评估，不纳入本次部署。
- **IPTV默认播放**：尚未配置；如继续此项，先确认可用播放源和北京联通网络条件，再配置PVR/开机入口。

当前盒子：build295＋临时50MHz非UHS DT，手动加载后Wi-Fi已连接，eth0保留；镜像OSD补偿执行成功，屏保dim、上海时区及NTP曾在旧会话配置，未把未重查的项当作本次实时读回。WOL仍暂缓实测；新源码尚未部署。菜单/重启/实验的历史与当前区别见结果台账。

SD救援系统的制作、版本更新、私有归档和回退操作统一见[操作手册](SD-RESCUE-GUIDE.md)。

## 当前优先：用户已完成的旧版构建回归

run46177203143/1e236f28ce已部署USB为build296，SD保留；尚未启动新镜像，等用户方便后安全关机、取SD再上电。先验启动/OSD/hwdb/无线普通模式，再逐轮SDR播放，不混UHS、蓝牙配对或0053/eMMC探测。见[本轮计划](BUILD296-REGRESSION-20261129.md)。

### build296回归结果与下一项

- [x] USB新版本、HDMI接入后菜单确认；hwdb预生成跳过重建、Wi-Fi自动加载/5GHz重连/无线网关通信。HDMI开机实际断开，不能当作全程有HDMI冷启动验收。
- [ ] **视频回归失败，根因已确认**：wcnlog抢占amstream固定主设备号255。动态设备号源码修正已写、未编译部署；下轮先确认amstream节点/major255和无线共存，再首播/重播/HEVC SDR。[详细证据](WCNLOG-AMSTREAM-MAJOR-20261129.md)
- [ ] 其余TF热插、HDR颜色、BT配对、UHS、WOL唤醒及eMMC仍未因本轮扩大验收。

### 临时修复实机更新

- [x] 用户允许重启后先加载stream_input保住255，WCN动态498，节点和无线同时恢复。临时文件及回退清单见冲突文档。
- [x] 新boot680fd2d2 H.264首播实际硬解恢复（328帧/错误0），用户确认流畅。
- [x] 经允许EOF重播，第二次硬解393帧/错误0，用户确认流畅。
- [ ] 活跃Stop对照和HEVC未做；源码动态major补丁仍需构建验收，通过后撤销临时加载顺序覆盖。

当前执行HEVC/HDMI全程启动，随后UHS、WOL，eMMC等0053新构建后只读探测。见[扩展回归计划](BUILD296-EXTENDED-REGRESSION-20261129.md)。

### 最新休眠隔离（2026-11-29）

legacy-only足以复现电视接收端黑屏；CEC关闭仍黑、正常/黑35寄存器最终相同，单独AVMUTE及PHY均正常。新增默认关闭Linux0056仅隔离恢复末尾reset，尚未ARM构建/部署。下一轮配套decoder+image后先默认菜单，再按[配对计划](SUSPEND-ISOLATION-20261129.md)验证；不继续盲测WOL、无eMMC写。0054 UHS低档修正、0055 CPU休眠返回诊断也尚未实机。
