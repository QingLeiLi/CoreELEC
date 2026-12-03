# 临时二进制验证（2026-12-03，待遥控器输入）

用户要求先修改二进制。当前GXLX2/61df模块SHA和新SHA见manifest。二进制只存本地`../bt-disconnect-binary-20261203/`和设备`/run/e900-bt-binary/`，不纳入正式镜像。

保留ELF符号/重定位索引，.text末尾增长64字节，移动后续文件偏移并更新节表；原有符号与重定位目标不变。两个分支到新增尾部：内部0406 status非0清flag、成功仍100；新成功LE连接清flag。仅用于当前这台GXLX2，未加CPU分支与新版printk，因此不作为通用模块。14组实际ARM64 Unicorn执行通过（status/旧flag组合、新连接清理、原x0语义恢复），完整原件留存。

已加载：蓝牙服务停止、TTY引用正常释放后，仅重载sprdbt_tty；hciattach用独立临时systemd服务维持。第一轮因引用未释放正常拒绝卸载，未强制卸载；后来ref0完成替换。蓝牙电源恢复on，Paired/Bonded/Trusted保留、Connected=no，参数8/8/99/500未改。Wi-Fi、BSP、内核、BL、SYSTEM与启动配置未替换。

当前准备原参数基线，私有观察器`e900-bt-binary-observe`/扫描240秒；用户按键后才分析结果，尚不能写验证通过。原包设备`/storage/.cache/e900-bt-evidence/ab350b4b-40ca-43ef-8585-be510dce41d7-1796312382/`。服务到时自动退出，不反复重连。

重要边界：模块重载也清除了旧的dis_flag和旧内核连接，不能把新连接成功单独归功于两处补丁。原8/99若仍在成功LE前超时，不会检验断开过滤链；需分开记录，再用同模块latency0对照，不能混成已修遥控器。当前缺kprobe_events接口，二进制版没有源码0008的过滤前printk，不能冒称已补齐该观测。

回退：停止临时扫描/观察器与bluetooth、独立e900-bt-binary-attach；等TTY ref0，卸载sprdbt_tty，insmod原SYSTEM模块，重启独立attach/bluez并解除蓝牙softblock。设备软重启同样会恢复原SYSTEM模块；该临时补丁没有开机持久化。

## 原参数实测结果

用户重新按键，本轮原8/8/99/500收到3次目标广播，Create被接受；2.028秒后host Cancel，LE Complete status2。独立trace同窗timeout→abort；Connected=no，无BLE HID，transport错误增量0。见baseline-result.json。**二进制补丁没有解决原参数建链超时，且本轮尚未经过成功连接后的过滤路径。**

下一已准备同模块latency0对照，私有目录`/storage/.cache/e900-bt-evidence/latency-zero-1796312642`，脚本自动fresh-MGMT恢复8/8/99/500；已请用户再次唤醒，结果待验。没有复位模块/清bond/同时改interval。旧无补丁latency0有成功后features0x02，新补丁比较同协议序列；仍需保留模块重载的混杂边界。

## 同模块latency0结果

用户按键后，LE成功52.608614，host Remote Features52.608963，**控制器Disconnection Complete52.609992 / reason0x3e**，Remote Features失败0x02在52.611179。实际断开早于特性命令的错误返回，因此未知句柄是断链后的结果；不能继续将“features命令失败”本身当作最早失败事件。不存在这轮主机0406先断开的证据。btmon drops0、transport错误增量0。

BlueZ Connected=no，无HID；脚本fresh-MGMT恢复原8/8/99/500成功。本次已看到被正常传递的断开，与此前缺该事件的观察不同；但模块重载清了旧状态，不能仅据此证明旧事件必被过滤或新补丁修复了无线链路。没有宣称遥控器已可用。

用户报告灯长亮。该现象仅作用户反馈，不作建链/按键证明。随后准备同模块54/0（67.5ms）与8/0对照，保留bond/timeout500和Wi-Fi，自动恢复原缓存。私有目录`/storage/.cache/e900-bt-evidence/interval54-latency0-1796312781`。若无目标广播则不算有效样本；通过需加密/ATT/HID与实际按键。

## 54/0实测：进入认证，但缓存密钥被拒

用户按键：5次目标广播；80.101265成功LE interval54/latency0，Features status0；81.788568发LE Start Encryption且命令接受，84.690484 Encryption Change status0x06，随后host Disconnect，85.366272断开reason0x22。首次失败已推进至加密，未有HID。缓存8/8/99/500自动恢复，transport错误增量0。

0x06在固定内核hci.h定义为PIN_OR_KEY_MISSING。盒子内对比Start Encryption与LongTermKey的Key/EDiv/Rand三个字段全部一致；只导出比较布尔值，不导出密钥。该结果排除本轮host取错/发送不同于缓存的这三个字段，但不能仅由status断定哪端丢了bond或CP内部行为。与8/0相比改善是一轮有效对照，不宣布所有连接已稳定。

用户另报告通常按键灯闪一下、当前亮约2秒，作为现象保留，不用灯效替代协议结果。用户确认方便重配后，已私有备份目标目录两文件和GATT缓存并逐字一致；仅移除目标旧配对，开启独立观察器和一次有界NoInputNoOutput配对等待。设备`/storage/.cache/e900-bt-evidence/repair-pairing-1796313014`保存私有备份/日志；当前已提示用户进入此前成功的配对模式。其他设备、Wi-Fi与模块不变。结果待验，不将旧密钥备份自动覆盖回新配对。

## 一次重配成功，加密已恢复，服务发现仍超时

用户进入配对模式后，CLI唯一一次pair返回0/Pairing successful，Paired/Bonded=yes；不再有此次0x06错误。65.932136以54/0连接，73.154565遥控器请求参数更新完成8/99，73.288885加密status0。共53次ATT操作码记录，最后Write Request73.846098→Response75.828856，Read Request75.829246未见响应，80.839104 reason08断开，未生成HID。新bond保留，旧私有备份未覆盖回去。

这复现了“新配对成功、更新8/99后服务发现断链”的历史现象；时间相关不等于证明latency是根因。下一同临时模块与新bond，以54/0开始；遥控器若更新8/99，脚本仅一次请求恢复54/0，必须有Update Complete实际值、加密和HID证据才判结果。新目录`/storage/.cache/e900-bt-evidence/interval54-latency0-1796313184`。已准备采集并请用户普通按键，不再清bond/重配或重载模块。
