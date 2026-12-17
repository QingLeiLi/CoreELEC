# 从SoC上电到Kodi画面：阶段与耗时观测

2026-12-03。新增源码能力，当前运行685尚未包含，未重启/刷写盒子。主机验证不替代ARM构建、实际启动及电视画面验收。

## 完整拓扑

主CPU冷启动：

```
上电/复位
  → SoC BootROM（启动介质选择/加载）
  → BL2/DDR训练与后续镜像加载
  → BL31安全运行时初始化/交接
  → BL33/U-Boot
      → preboot：init_display安卓图、升级/冷启动烧录检测、IR检测
      → SD/USB救援扫描
      → eMMC读取Image、initrd、DTB
      → booti（准备DT/缓存/MMU并跳入内核）
  → Linux早期入口、内存/中断/驱动与显示初始化
  → /init特殊文件系统挂载
  → platform_init：HDMI模式、fb几何/缩放/图层开关
  → 模块加载、fsck、FLASH/SYSTEM/STORAGE挂载
  → load_splash（CoreELEC图提交）
  → switch_root/systemd
  → 模块/网络等依赖、OSD健康检查/必要恢复
  → Kodi启动、GUI渲染、EGL缓冲交换
  → GPU/OSD/RDMA/VPP/HDMI扫描输出
  → 电视接收锁定、面板实际显示
```

BL30/SCP是并行的辅助控制器分支，不能机械串成“BL30耗时+BL301耗时+BL31耗时+BL33耗时”的总和。BL301的装载与电源回调属于该控制支路，现有移植钩子在WOL源配置、IRQ23、轮询和清理路径。源码及打包能力在firmware/wol与prepare-wol-firmware.py；保留厂商BL2/BL31/BL33及BL30 reset vector。**已改过BL30/BL301不代表冷启动主链所有阶段已有计时。** 本轮未改这组固件，也未新增未经校准的跨CPU共享内存/计时寄存器。

## 已接入的观测

| 区间/事件 | 数据来源 | 时间与含义 |
| --- | --- | --- |
| BootROM/BL2/DDR/BL31/BL33 | 当前仍缺阶段时间戳 | 不能从Linux uptime或安卓标推算；报告保留缺项/null |
| Linux首条printk、init memory释放 | 已有kmsg原生事件 | printk时钟；首条日志不等于SoC上电时刻 |
| 固定媒体初始化、OSD rearm提交 | 已有有界内核日志 | 不新增高频硬件读；提交不等于像素完成 |
| HDMI检测模式、硬件配置入口 | 已有原生日志 | 可见VIC/模式变化，不等于显示器锁定完成 |
| init.special_mounts_ready | 注入/init，/dev/proc/sys/run挂好之后 | CLOCK_BOOTTIME，以/proc/uptime读取，约10ms粒度；不是最早/init指令 |
| platform.begin/end | /init调用前后 | HDMI/fb接管整体耗时 |
| HDMI mode_null、frac_policy、mode_set | 原命令前后 | 只在原条件实际执行时出现，不强制重设模式 |
| fb0/fb1 geometry、free_scale、video.disable、fb0.unblank、fb1.blank | 原命令前后 | 保留原命令/返回码；可量化等待，不改变超时策略 |
| init每个BOOT_STEP.begin/end | 原步骤循环前后 | 包括load_modules/check_disks/mount_flash/mount_sysroot/mount_storage/load_splash等全部步骤；未闭合表示未返回/日志缺失，不填0 |
| init.switch_root.begin | exec switch_root之前 | 不是systemd已经完成启动 |
| systemd关键单元 | 原生Monotonic时间属性 | 独立标注CLOCK_MONOTONIC微秒，不与墙钟/NTP跳变混算 |
| kodi.dispcap_wait.begin/end | Amlogic原显示能力等待脚本前后 | 包括等待disp_cap的完整耗时，保留原超时/功能 |
| kodi.service_start | Kodi现有ExecStartPre之后附加marker | 服务调用边界，不等于kodi.bin已经渲染 |
| kodi.gui_render_returned | CApplication::Render内GUI路径、hasRendered=true且AfterRender之后 | 有GUI绘制返回；不保证是Home菜单，也不证明像素到HDMI |
| kodi.first_egl_swap | 真实eglSwapBuffers返回EGL_TRUE后 | 首次成功交换可能是启动图；失败/无surface不记成功 |
| kodi.first_gui_egl_swap | 同一进程GUI已渲染之后的首次成功交换 | 软件提交侧终点；与单独首次EGL交换区分 |
| 电视可见首帧 | 仍需目视录像/外部采集 | **软件交换成功不能代替此终点**；报告总上电到像素时间仍null |

报告使用CLOCK_BOOTTIME读取shell阶段和Kodi纳秒标记；原生kmsg时间单列kernel_printk_s；systemd字段单列MONOTONIC usec。冷启动阶段无PM时可作对照，但不将休眠后的跨时钟差值当开机时间。嵌套span相互重叠，禁止将所有elapsed相加。

实际Amlogic包覆盖使用 **CoreELEC/xbmc acc0fc66bc6af69c31a93c5d17e36900343263b7**，并非通用包的上游21.2-Omega。补丁放在Amlogic-ng设备patch目录，安装器校验实际包配方摘要。已核对该版本 `CWinSystemAmlogicGLESContext::PresentRenderImpl` 的真实调用为 `m_pGLContext.TrySwapBuffers()`；不是选择一个未使用的通用EGL入口。三份固定源码fixture独立校验并纳入CI。

Kodi的两个编译单元共享C++17 inline原子状态，避免“渲染点和交换点各自一份变量”。每进程最多3条Kodi标记，之后走快速返回；失败交换保留原返回值。日志writer单次非阻塞best-effort，打不开/dev/kmsg就不记，不能据缺记录宣称未渲染。

## 收集、开关与构建

- decoder安装器管理三份固定CE脚本源码的有界插入块及独立Kodi补丁；拒绝原文件漂移/本地修改。剥离插入块后原命令逐字相同，步骤的返回码不被记录函数吞掉。
- decoder SYSTEM overlay加入收集器、轻量marker、Kodi drop-in与收集service。收集器Wants启动但After=kodi.service，**Kodi不等待收集器完成**；Nice=10、最多90秒，/dev/kmsg非阻塞读取，最多512条相关事件。内核记录溢出及事件缺失明确标出。
- 同一pid关联GUI与交换，防止把前一次Kodi崩溃前的渲染同后一次进程的交换拼成一次成功。不是只看kodi.target。
- 默认启用这组有界计时。启动参数加 `e900_boot_timing=0` 同时关闭initramfs、Kodi marker和收集服务；不禁用Kodi/OSD/网络功能。旧运行镜像尚无新开关。
- 自动输出：`/run/e900-boot-timing/<boot-id>.json`；持久副本 `/storage/.cache/e900-boot-timing/<boot-id>.json`。只在结束/超时后保存一次，写入失败不阻塞Kodi。结果有events、spans、缺失点、未返回区间、rc、systemd原生属性以及软件GUI交换时间。
- 单份离线kmsg可用 `python3 e900-port/scripts/e900-boot-timing.py --input <记录文件>` 生成同结构报告，不访问设备或持久目录。
- 构建 **decoder + image**，无需新增checkbox。本轮改变busybox:init产物与Kodi源码，选择性失效busybox、linux、media和kodi；已有Linux→无线模块依赖清理规则继续生效。工具链不清空。必须实际重编Kodi并生成新initrd，不能只替换SYSTEM就宣称早期标记已部署。

## 剩余工作与验收

1. 主机实际shell、Kodi交换函数/跨编译单元状态、异常/缺失报告、安装幂等/拒绝本地编辑、缓存清理、最终SYSTEM overlay检查通过后提交。CI执行相同检查。
2. 新构建配套部署后，经用户方便再重启，检查开关/同boot JSON、各成对事件、原启动功能、同pid first_gui_egl_swap；与电视录像的上电/安卓图/黑屏/CE图/菜单边界对齐。先只观测，不同时改输出模式。
3. 对前Linux区间：先对白盒可用BL2/BL31/BL33启动链定位入口/交接和计时源；BL30/BL301可修改部分仍须验证冷启路径是否经过、时钟单位/复位/回绕、缓冲保留/导出。当前U-Boot已提取的命令表没有time/gettime/timer/bootstage，不能假造脚本支持。没有安全时间戳传递方案前，前段仅用外部录像/串口测量，报告保持未测，不把固件移植当覆盖完成。
4. 统计后才做单变量优化：优先核对1080p50→60切换，其次冷启动检测/扫描/加载、OSD检查开销。SD/USB救援优先、真实恢复兜底和存储检查继续保留。


## CI参考基线校正（2026-12-03）

用户报告check-boot-timing.py的“Altered original boot commands”。CI在host checks之前已经执行build.sh prepare，E900_CE_REFERENCE指向带计时插入块的工作树。旧测试将剥离后的脚本与该工作树直接比较，必然不等，不能据此判断运行命令已被改坏。本地创建同类prepared reference，已复现同一断言。

测试现在从pins.coreelec固定提交通过git show读取三份原始脚本及Kodi配方，再独立校验原始SHA256，以其作原命令比较基线；额外覆盖pristine/prepared两种输入，仍验证字节一致、返回码、关闭开关、幂等和拒绝本地编辑。修复后完整测试分别在原始参考和已prepare参考下执行通过。没有修改instrumenter/内核/Kodi运行代码或放宽断言，不需要清缓存；云端完整ARM/Kodi构建和实机启动仍待完成。

## 2026-12-16 冷启动耗时排查顺序

用户不在设备旁，本轮整理既有数据。下面的软件时间都从各自的 Linux 启动开始，电视可见时间和不同启动的阶段需要分别保留。

| 阶段 | 现有证据和计时关注点 |
| --- | --- |
| 上电 → BootROM → BL2/DDR → BL31 | 还没有各级独立时间戳。录像的上电到安卓图只提供早期总区间，逐级拆分需 UART 日志或可校准的固件标记。 |
| BL33/U-Boot → Linux | 初始化安卓图，执行冷启烧录探测，然后 SD → USB → eMMC。烧录初始连接窗口为 700 ms，识别阶段另有条件超时。备份的 `bootdelay=1` 约 5 ms。SD/USB 扫描、eMMC 三次读入约 31.5 MiB、`booti` 交接分别待计时。 |
| Linux → initramfs → systemd | 旧 run 47032240374 首个 init 标记在 3.92 s，显示接管 5.35 s，其中五个 fb 操作各约 1 s；模块加载 1.05 s，磁盘检查 0.74 s。最新镜像用现有标记复测，区分显示等待和存储等待。 |
| systemd → Kodi 首次 GUI 提交 | 同次未接 HDMI，`kodi.dispcap_wait` 单独占 61.46 s，Kodi 服务标记到首次 GUI 提交另占约 7.48 s，内核到 GUI 合计 87.73 s。优先复测接电视时的显示能力等待。 |
| Kodi 首次 GUI 提交 → 电视可见菜单 | 检查 HDMI 模式切换与真实画面时间，记录全屏安卓、一排小安卓、CoreELEC 图和 Kodi 菜单。已从厂商 logo 分区解出全屏安卓位图，BL33 的 `init_display` 读取 `bootup`。一排小安卓的来源待同次录像及 HDMI、framebuffer 日志对照。最新本地镜像的内核配置关闭了 `CONFIG_LOGO`。另一次旧启动到 `kodi.target` 为 13.554 s，那个标记没有记录电视画面。 |

第一次实测固定同一 eMMC 镜像、电视已开机、HDMI 已提前接入、无救援介质。录像和设备采集用同一个 boot ID 关联，记录系统启动和电视显示两个终点。若接线时 `dispcap_wait` 仍长，先查 HPD 和 EDID/disp_cap 的就绪时间。若这段正常，则看 HDMI 重新同步、fb 操作以及 eMMC 检查。前期仍占大头时，再单独测 BL33 的 SD/USB 扫描和读盘。

[87.73 s 的历史原始计时](evidence/firmware-47032240374-20261203/boot-timing.json) · [13.554 s 的历史启动日志](evidence/boot-chain-20261203/current-boot.txt) · [备份 BL33 复核](BOOT-CHAIN-20261203.md#2026-12-16-备份-bl33-与-env-离线复核)。


## 2026-12-17 U 盘扩容前的启动基准

同一 boot `2cb94f78-961d-4454-811c-2cc81c707800` 已保存自动计时 JSON，共 58 条事件。日志接收端持续运行，扩容和皮肤安装均在线完成，未引入新的启动样本。

| 阶段 | 实测 |
| --- | --- |
| Linux 到 initramfs 切根 | 4.21 秒，其中磁盘检查花 2.12 秒 |
| Linux 到 Kodi 启动 | 12.37 秒，显示能力等待约 12 毫秒 |
| Kodi 启动到首个 GUI EGL 提交 | 5.28 秒，累计 17.65 秒 |
| IPTV 频道列表 | IPTV Simple 487 毫秒加载 167 个频道 |
| IPTV 等待自动播放请求 | PVR 从开始到请求播放约 167 秒，两次等待 EPG 失败，第三次 XML 不可解析 |

IPTV 播放列表头给出外部 EPG `https://epg.zsdc.eu.org/t.xml.gz`。从盒子短超时复测仍停在 TLS 建连，当前本地 EPG 入口未返回可用指南。修通或更换可达 EPG 后，单独复测 PVR 启动，不将 EPG 延迟计入 Kodi GUI。systemd 当前关键链含 nmbd 约 2.01 秒和 OSD RDMA 服务约 0.70 秒，下一轮复测是否稳定重现。BootROM、BL、真实可见首帧继续用外部录像对照。


## 2026-12-17 录像与内核对齐

录像 `IMG_7432.MOV` 对应 boot `306161af-0d6b-41f0-8301-cc7e19259e14`，扩容后的 U 盘启动。录像 0 秒仍在播放上一会话，未看到电源动作，以下时间从视频开始计算。

| 录像时间 | 画面 |
| --- | --- |
| 约 2.4 秒 | 上一会话的直播消失 |
| 约 8.4 秒 | Android 图，康佳电视 HDMI 信息框为 720p60 |
| 约 30.8 秒 | Android 图消失，随后 HDMI 信息框显示 1080p60 |
| 约 37.8 秒 | CoreELEC 图出现 |
| 约 50.2 秒 | CoreELEC 图消失 |
| 约 53.6 秒 | Estuary 首页出现 |

同 boot 的 CoreELEC 启动画面加载为 Linux 8.20 秒，Kodi GUI 首次 EGL 提交为 23.905 秒。按两个可对应的画面反推，Linux 起点约在录像 29.6–29.7 秒。上一会话画面消失至 Linux 约 27 秒，含重启／前置引导等不可分段时间。单次 CoreELEC 图约显示 12.4 秒，随后黑约 3.4 秒才出首页。未确认独立的一排小 Android 图。

内核计时将 Linux 区段切成 8.58 秒至切根、8.94 秒至 Kodi 服务、6.38 秒至首次 GUI 提交。磁盘检查从此前 2.12 秒增至 6.33 秒，日志记录 `LABEL=COREELEC` 三次未发现及 STORAGE 日志恢复，随后报告 clean；显示能力等待仍约 12 毫秒。后续先核对无日志恢复的启动是否回到原基准，再单变量对照 U-Boot 的 720p60 与 Linux 1080p60。用 TV 信息框和同 boot 日志验收实际模式，保留文件系统检查、救援启动顺序和烧录入口。

### OSD 检查与网络启动并行

录像这次启动中，内核在 1.41 秒完成 OSD RDMA 重装。用户态保护却等到 graphical.target 后才开始，systemd 记录启动与退出为 16.433 和 17.371 秒，检查记录 HDMI 已连接、IRQ 948→955、`already-completing`。因此只调整服务排序，在 /storage 可用、系统模块加载完成后运行，继续让 Kodi 等待检查完成。检测、寄存器写入条件、恢复路径、Kodi 网络依赖及引导环境沿用原配置。

U 盘已放入 `/storage/.config/system.d/e900-osd-rdma-image.service` 临时覆盖，当前 Kodi 进程未重启。盒子 systemd 校验已通过。下一次正常重启记录该服务是否与网络启动重叠、完成记录及实际 GUI 首帧，保留此前 0.94 秒服务耗时作为上限参考。比较时单列 USB 枚举和文件系统日志恢复耗时。若排序导致提前检查失败，通过 SSH 移除本次 unit 覆盖、重新加载配置并恢复启动；厂商 unit 仍可作为回退。

软重启 boot `6a61e4b0-daec-4658-b007-19382f6b2f07` 通过。OSD 服务在 Linux 8.297–11.419 秒运行，先于 11.787 秒到达的 graphical.target 完成，已从 Kodi 的关键链移除。IRQ 590→597，结果 `already-completing`，HDMI 接着，用户确认进入 Kodi 首页。Linux→GUI 为 18.350 秒，上轮是 23.905 秒，相差 5.555 秒；磁盘检查从 6.33 降到 1.87 秒，其中 4.46 秒的差值应单列。扣去这段差值，本轮其余阶段合计少约 1.09 秒，不能把全部差值归因到同一服务。

用户目视记录这一轮为 1080p60 → 720p50 → 黑屏 → 1080p60 → CoreELEC → 黑屏 → Kodi。上轮录像的引导标记期间为 720p60，说明当前样本的早期刷新率有变化。两轮都发生 720p→1080p，优化仍需分别核对真实 BL 模式来源和 Linux 接管，不用一次录像的刷新率代替环境回读。

### 2026-12-17 首页闪现后再出现启动图

boot `29e7b541-a5e2-4efb-9f06-b7c43e762f5f`，用户报告第一张图前黑屏约 5 秒，本轮黑屏明显缩短，最后一张 CoreELEC 图之前曾看到几帧 Kodi 菜单。该 boot 的 Kodi 服务重启计数为 0，`kodi.log` 只有一次 Starting Kodi 和一次 1080p50 GUI 创建，Kodi 自己的 splash 配置为 false。内核从 10.645 秒采到 HDMI ready=1、AVMute=0、1080p50，至启动画面交接未见变化。15.910 秒 Kodi 首帧后，fb0 的 yoffset 在 0 和 1080 间切换；偏移不能证明被选页仍含启动图。

同一 Kodi 进程启动期间，PVR 在加载首页约 1.4 秒后请求自动播放 CCTV-1，随后进入 VideoFullScreen，17.35 秒附近有解码器初始化日志。下一有参考的单变量对照先临时关闭 IPTV 开机自动播放，其他显示和引导参数照旧，比较有无菜单闪现后再出现启动图、HDMI 日志及首帧。若现象仍在，用可见画面与 OSD 页内容对齐；若消失，再查自动播放到首视频帧的 OSD 显隐时序。

同一 BL 环境下切回 U 盘，boot `b830c5bc-7be4-4abe-8bf4-ac3f6af3e38a` 确认 SDA1/2、USB 枚举复用、1080p50 与 Kodi 正常。用户目视本次少一次黑屏。Linux 0.605 秒识别 1080p50、1.298 秒仍配置同一 VIC 31，24.771 秒首次提交 GUI，晚于此前 eMMC 样本的 15.910 秒。两次改了启动介质和用户态组，盒子端记录没有证据判定消失的具体画面阶段。

### U 盘启动时并行启动 Samba

旧的 U 盘启动关键链中，NetBIOS 的 nmbd 曾耗约 2 秒，后面的 smbd 再耗约 0.4–0.6 秒。为 nmbd 和 smbd 加同一 systemd 排序配置，两个服务仍由原目标拉起，但在 multi-user.target 后继续运行，图形启动不再等待它们。保留原有文件共享开关、网络依赖、nmbd 到 smbd 的顺序及 Kodi 的 OSD 检查。

已部署到 U 盘 `/storage/.config/system.d`，并在盒子上验证依赖无循环，Kodi、nmbd、smbd 均 active。源码镜像集成测试通过。尚未重启测速，下一次用同 U 盘核对两服务 readiness、启动关键链和 GUI 首帧。需要撤回时移除两份 `25-e900-samba-parallel-boot.conf` 并重新加载 systemd 配置。

U 盘读取预取试验已在线设置 128→512 KiB，Kodi 仍在运行。启动服务只在 /flash 指向 USB 存储的 SCSI 分区且原读预取小于 512 KiB 时提升，利用文件系统读取 Kodi 程序和资源。eMMC 路径及文件系统检查保持原设置。下一轮在同盘核对 Kodi 服务到首帧与总时间，暂不把缓冲调整当作已测加速。临时机上回退可移除 Kodi 的 `25-e900-usb-readahead.conf` 与对应 helper 并执行 daemon-reload，重新启动时磁盘恢复驱动原预取设置。

实机软重启 boot `7b9f13ef-2c86-4213-ae0a-e7ece50338a8`，仍从 U 盘挂载 SDA2。读预取为 512 KiB，Kodi、nmbd 和 smbd 均 active。图形目标在 10.851 秒活跃，Kodi 在 11.760 秒、smbd 在 12.019 秒活跃，关键链不再包含 Samba。首个 GUI 提交为 19.832 秒，对照此前 24.771 秒，快 4.938 秒；磁盘检查从 2.62 秒降至 1.84 秒。两项调整同轮启用，且磁盘检查耗时有自然波动，差值不能单独归因于读预取或 Samba。

### 2026-12-17 1080p50 下的画面交接

AML 包提交 `727b4f3129` 将 `hdmimode`、`outputmode` 与内置 Linux 的 `vout` 对齐到 1080p50，并替换 BL33 所用的三份开机位图。通用容器及校验已离线回读，Windows 整包线刷与电视上一次冷启动尚待验。接电视的历史样本在同一 VIC 31 下仍出现多次 Logo，保留 HDMI 重新静音、OSD 页切换与启动图重复显示这几项候选，按实际电视失锁与图像内容对齐。[BL 交接现场](BOOT-CHAIN-20261203.md)。

无 HDMI 的 U 盘 boot `accdf597-c52d-4b8c-9230-3d75130529cb` 提供独立软件基准。内核 0.531 秒请求清除 AVMute（驱动日志值 1），1.399 秒重装 OSD RDMA，8.651–8.658 秒执行 initramfs 的 splash 加载步骤，`dispcap_wait` 用时 61.521 秒，首个 GUI EGL 交换为 86.201 秒（boot clock）。HPD 和 ready 均为 0，因而这轮用于核对软件顺序和无 HDMI 等待，不能填写电视黑屏及 Logo 可见时间。

下一轮沿用同一介质和电视输入，保留同一个 boot ID 的 HDMI AVMute、实际 VIC、OSD、splash 与首个 GUI 标记，同时用录像对齐电视信息栏。先观察接管边界。若菜单闪回 Logo，再单独取消 IPTV 自动播放，保持 BL 图、输出模式和 Kodi 其余设置一致。

源码确认有一个现成的单变量隔离手段。`nosplash` 由 initramfs 解析，令 `load_splash` 跳过 framebuffer 调整及 `splash-image`。它不经过 BL33 的位图路径。用接电视的正常冷启作参考后，如果黑屏或重复图仍无法归到同一阶段，可在救援 U 盘做一次带 `nosplash` 的对照。若中段图消失而黑屏仍在，继续看 HDMI 静音或 OSD 接管；若回闪仅随 Linux 启动图消失，下一步查 framebuffer 页。当前未改启动参数。

两次 U 盘已存报告提供启动阶段的白盒对照。boot `6a61e4b0` 在 0.612 秒发现 720p50hz，1.356 秒配置 VIC 16；boot `7b9f13ef` 在 0.609 秒发现 1080p50hz，1.337 秒仍执行 VIC 31 配置，随后才进入 `platform_init`（1.410 秒）、fb0 几何／unblank（1.430／1.470 秒）和 Linux splash（3.720 秒）。报告没有 `hdmi.mode_null`、`hdmi.frac_policy` 或 `hdmi.mode_set` 标记。源码确认只有检测到 HPD 且模式或分数策略不匹配时，`platform_init` 才写显示模式。由此应在目视复测中分别标注 1.337 秒附近的内核同 VIC 配置与后续 fb0 接管，不能把同一模式下的首次硬件配置算成脚本又切了一次分辨率。两次报告的软件标记均无丢失，实际电视失锁和画面边界仍需要同次录像。

白盒复核内核固定 HDMI 路径：plug-in worker 读 EDID 后调用 `set_disp_mode_auto()`。常规成功路径调用 `hdmitx_pre_display_init()`，先关 TMDS PHY、静音音频和清理旧包，再写入 HDMI 模式并清 AVMute。因此即使 BL33 与 Linux 的 VIC 都为 31，这段仍可造成电视重新锁定。不能只比较分辨率后跳过初始化，色彩格式、位深、实际 PHY 及接收端状态也涉及兼容。接电视后的对照应先用画面／信息栏核实最早一次失锁是否贴合约 1.337 秒的硬件配置。若黑屏发生在 fb0 和 splash 阶段，再使用已确认的 `nosplash` 单变量；仅凭软件日志及无屏启动仍无法选定需要修的阶段。

`python3 e900-port/scripts/e900-boot-timing.py --input <同一启动的内核记录>` 现在可直接读带时间戳的普通 dmesg 或原有的 native kmsg。记录 `hdmi.avmute_request`、`hdmi.mode_request` 和 `hdmi.hw_config_entry`，用于在一份报告中对齐 fb0 接管、启动图和 Kodi。文本 dmesg 没有原始 kmsg 序号，报告将其留空。AVMute 请求只证明驱动走过该调用，实际黑屏和电视重新锁定仍由同次录像判定。已用归档的历史启动日志验证提取与排序，盒子当前断开 HDMI。

### 区分 BL 接管和 AVMute 命令

内核 `MISC_AVMUTE_OP` 的值为 0 关闭、1 清除、2 设置。sysfs 的写入字符串与内核枚举不同。已校正此前把启动日志 `avmute set to 1` 解释成静音的记录。采集工具新增 `action` 字段，并分别保留 BL 硬件输出识别、vout 初始化跳过完整模式配置以及下一轮配置前的 VIC。后者是在 `set_disp_mode_auto()` 执行 `hdmitx_pre_display_init()` 后读出，VIC 0 不等于 BL 从未输出。

用归档 `current-boot.txt` 复跑。0.535908 秒识别到已启用的 BL 输出（ISA format `0x1f`），0.535954 秒清除 AVMute，0.538646 秒 vout 初始化未做完整模式配置。1.287144 秒请求 1080p60，1.287197 秒在前置清理后读到 VIC 0、目标 VIC 16，1.350251 秒进入 VIC 16 的硬件配置。1.287–1.350 秒是可观测到的内核模式设置区间。该记录属于早期 50→60 启动，用于验证阶段辨识，接电视的固定 50 Hz 冷启仍需同次验证。
