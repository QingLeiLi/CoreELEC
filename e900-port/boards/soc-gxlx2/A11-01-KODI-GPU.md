# A11-01 Kodi 显示后端与 Mali 装配

2026-12-10，仓库基准 `8f395ce78e`。CoreELEC `fc61125e8900ab0c2593a29b615980ed0cd5b939`，Kodi `acc0fc66bc6af69c31a93c5d17e36900343263b7`，gpu-aml `be29f1f274e3798d3ab2d7c489e47f8de20e8cf3`，opengl-meson `7bddce621a0c1e0cc12cfc8b707e93eb37fc0f82`。检查 run47465732933 的内部 DTB/SYSTEM 和既有启动记录。

| 层级 | 固定源码与镜像回读 |
| --- | --- |
| GPU 核心 | `/mali@d00c0000` 匹配 `arm,mali-450`。实际 DTB 的 `num_of_pp=2`、`sc_mpp=2`、PMU 域及 IRQ 只列 PP0/1，沿用旧机 Android 属性。gpu-aml 配方装入 Utgard r7p0 的 `mali.ko`，另带供其他机型使用的 `mali_kbase.ko`；启动日志证明实际绑定 mali-utgard。早期 P212 三核 DT 触发 PP2 MMU 读外部 abort，MP2 试验启动后 `/dev/mali` 与 EGL 1.4 / Mali-450 MP 可用。 [GPU 实机对照](../C-PROBE-BATCH.md) |
| 用户库选择 | SYSTEM 内 `libmali.service` 挂在 local-fs.target，After var.mount、Before kodi.service；安装脚本与服务原样回读。链接链为 `libGLESv2.so → /usr/lib/libMali.so → /var/lib/libMali.so`，EGL 别名共享该目标。原脚本按根 compatible 字符串顺序匹配 g12b→gondul、g12a/sc2→dvalin、大小写敏感 Gxl→m450。实际 E900 根同时保留 `skyworth,e900v21c`、`amlogic,gxlx2` 和 `amlogic, Gxl`，主机用同一二进制 compatible 模拟得到 m450。该 Gxl 字符串用于用户库，真实 CPU 仍为 2a。 |
| 构建与加载 ABI | Amlogic-ng `DISPLAYSERVER=no`、`KODIPLAYER_DRIVER=libamcodec`，固定 Kodi 配方选 `CORE_PLATFORM_NAME=aml` 与 GLES。opengl-meson 的构建 sysroot 用 dvalin 作为链接输入，运行 SYSTEM 各库分开。实际 `kodi.bin` 是 ARM EABI5/armhf，动态需要 `libGLESv2.so`，符号表含 fbdev EGL surface 入口及 EGL 调用；实际 m450 库覆盖了全部 81 个直接 GL/EGL 导入。这个核对不覆盖 `eglGetProcAddress` 的动态扩展或二进制内部实现。 |
| 呈现与解码的边界 | 固定 AML windowing 注册 `aml`，以 EGL GLES2 创建上下文，调用 AML 父类设模式，再以 fbdev native window 创建 surface 和绑定 context。run47465732933 同一启动记录 Mali 已加载及首个 GUI EGL swap。内核解码帧经 Canvas/VD1/VPP，Kodi GUI 有独立 EGL/OSD 路径。早期实机 EGL 正常但无 HDMI 时截图仍黑，晚接 HDMI 也出现 EGL swap 后桌面仍在缺省模式，不能用这些软件信号推定电视像素。 [实际启动](../evidence/firmware-47465732933-20261206/postboot.dmesg.gz) · [晚接 HDMI 对照](A5-04-KODI-HOTPLUG.md) |

## 已证边界和缺陷

- **选择器静默缺库。** 主机运行真实 selector，只重定向输入和链接路径。E900、G12A/B、SC2 按预期，去掉 E900 的大写 Gxl 别名或使用未知板型，干净目录中未生成目标且返回 0。当前板 DT 校验已要求原字符串，归档固件不存在这个缺库条件。候选是明确失败原因并验证新链接目标，或改用板型/能力映射并保留其他支持机型，不必因此更换 Mali 或伪造 CPU。
- **Utgard probe 错误被吞。** 固定源码 `platform_gx.c:mali_meson_init_start()` 忽略 DT 和时钟初始化返回，`meson_main2.c:mali_platform_device_init()` 覆盖 GPU 数据获取状态，忽略 scaling 初始化状态后返回 add_data 结果。提取三段实际函数，在 GNU99 注入 DT `-ENODEV`、时钟 `-EIO`、scaling `-ENOMEM` 和 GPU 数据 `-EINVAL`，四种均返回 0 并启用 runtime PM。只有 add_data 失败向上传递。归档 E900 加载成功，现有证据没有把这些错误链与播放黑屏关联。独立修复需逐项核错误回收和已启动资源。
- **证据边界。** 现有 E900 实机试验已支持 MP2、Mali-450 和 Kodi AML 选择。最新归档没有同一进程的 `/proc/PID/maps`，运行路径由实际 selector 输入、文件与启动日志共同支持。若后续发生图形启动故障，依次取 DT、GPU probe、实际库路径、EGL 初始化/窗口模式与显示返回，不通过切换 libMali 试错。

本批只更新审查记录，无设备操作或驱动变更。下一 A11-02 核中文、时区与 IPTV 在干净首启和保留配置升级时的生效边界。0067 独立验收。

## 2026-12-17 Mali 库选择修复

decoder 镜像通过 `libmali.service` 的 drop-in 调用新选择器。`skyworth,e900v21c` 直接选择 M450，保留原包中 G12B、G12A／SC2、Gxl 的回退优先级。无匹配、目标库缺失或目标位置为目录时，服务返回失败并给出原因，已有链接不被换成悬空链接。没有更改其它 profile、驱动模块或库文件。

主机从实际镜像 overlay 取脚本和服务配置，用 NUL 分隔的设备树 compatible 输入执行，覆盖 E900 去掉 Gxl 别名、其它 SoC 回退、未知机型及目标缺失。完整 SYSTEM 首启和 Utgard probe 错误回收仍待验。

## 2026-12-27 Utgard probe 资源审查

按 decoder 所用 gpu-aml 固定提交 `be29f1f274e3798d3ab2d7c489e47f8de20e8cf3` 核对 r7p0 的 `meson_bu` 路径，时钟和 DT 解析取 4.9.269 所走的分支。主机以 GNU99 执行原函数，正常对照与故障组只改变 `clk_prepare_enable()` 的桩返回值。两组均调用一次时钟启用，返回 0 和注入 `-EIO` 时，`mali_clock_init_clk_tree()` 均返回 0。该试验确认错误在时钟函数内部已经丢失，外层只检查它的返回值仍无法捕获。原始测试输入和输出保存在本地 `e900-port/local/whitebox/a11-01-mali-probe/`。 [Kbuild](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/platform/Kbuild.amlogic) · [时钟实现](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/platform/meson_bu/mali_clock.c#L402)

上轮注入的 scaling `-ENOMEM` 和 GPU 数据 `-EINVAL` 只验证调用方行为。原 scaling 函数仅对空入参返回负值，实际调用固定传静态平台对象，GPPLL 注册失败分支也只记录日志。原 GPU 数据函数填充回调后固定返回 0。上轮桩中的 runtime PM 调用也取决于 `CONFIG_PM_RUNTIME`，项目内核配置为 `CONFIG_PM=y`，不能借该桩推定目标二进制启用了对应分支。 [scaling 与回调](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/platform/meson_bu/scaling.c#L276) · [平台初始化](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/platform/meson_bu/meson_main2.c#L66)

| 资源或状态 | 固定源码中的释放与缺口 |
| --- | --- |
| DT 表与时钟句柄 | 表和时钟句柄由 devres 管理。驱动核心在绑定失败及解绑时释放 devres 并清 drvdata，文件静态的时钟和 scaling 指针不在此范围。DT 解析另以 `of_iomap()` 取两处未托管映射，以 `of_find_node_by_phandle()` 取频表节点引用，平台失败和解绑路径未配对释放。 |
| 时钟启用引用 | 4.9 分支使用 `gpu_mux`，成功的 `clk_prepare_enable()` 需要独立于句柄配对。add_data 失败绕过平台清理，后段 probe 失败与解绑使用的平台清理也只终止 scaling。系统电源回调另有开关时钟，冻结恢复也会调用时钟初始化。修复清理需要核对当时的启用状态，避免重复减引用。 |
| 驱动绑定 | 时钟查找把底层错误转成 `-EFAULT`，probe 又把平台错误转成 `-EFAULT`。固定内核驱动核心以原始 `-EPROBE_DEFER` 决定延迟重试。add_data 成功后挂接的 `dev.type` 也没有对应恢复操作。 |
| sysfs 与 scaling work | 设备 sysfs 和 misc 节点已有 probe 后段失败及解绑清理路径。`mpgpu` class 独立于绑定，在驱动注册后发布，模块退出时晚于驱动解绑才注销，回调仍依赖平台状态。scaling work 刷新不能替代先停止外部提交者。thermal 注册在正常 probe 末段，注销合同和回调寿命另待核。 |

[DT 资源取得](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/platform/meson_bu/mali_clock.c#L492) · [probe 与 remove](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/r7p0/linux/mali_kernel_linux.c#L520) · [mpgpu class](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/platform/meson_bu/mpgpu.c#L366) · [固定内核绑定失败回收](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/dd.c#L415)

驱动变更前先完成实际启用配置、PM 状态和 thermal／class 回调寿命核对。后续第一个验证矩阵以成功 probe 为参考，分别只注入 DT 资源失败、`gpu_mux` 延迟就绪、时钟启用失败、add_data 失败及后段设备注册失败。预期原始错误及 defer 语义保留，只有已取得资源被释放，失败后撤去注入可重新 probe，不留引用或工作项；任一步出现未配对释放、重复释放或异步回调跨越清理即停止。全程先做主机对照，不在盒子上注入或解绑 GPU。本轮仅完成部分资源审查和主机原函数复核，ARM 和实机未验，没有证据将该缺陷关联到播放黑屏。

### 温控注册失败处理

Amlogic-ng 配置启用了 `AMLOGIC_GPU_THERMAL` 和 `DEVFREQ_THERMAL`。4.9 thermal core 的冷却设备注册 API 会返回 `ERR_PTR`，原频率、核心两层注册均只检查 NULL。另一个失败入口是包装层分配 ID 失败，此时包装层释放传入对象并返回负值，原 `mali_post_init()` 却会先访问该对象以更新温控下限。Linux 0095 识别注册错误指针、保留错误码并回收 ID 和对象。gpu-aml 0001 仅在注册成功时更新温控下限。两者都只装入 decoder profile。 [thermal core](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/thermal/thermal_core.c#L1632) · [频率包装层](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/thermal/gpu_cooling.c#L283) · [核心包装层](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/thermal/gpucore_cooling.c#L276)

主机测试使用补丁后的两个实际注册函数和 `mali_post_init()`。以两项正常注册为对照，测试了错误指针、NULL、ID 分配失败和一项失败后另一项仍成功。错误码、释放次数及更新调用顺序符合预期。两份补丁可应用至各自固定源码，decoder 增量安装和移除均包含 gpu-aml 的重建。原始主机脚本及输出保存在本地同一审查目录。ARM 编译和正常开机温控节点待验证。

复核发现旧主机对照只检查 ID 分配失败的清理，未检查该分支的返回值。固定内核的 `get_idr()` 原样返回 `idr_alloc()` 的负值，两个注册包装函数却改成 `-EINVAL`。主机注入 `-ENOMEM` 复现后，0095 补齐原始错误码传播。对照通过，两种设备仍各释放一次未注册对象，无需释放未分配的 ID，也不会更新失败设备的温控下限。主机证据为 `e900-port/local/whitebox/a11-01-mali-probe/check-cooling-errno.py`。成功绑定后的回调撤销仍单独待验。

### 正常绑定后的回调寿命

温控的两个注销 API 会释放各自的冷却设备和 ID，但 Mali 没有保存成功注册的句柄，remove 也没有调用注销。4.9 的频率回调注册函数忽略 NULL，不能把传 NULL 当作注销。`aml_thermal_min_update()` 还会缓存冷却设备引用，需要一并核对清理和同步后才能加入解绑回收。系统休眠回调来自 Mali 安装的 `dev.type`，固定内核在没有 PM domain 时可按 type 选择回调，驱动核心的 probe 回收只清 driver 和 drvdata。Mali 失败和解绑路径都未恢复原 type。后续须按成功绑定、绑定中途失败及解绑三个状态核对 PM domain 优先级、时钟引用和回调撤销顺序。 [频率回调](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/thermal/gpu_cooling.c#L319) · [温控缓存](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/amlogic/thermal/aml_thermal_hw.c#L137) · [系统休眠选择](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/power/main.c#L1414)

## 模块级 sysfs 与成品电源管理复核

gpu-aml 0002 将 DT 路径的 `mpgpu` class 移到 probe 成功端，remove 开始即注销。固定 4.9 内核的 class 注销经 kernfs 移除目录并等待活动操作退出。class 或任一属性创建失败时回收已注册部分，保留原来诊断 class 失败不阻止 GPU 绑定的行为。主机运行原函数补丁版，覆盖正常注册、class 失败、逐项属性失败、重复清理和失败后重新注册，并核对源码中发布与撤销顺序。该试验只覆盖 sysfs 入口寿命，已提交的 scaling work、温控和 PM 各有独立生命周期。补丁适用于固定源码，decoder 增量只需新增 gpu-aml 重建，ARM 编译待验。 [class 注销](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/class.c#L212) · [kernfs drain](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/fs/kernfs/dir.c#L439)

USB `50646967931` 与 `51962361373` 的 DTB 一致，`/mali@d00c0000` 无 `power-domains` 属性，时钟名为 `gpu_mux` 和 `gp0_pll`。两版 IKCONFIG 均有 `CONFIG_PM=y`、`CONFIG_SUSPEND=y`，无 `CONFIG_PM_RUNTIME`，但实际 SYSTEM 中的 AArch64 `mali.ko` 均导入 `pm_runtime_enable`、`pm_runtime_set_autosuspend_delay` 和 `__pm_runtime_use_autosuspend`，定义运行时 suspend/resume 和系统休眠回调，无 `__pm_runtime_disable` 导入，也无 Mali devfreq 或 GPPLL 仲裁符号。应以模块编译结果判断分支。两版内核都关闭 hibernation，不能把模块保留的 restore 回调当作已运行路径。

固定 platform bus 在 probe 前尝试挂接电源域，缺少 DT 电源域时仍可继续绑定。runtime PM 回调选择会从 `dev.type` 的空 runtime 槽回落到驱动回调。驱动核心的失败和解绑收尾执行 `pm_runtime_reinit()`，该函数不负责平衡 Mali 的 `pm_runtime_enable()`。在修改 PM 清理之前，需核清驱动内部自身持有的 runtime 引用，以及在静止或已挂起状态停止 work、关闭 runtime PM 和销毁内部子系统的顺序。成品配置、DTB、ELF 符号原始读回和 class 主机测试保存在本地 `e900-port/local/whitebox/a11-01-mali-probe/`。 [平台绑定](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/platform.c#L578) · [runtime 回调](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/power/runtime.c#L19) · [runtime 重置](https://github.com/CoreELEC/linux-amlogic/blob/50c8e8154c5aba3c7cd8438d04dd5fdd51733e41/drivers/base/power/runtime.c#L1425)

## 早期 probe 错误传播

gpu-aml 0003 在 E900 的 4.9 路径保留 DT 解析、`gpu_mux` 查找和启用的错误，最外层 probe 释放单例占用并原样返回 errno。平台数据复制移到时钟启用前，两处 I/O 映射、PM 发布和 scaling work 初始化在时钟成功后执行。DT 每次解析重新计数，频表节点引用在正常消费和 805Y 跳过高频两处释放。该版本修复早期失败，已成功绑定后的映射、时钟、`dev.type`、runtime PM 和温控回调仍需有序撤销。

主机用补丁后的四段原函数执行同一平台对象上的故障对照。依次注入设备树缺失、平台数据复制失败、频表分配失败、时钟延迟就绪及启用失败，分别验证 `-ENODEV`、`-ENOMEM`、`-ENOMEM`、`-EPROBE_DEFER`、`-EIO`。失败时没有新增 I/O 映射、PM 启用或 scaling work，延迟后重试成功，频表节点的取得/释放配对，包含 805Y 跳过路径。顶层 probe 清单例及驱动核心接受 defer 已核源码，主机未执行完整驱动绑定。补丁链可应用至固定 gpu-aml，decoder 增量只新增 gpu-aml 重建。ARM 和板上首启待验，证据在本地 `e900-port/local/whitebox/a11-01-mali-probe/clock-probe-audit.{py,c,log}`。

运行时引用分为核心初始化的同步 get/put 和 PM 域首个用户至末个用户的异步 get/put。初始化失败多条路径会在子系统内部执行清理，外层 remove 的单次屏障无法覆盖这些路径。清理验收需同时证明运行时回调无法跨越内部 PM 锁和对象释放，并覆盖部分初始化和正常解绑。 [初始化与销毁](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/r7p0/common/mali_kernel_core.c#L828) · [PM 域引用](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/r7p0/common/mali_pm_domain.c#L125)

## 后段资源清理复核

GPU 频表条目复核发现，`clk_freq` 缺失时原代码仅记日志，仍将初始化为零的值作为一档频率纳入表。0003 现拒绝无法解析的频表节点以及缺失或为零的 `clk_freq`，并释放已取得的节点引用。主机注入三种输入，在时钟启用、寄存器映射和 PM 发布之前返回错误；已有频表和失败后重试仍通过。此对照覆盖 4.9 路径，ARM 待验。主机脚本位于 `e900-port/local/whitebox/a11-01-mali-probe/check-dvfs-entries.py`。

固定 4.9 路径在读取 GPU 设备树 `tbl` 后原先直接按字节长度分配和解释频表。主机复现缺表时仍能越过早期 probe 校验。0003 现拒绝缺失、空表及非整单元长度，返回 `-EINVAL`，这些失败均发生在时钟启用、I/O 映射及 PM 发布之前。主机同时通过合法频表、已有错误路径及失败后重试。此检查覆盖频表外形，表项频率和供电、已绑定后的撤销仍有独立验收。主机脚本位于 `e900-port/local/whitebox/a11-01-mali-probe/check-dvfs-table.py`。

主机复现单档表在未指定 `max_clk`、`def_clk` 时产生无效默认索引。0003 现将这两项默认索引设为 0；805Y 过滤后零档在启用时钟前返回 `-EINVAL`，只剩一档时直接使用该档。两档以上沿用原有默认公式；主机通过正常多档、单档及过滤后零档和一档对照。该补测仅覆盖默认索引，设备树显式索引、ARM 与硬件仍待验证。主机脚本位于 `e900-port/local/whitebox/a11-01-mali-probe/check-dvfs-indices.py`。

下一轮主机对照复现显式 `max_clk` 或 `turbo_clk` 超出表尾、`min_clk` 高于上限时仍能完成 4.9 平台初始化。0003 现在在时钟启用前检查这些边界并返回 `-EINVAL`。从本地 USB `52045982509` 构建包解出编译 DTB，GPU 节点为四个频表单元，`def_clk=1`，未显式设置 `min_clk/max_clk/turbo_clk`。以这一配置运行主机对照，最低、最高、默认和 turbo 索引为 0、2、1、3。旧错误输入均被拒，正常及重试路径通过。现场 GPU 时钟、温控和 ARM 构建待验。主机脚本位于 `e900-port/local/whitebox/a11-01-mali-probe/check-dvfs-limits.py`。

广播单元复位前，`mali_pm_init_begin()` 已取得初始化用 runtime PM 引用。若广播单元对象创建失败，原 reset 失败路径直接销毁子系统，遗漏同一函数其它路径使用的 `mali_pm_init_end()`。gpu-aml 0004 补齐正常配对，复用 PMU 关停和引用释放顺序。主机运行实际 `mali_initialize_subsystems()`，基准注入复位失败得到 begin=1、end=0，补丁后实际函数以正常初始化及 18 个阶段的独立失败为对照，均配对并保留错误。PM 回调、硬件及分配器用桩替代，ARM 和设备未验。 [原初始化路径](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/r7p0/common/mali_kernel_core.c#L835) · [释放辅助函数](https://github.com/khadas/android_hardware_arm_gpu/blob/be29f1f274e3798d3ab2d7c489e47f8de20e8cf3/utgard/r7p0/common/mali_pm.c#L294)

| 阶段 | 源码结论与剩余验证 |
| --- | --- |
| 部分初始化失败 | runtime PM 策略及 `dev.type` 已在平台阶段发布，广播单元失败以及后续注册失败经过内部析构后才返回到平台清理。固定内核的 `pm_runtime_reinit()` 不配对 runtime enable。初始化临时引用的失败边界已测，运行时回调与内部析构的先后仍需单独验证。 |
| 正常解绑 | 0002 先摘除并排空 mpgpu sysfs，Mali 后续撤销应用入口、停止利用率与控制计时、销毁 executor/PMU，最后才终止平台 scaling。平台未对时钟启用、DT 映射、设备类型和 runtime enable 做退出配对。待验证停止新事件、排空 work/PM 回调、撤销注册及释放时钟/映射的顺序。 |
| 休眠与恢复 | 实际模块的 runtime PM 走驱动回调和 PMU 域状态。系统 suspend/resume 则经 type 回调显式关闭和启用 `gpu_mux`。需比较活跃与已休眠的起点，不能从静态调用次数推定可在每个退出路径直接减一个时钟引用。 |
| 温控回调 | 两份 USB DTB 都有 GPU 频率/核心冷却节点，`min_state` 为 500 和 1。注册成功会把对象留在厂商温控的 `cooling_dev` 与 `gf_cdev_s` 缓存中，频率回调另有独立全局指针。通用 cooling 注销从 thermal core 摘除并解绑各区，不能清这些厂商缓存。直接加入两个注销调用无法完成生命周期修复。需先明确缓存和回调的同步撤销，再释放对象及 GPU 资源。 |

剩余清理联动多个回调源，暂不改 decoder 默认解绑和休眠策略。可验证的下一组合是正常绑定参照、后段注册失败、活跃解绑和 runtime idle 解绑，逐组核对 PM use/disable 计数、时钟 prepare/enable、回调退出和重试。温控需同步核对内核 sensor 缓存、GPU cooling 句柄与频率回调，覆盖解绑后再次注册。当前设备离线，原始主机证据在本地同一目录。A11-01 的源码缺陷及硬件验证缺口已分列，后续离线审查转 A7-01。
