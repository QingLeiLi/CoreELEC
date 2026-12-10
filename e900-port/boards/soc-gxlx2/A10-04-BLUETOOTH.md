# A10-04 蓝牙绑定、恢复与遥控器

2026-12-10，仓库基准 `8e064f469a`。Linux `50c8e8154c5aba3c7cd8438d04dd5fdd51733e41`，无线包 `c9621e32c743ed37bdb54a60f8aa8b329b4bb56f`，BlueZ 5.75。回读 run47465732933 的内部 DTB/SYSTEM，另核较早配对和 PM 现场记录。

| 环节 | 有效分发、实现与证据 |
| --- | --- |
| 板级 | 归档 `/bt-dev` 匹配 `amlogic, bt-dev`，GPIOX_17 为 reset，无 `gpio_btwakeup`。0047 将专用 wake IRQ 置为 -1，缺脚时不请求 IRQ，PM 守卫跳过 IRQ 操作。固定内核打开 `CONFIG_AMLOGIC_BT_DEVICE=y`。板级 rfkill/reset 与共享无线模块的 SDIO 数据分开。 |
| 传输 | SYSTEM 含 `sprdbt_tty.ko` 和 UWE BSP，`sprd_sdio-firmware-aml.service` 等 ttyBT0 后 rfkill unblock、hciattach sprd，再启动 bluetooth.service。无线0006 遍历同一批内每个 RX 节点并回收一次，适用于该无线包各板。submitted 计数止于 recv 接受，TTY short 另计，现场关联窗口中 `multi=0`，无法拿它证明多节点修复解决了配对。 |
| 挂起/恢复 | 0002/0004 在真 CPU 2a 限时 HCI 同步等待，短写、超时后隔离到模块重新加载，PM 回传已隔离错误。2 秒上限适用于写返回后的 ACK 等待，SDIO 写函数自身另有生命周期。0005 给合法的外部 RX IRQ 在 unmask 前重放原触发类型。旧异常有 IRQ 从 high 变 falling、FD09 无 ACK，同一实验范围的正常参考见单独 boot。run47076789435 一次有线深睡恢复确有 IRQ47 重放 ret0、BT ACK、Wi-Fi 回调及 `hci_fault=N`，证明该轮控制通道恢复。 [IRQ 对照](../evidence/wcn-irq-polarity-20261203/README.md) · [深睡恢复](../evidence/emmc-v3-resume-20261203/README.md) |
| ATT/按键 | BlueZ 补丁限定本机 GATT client ATT MTU exchange。精确 E900 板型服务默认置 1，可用 `/storage/.config/e900-bt-att-mtu23` 写 0 关闭；对本机 BlueZ LE client 交换路径生效，经典蓝牙及 L2CAP socket MTU 沿用旧路径。run47465732933 的 bluetoothd 含策略字符串，三个 policy/drop-in/udev 文件与仓库逐字节相同。返回键规则按设备名及 BUS 0005 / VID 0416 / PID 0300，把 usage 700f3 映射为 KEY_BACK；与 ATT 策略的板型范围独立。 |

## 缺陷与验收边界

- **复现 0008 残余的关联缺陷。** 当前成功 LE Complete 清旧 suppression，失败 Complete 保留 token，却仍覆盖 `resume_rxmsg[4:5]`。在真实 `recv_kernel_event()` / `rx_data_recv()` 提取模型的 GNU89 和 GNU99 中，PM Disconnect 对 handle 16 被接受后，用一个正常大小、非零 status 的 LE Complete 使未定义的新 handle 字段为 0。旧 token 仍为 0x64，随后原 handle 16 的完成事件被转发到 host，未执行原设计的一次抑制。量产路径的 WOBLE 设置也能对多个有效 handle 下发 0406，而原实现只维护一个全局 token。候选应以发出的 PM disconnect handle 绑定接受状态与完成事件，明确失败 LE、成功复用、超时和多 handle 的清理边界。下一次现场先按 boot 和句柄配对 pre-filter 事件与 btmon，再决定影响；当前没有证据把这一缺陷归因到遥控器的软件重连。
- **板级驱动解绑错误。** 固定 `bt_device.c` 的 `bt_probe()` 先将 `struct bt_dev_runtime_data *` 存为 drvdata，再以 `struct bt_dev_data *` 覆盖；PM 读取后者，`bt_remove()` 却按前者解析，分配的包装对象也失去唯一指针。0047 未触碰这条链。默认启动和 PM 不进 remove。若另开修复，应统一 probe/PM/remove 的数据所有权并核对解绑资源回收；无需在当前设备触发解绑。
- **历史遥控器正负样本分阶段。** 临时传输改包将 ATT 28 限至 23 后 ReportMap 169 字节读完，方向与返回操作有用户确认；撤 GAP 隔离和后续连接参数覆盖后仍有 64 条 HID 通知。原生参数的人工软件重连有建链前取消，也曾建链后立即 0x3e；临时 54/0 试验有同 bond 到加密和 ATT 的成功轮，也有加密结果未返回即主动断开的失败轮。54/0 未成为默认。ARM 构建、固件安装和启动已有归档；正式镜像的遥控器自然待机重连、加密→ATT→HID→菜单、新配对及其他 LE 设备回归仍待验。专用 wake GPIO 缺失，已有有线唤醒后的蓝牙恢复不能证明遥控器本身可唤醒盒子。 [临时对照](../evidence/bt-disconnect-binary-20261203/README.md) · [重连](../evidence/todo-onsite-20261204/README.md) · [正式镜像](../evidence/firmware-47279070941-20261204/README.md)

主机复跑 HCI 限时、PM 错误、RX 批处理、断开过滤、IRQ 重放、BlueZ ATT 策略及组合构建检查均通过。ARM 与设备结果采用上列既有归档。本批只更新台账和待办，下一 A10-05 审红外和唤醒入口，0067 独立验收。
