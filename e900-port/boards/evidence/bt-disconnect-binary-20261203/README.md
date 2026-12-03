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

## 新bond的54/0普通按键重连：定向广播阶段仍失败

用户普通按键：2次ADV_DIRECT_IND（type1），RSSI -32/-33，54/0 Create被接受，2.028秒后host Cancel/Complete0x02；ATT0、实时覆盖未触发，无HID。已主动终止剩余窗口，finally恢复原缓存参数成功。

与成功配对以及此前成功连接但旧key失败的两轮比较：后两者均收到ADV_IND（type0）。建链地址类型都public，目标地址一致、own type0；scan_interval/window96、filter_policy0一致。成功首次配对范围40..56/latency0/to42，失败重连固定54/0/to500；因此并非所有变量完全一致的广播模式因果试验。HCI Read BD_ADDR确认与BlueZ公开地址一致。配对抓包没有host的Identity Address Information，只有peer侧；未抓到Enhanced Directed Advertising Report。

[Bluetooth SIG链路层规范](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core_v6.3/out/en/low-energy-controller/link-layer-specification.html)定义ADV_DIRECT_IND含TargetA。当前普通HCI报告没有TargetA，不能从“收到广播”推出定向目标确实是本机，也不能据此宣布CP固件不支持。后续若专查此项，需要能看TargetA的空口/额外控制器观测；先不盲改蓝牙MAC或privacy配置。

## 下一预声明实验：新配对时提前执行一次实时54/0覆盖

目标：将“配对/加密成功后ATT超时”与“普通按键定向重连失败”分开。上轮实时覆盖没有机会触发，不重复将其计为覆盖失败。

保持当前模块、Wi-Fi、地址和NINO能力；备份当前目标bond/GATT后，仅重建该目标以取得可连接的配对窗口。live-guard.py先于Pair运行，监听目标handle；收到对端参数更新成功后，若非54/0，仅发送一次LE Connection Update(54/0)，保持事件给出的timeout；记录命令status和实际Update Complete，不重试、不写MGMT缓存。是否修复必须有加密、ServicesResolved、HID及输入证据；25秒无断开仅描述事件，不作验收。若只发命令未完成、不连接或先掉链则本实验未覆盖目标阶段，不能宣称排除。

设备私有备份/记录：`/storage/.cache/e900-bt-evidence/pair-live54-1796313490`；原包`/storage/.cache/e900-bt-evidence/ab350b4b-40ca-43ef-8585-be510dce41d7-1796313491`。三个进程已核对active，已提示用户进入配对模式。脚本仅语法检查，ARM/HCI真实更新与HID结果待验。该观察器不自动回写实时参数，正常断开/重启即结束临时连接策略；不能冒称永久实现。

## 提前guard本轮实际命中，恢复54/0仍超时

用户再次配对：唯一pair成功、加密成功，remote L2CAP请求8/8/99/500；guard在Update8/99后2.9ms发送一次HCI2013，命令接受，实际Update Complete54/0成功。随后仍reason08，无HID，transport错误增量0。**已覆盖“事后恢复参数”本身，不足以修复**；不能扩大成排除短暂8/99造成影响。

ACL按方向/handle/PB重组后53次ATT：Write CCCD handle0x000f收到Response，紧接Read0x0003没有响应。最后TX的completed credit已返回，说明控制器归还队列额度，不能据此证明远端收到请求。两轮同停点成为下一隔离依据，不证明读取本身导致空口失联。

观测命名纠正：guard记录override_command_status的第一条0早于one_override_sent，是内核处理remote参数请求所发HCI2013的status，不能归成guard发送。第二条在guard发送后，后续实际Update54/0独立确认生效；重命名模板避免后续误归属。

## 白盒：GAP名字读取与ATT队列；运行时隔离已准备

固定BlueZ5.75 `profiles/gap/gas.c:handle_device_name`调用read_long_value；`src/shared/att.c:pick_next_send_op`在同一ATT通道pending_req存在时不取下一请求。`profiles/input/hog.c`可使用已知名字或bluez-hog-device后备，不以GAP插件读取名字为创建HOG的硬条件。因此可用已有--noplugin=gap隔离名字/appearance客户端，而不禁用HOG或GATT核心；不必改二进制。

仅写`/run/systemd/system/bluetooth.service.d/e900-gap-isolation.conf`，ExecStart追加--noplugin=gap，保留原BLUEZ_ARGS/DEBUG。重启bluetoothd后实际进程参数已确认；sprdbt_tty临时补丁未换。当前配对私有备份`/storage/.cache/e900-bt-evidence/pair-no-gap-1796313764`，提前guard和原包`/storage/.cache/e900-bt-evidence/ab350b4b-40ca-43ef-8585-be510dce41d7-1796313766`，已经请用户进入配对模式。仍沿用54/0实时覆盖和一次配对策略，主要变量为gap客户端禁用；新配对时序差异仍需报告。

判据：若0x0003消失、请求推进且HID出现，支持GAP名字读取/时序相关，再做恢复gap复核；若同样断链而最后请求改变，则不将最后ATT属性直接认定根因；若未连接/未完成插件隔离则无效。缺任一关键证据不宣布修复。回退：删除上述/run drop-in，systemctl daemon-reload并restart bluetooth；整机重启同样清运行时插件配置。没有持久化禁用GAP。
