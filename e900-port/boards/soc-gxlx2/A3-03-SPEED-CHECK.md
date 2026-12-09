# A3-03：速度估算、125/205参数与跳行

2026-12-09；基准 `7e6572d72b`，有效内核补丁至0067。本批仅源码/主机模型，没有设备操作、默认参数修改或新构建要求。

## 参数在哪里生效

`video_early_init` → `vpp_bypass_ratio_config`：GXL/GXBB/GXM设125，TXLX设210、TXL设247，其余默认205，包括GXLX2。它是可通过module_param修改的全局软件策略，不是VPP寄存器布局能力，也不是物理时钟测量。

`vpp_set_filters` 根据 `local_input.pps_support` 选择普通scaler或no_scaler参数计算。普通路径调用 `vpp_process_speed_check`；no_scaler路径对应位置只是 `skip=SPEED_CHECK_DONE`，没有实际调用。VSKIP/HSKIP在这里表示软件跳行/横向跳采决策，不等于解码丢帧计数。

在 `vpp_process_speed_check` 中，**bypass_ratio只有一处消费者**：宽高有效、纵向确需缩小、前面的DI时序及比例判据尚未返回，且输入类型含 `VIDTYPE_VIU_422` 时，用下式比较：

```text
floor(272 × width_in × height_in × output_fps_num × adjusted_vtotal
      / (height_out × output_fps_den × bypass_ratio)) > clk_in_pps
```

成立返回VSKIP，否则DONE。这里272来自 `VPP_SPEED_FACTOR=0x110`；`adjusted_vtotal` 在隔行输出时为vtotal/2。较大的205使本项估计负载降低，**可能少做跳行**，不能解释为205更保守。

不依赖125/205的主要分支：

- `force_vskip_cnt=0xff` 直接DONE；这是关闭速度检查，不是强制跳255行。其它强制skip条件可提前VSKIP。
- DI direct post先比较估算输入耗时/可显示耗时，可以先VSKIP。`IS_DI_POST`要求PRE_INTERLACE存在且DI_PW不存在；post-write并不自动走该特判。GXL和GXLX2在direct post都使用固定333MHz估计PPS输入时钟，TXLX才用250MHz；其它帧读取VPU时钟。这不是本机时钟实测。
- 等高/放大时不进该纵向缩小分支；水平带宽检查使用固定256。
- 垂直缩小不足5%时提前DONE；更大缩小时还先比较 `cur_ratio` 与 `min_skip_ratio`。后者默认1250，**不是本批125的同一参数**。
- 非422输入的相似公式用固定256，另有4K非压缩/双写和>30Hz带宽条件。

原注释含“Time_in < Time_out需要vskip”，实际DI判据却是 input_time_us > display_time_us。本文以实现为准；注释不一致不等于实现已被证明错误。

## 决策如何传播

普通参数计算入口在非3D条件下先清本次vskip/hskip；隔行输入另预加vskip，并使用步长2，普通逐行步长1。速度检查用的是当前跳采/裁剪后的有效输入尺寸。

VSKIP → 增加vscale_skip_count → 未超过MAX_VSKIP_COUNT=8则goto RESTART重新计算；超过时置hscale_skip_count。HSKIP直接置横向跳采。随后压缩/双写切换还可能置nocomp并走RESTART_ALL；skip_policy也能覆盖skip。**单次函数返回不等于最终帧的skip值，更不等于实际显示质量**。完整3D及AFBC/双写组合未在本批模型执行。

本函数没有“第一次播放/第二次播放”的专用分支；相同参数、全局策略与时钟下结果确定。不能把它当作已经找到的重播状态残留，也不能在缺少故障帧参数时把IPTV解码格式直接等同于该处DI输出类型。

## 实际函数模型

用有效源码中的完整速度函数和配置函数，保留原整数运算；替换VPU时钟、设备状态和数据结构。三种策略为GXL原125、GXLX2原205、GXLX2反事实125，不修改生产源码。覆盖3组输入尺寸、5种输出时序、422/非422、普通/direct post/post-write、3种时钟、3组vskip、普通/调谐器来源和3组强制策略，共14580次调用、4860组三策略同参对照。

- 同样使用125时，两种CPU结果和估计时钟全部一致；本矩阵内差异来自策略值，没有发现额外CPU数值分歧。
- 原策略有52组返回不同，全部为422、GXL125返回VSKIP而GXLX2 205返回DONE。
- 例：1920×1080缩到1280×720@60、非DI、VPU250MHz、无已有/强制skip，125要求跳行，205不要求。这个例子只说明估算边界，未证明哪一策略符合GXLX2吞吐。
- 全尺寸1080到1080p60、无已有/强制skip的覆盖场景，两个参数不改变返回结果。

模型每次只执行一个函数调用，不模拟调用者重算循环、DI实际工作时钟、压缩缓冲或像素吞吐。没有运行态故障帧的完整type、输入/窗口尺寸、skip、输出时序及get_vpu_clk值，无法确认当前故障是否命中这个分支。

证据：[源码与哈希](../evidence/a3-03-speed-check-20261209/source-evidence.json)、[模型/全部差异](../evidence/a3-03-speed-check-20261209/model.json)、[原始结果](../evidence/a3-03-speed-check-20261209/trace.txt.gz)。复现：`audit-speed.py /path/to/effective-kernel /tmp/e900-speed-audit`。

## 分类与后续

125/205归类为**吞吐策略差异，硬件最佳值待测**；不是可直接统一切legacy的寄存器布局缺陷。不新增参数补丁、不重复播放试猜。先验0067恢复有效DI流，再在确有缩放/跳采异常时读取上述必要参数。

A3仍未全审：bit24硬件语义、完整phase/系数生成和边界、3D/压缩双写组合、手工SR接口及PM恢复保留未决。下一按总表转A4-01核背景色两个入口的位宽合同和消费者，避免无硬件证据时继续围绕PPS猜测。
