# E900 隔行 DI 的提交顺序验证

用 `decoder / image` 构建。默认关闭 `source_trace` 与 `vdin_capture`，沿用盒子的现有显示配置。启动阶段、回环采集和 DI 提交记录是独立开关。

## 下载后确认

工作流的 **Verify linked DI diagnostics** 检查原始 ARM64 Image 及配套内核配置。归档 `logs/di-diagnostics-<run>-<attempt>.json` 给出提交号、Image SHA-256 和内核内的标记。完整镜像的 `*-USB-TEST.img.gz.json` 中 `fat_readback.e900-Image` 应与此 SHA-256 一致。另确认 `build-metadata.json` 中 `usb_image_prepared=true` 且为同一个 run。0081、0082 的代码已做独立的本地检查，归档标记确认的是链接和产物身份，实机结论以采集为准。

上机后确认两项运行时版本均为 1。

```sh
cat /sys/module/di/parameters/e900_di_weave_ref_api
cat /sys/module/rdma_mgr/parameters/gxlx2_submit_di_api
```

## 两个观察窗口

在同一启动、同一本地 1080i50 样片、同一 HDMI 输出模式及静音下，比较默认多场（`debug_blend_mode=-1`，实读 `post_blend=5`）和双场直织（`debug_blend_mode=3`，实读 `post_blend=3`）。两侧先停播再设置，各取首次活动提交和稳定换场两个短窗口。保持 `bypass_all=0` 和 `mcpre_en=N`。直织需要用户确认彩条持续运动，默认多场需要用户确认异常。发布内核的系数临时试验默认关闭。不要沿用之前二进制试验时的寄存器控制值作为本轮默认值。

从构建归档的 `debug-tools/` 拷贝 `e900-submit-trace.py` 和 `e900-collect-di-motion.sh` 到盒子。打开 `/sys/module/di/parameters/e900_di_trace` 取得 `E900-DI-FIELD` 及 `E900-DI-POST`，采完恢复原值。提交采集的一个短窗示例在下方。首场窗口应在触发开播前开始，等待实际解码启动后立即冻结。若计数溢出，保留记录并缩短窗口重取。

```sh
dest=/storage/e900-di-rdma
mkdir -p "$dest"
trace=$(python3 e900-submit-trace.py start) || exit
generation=$(printf '%s\n' "$trace" | python3 -c 'import json,sys; print(json.load(sys.stdin)["generation"])')
sleep 0.3
python3 e900-submit-trace.py stop --generation "$generation" --out "$dest/default-steady.json"
```

对每个窗口分别保存原始 JSON、对应的 dmesg 日志、播放进度和解码错误计数。按 boot、代次、handle、batch 和 item 顺序检查 `1702` 大小、`1701` 初始与最终复位、`17e8/2010` GEN、`17e9/2011` Canvas 和 `170d` 混合控制。关联 `E900-DI-FIELD` 的 ready / request / live。两侧允许队列内容和场号变化，关注同一场请求对应的下一次读回。没有捕获首场、批次欠缺或 overflow 时，不把缺行解读成漏写。已有采集只能验证软件批次和 IRQ 关联，GO_FIELD 的硬件作用仍需要有效画面对照。
