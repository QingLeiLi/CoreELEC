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

## GAP隔离结果：确实越过Device Name，但停在Report Map

禁用gap进程参数确认生效；同guard实际54/0、加密成功，ATT由53次推进至121次，ReportReference/CCCD等读写有响应，最后Read0x002a无响应后reason08。特征声明解析确认0x002a是HID Report Map UUID2a4b，名字0x0003是UUID2a00。不能把上一轮最后Device Name请求宣布为独立根因；隔离移走停点但没有修复链路。

MTU交换为TX517/RX28，所有已收到ATT最大23字节；两个停点均涉及可变长属性。此为大小/长读的可检验线索，不是已证实的分片缺陷。

## MTU隔离：两个无效试验必须与新结果分开

1. 在/run复制原main.conf，仅改GATT ExchangeMTU23，旧内核setsockopt(L2CAP_OPTIONS)报EINVAL，BlueZ无法注册adapter。**未开始遥控器试验**；立即移除ExecStart的--configfile，重启bluetoothd后恢复。不能把无controller算遥控器连接失败。
2. 临时模块e7df...企图改TX MTU517/RX28为23；实际捕获RX23、仍121次ATT/ReportMap无响应、reason08。后核对SITM发现发送封装长度条件错：H4包12字节经真实FINISHED分支总额外补齐4字节为16，TX12匹配未命中。**不是有效双向MTU23对照，不能据此排除MTU。**该模块/manifest保留tx-missed版本，供复核。

## 修正MTU二进制：待实机结果

新版SHA `2d626dc52ac638f39970708d87e935d46f5b34c538fc3709030583ba8272918a`，从原618ee...模块生成，保留0008两处生命周期改动。TX在marlin_sdio_write memcpy后的自有缓冲区匹配16字节SITM帧（含4字节零尾），只改H4 ACL(handle16/PB0)/L2CAP CID4/MTU Request517为23；RX在upper_cb前匹配12字节H4 ACL(handle16/PB2)/MTU Response28为23。其他包、其他handle、其他MTU/错误长度/非零尾均不改。socket配置未改，GAP仍临时禁用；eMMC镜像/BL未动。

实际SITM FINISHED原函数块抽取编译，确认12→16；50组ARM64匹配/拒绝/无效长度不访问未映射缓冲区用例、原14组dis_flag测试通过。脚本和manifest已归档，二进制仍只在仓库外`../bt-disconnect-binary-20261203`和设备/run。**主机仿真不代替实机命中**。监控点在TX改写之前，因此btmon仍显示TX517是预期；RX在监控点之前改写，应显示23。空口真实双方MTU没有独立嗅探，需结合精确包合同、分段响应及完整Report Map/HID结果限定结论。

仅重载蓝牙模块，当前attach单位`e900-bt-mtu23fixed-attach`；重载本身清CP/连接状态，是跨模块试验的混杂因素。运行时gap drop-in保留，socket23配置已退出。新私有备份/记录`/storage/.cache/e900-bt-evidence/pair-mtu23-fixed-1796314628`，原包`/storage/.cache/e900-bt-evidence/ab350b4b-40ca-43ef-8585-be510dce41d7-1796314629`。已等观察器/guard/配对ready，Powered/Discovering=yes后才请用户配对；本轮待结果。

回退MTU：停止当前临时attach和bluez，等TTY ref0，重载之前/run/e900-bt-binary/patched.ko（仅0008）或SYSTEM原模块，再attach/bluez/poweron。删除/run gap drop-in则恢复GAP；整机重启会同时恢复原SYSTEM模块及默认GAP。新配对不能自动被旧私有备份覆盖。

## 修正MTU实验首次通过Report Map与HID创建（2026-12-04）

用户进入配对模式后，同2d626d临时模块/GAP禁用/一次54guard：LE成功、加密status0、实际Update54/0完成。Report Map handle0x002a第一次ReadResponse22字节，后续ReadBlob offset22/44/66/88/110/132/154，最后15字节，共169字节描述符；ATT138次，btmon drops0、无残缺L2CAP。出现真实输入节点`联通BLE语音遥控器`/event4，Connected=yes。此前同GAP/guard但无有效TX限制时Report Map无响应，本轮有效收敛到MTU交换/响应大小相关，尚无空口独立测量，不把CP分片实现错误当已证实。

btmon TX517在驱动改写前，RX23在改写后；不能把TX517误认为这轮TX未命中。实际完整分段和新HID是新的结果证据，54+gap+模块重载等联合条件仍保留，后续需要逐个撤掉非必要隔离。所有临时修改重启即恢复，不是源码已完成长期修复。

修正版首次窗口没有用户配对、events空，已停止归为未覆盖；第二次仅延长观察/一次Pair等待，未再次remove目标，私有capture1796314804。ARM32 input_event ABI实测long4；event4只读监听已提前启动，已请用户遮IR后上下左右验证，真实按键与菜单移动仍待回复。普通按键定向重连尚未验收。

## 四方向真实蓝牙输入通过

用户遮IR按上/下/左/右，明确反馈菜单有反应。相同私有抓包183.450577..186.960529收到handle0x002c的8条8字节HID通知，解码依次UP/释放/DOWN/释放/LEFT/释放/RIGHT/释放；与用户测试顺序完全一致。不是仅凭BlueZ Connected或虚拟input_btrcu宣布成功。连接后再次读取仍Connected=yes。

event4只读监听服务虽active、ABI已测，但截至核对未写出文件；不将它冒充evdev按键证据。结束服务后空列表也不能否定独立HID通知/用户画面反馈；后续如需evdev再查，不让用户为此重复按。

本轮验收仅“新配对后、组合临时措施下四方向可用”。仍未验：去掉gap禁用、去掉54/0覆盖、普通定向广播重连、休眠恢复、整机重启持久化。下一首先准备可回退的ATT层源码MTU策略，不能持久化驱动改包hack；在相同证据窗内逐项撤隔离，不因一次成功称全修复。当前结束采集/配对等待及input监听，**不主动断开成功连接**，保留可用态。

## 撤销隔离对照（2026-12-04）

1. **恢复GAP、保留54guard/MTU模块**：名字读取和ReportMap均完成、HID创建，ATT144；随后仍reason08断链。故GAP禁用不是初始化所需条件，但不能写“恢复GAP稳定性通过”。后续自动重连的reason3e另属重连阶段。私有capture1796315315。
2. **保持默认GAP、撤54guard，只留MTU模块**：加密status0、实际remote更新8/99，ATT142；ReportMap按22字节读完、HID出现，检查时Connected=yes，无断开记录。证明54/0覆盖不是本轮初始化必要条件，也反驳“8/99必然无法工作”。这不证明所有时序下稳定；物理按键已提前抓包并请用户验证，尚待回复。私有capture1796315399，状态/备份pair-mtu23-defaultparams-1796315399。

当前已移除/run gap禁用drop-in，不运行guard，MTU临时模块保留，未改BL/SYSTEM。下轮先完成默认GAP/默认参数的用户输入证据，再验证普通断开/唤醒重连；不要重新引入54覆盖来掩盖定向重连失败。

## ATT源代码候选（尚未加入镜像）

`e900-port/candidates/bluez/0001-opt-in-att-mtu23.patch`对固定BlueZ5.75原gatt-helpers.c：环境E900_BT_ATT_MTU23精确1且非BR/EDR时，只在bt_gatt_exchange_mtu限制client_rx_mtu≤23；同值发往peer并存进mtu_op，现有mtu_cb使用min(本机23,peer)。不改L2CAP socket配置、不改RX包、不涉及handle16，不禁用GAP或改连接参数；默认关闭。需在未来选定E900镜像的bluez服务作用域开启，不能悄然作用于其他平台。

候选check-mtu-policy.py校验原文件SHA、fuzz0应用补丁，抽取真实exchange/response/destroy函数，GNU89/99 Wall/Wextra/Werror通过：缺省/0/空/非1均保持，BR/EDR保持，LE显式1发送与存储一致，响应min一致，无效输入、畸形响应、发送失败及析构。该候选与当前驱动改包补丁是不同实现，不能把驱动实测直接当源码候选已部署。**尚未加入installer/CI/profile，不需为它立刻构建**；先完成默认配置验证和接口审查，再接入构建/缓存失效/配套镜像测试。

## 默认GAP/原生参数的真实按键通过

用户确认“正常”。私有capture1796315399中收到64条handle0x002c的8字节HID通知，含按下/释放；本轮只按方向以外的操作也可能出现，未导出原载荷/非方向usage。没有Disconnect Complete，检查时Connected=yes。保留默认GAP、实际8/99，没有54guard，当前模块仍同时含MTU限制与0008生命周期修复；不可简写成“原厂驱动只有一处MTU改动”。

当前可用基准已记录；后续需要用户配合的普通待机唤醒重连尚未执行，不主动断开成功连接或启动系统休眠。新ATT源码候选仍未部署，不能直接把本轮验证写成新源码镜像已通过。

## 返回键：实际映射为STOP，单键临时修复待验

用户报告返回键无反应。专门capture1796315709收到两次HID keyboard usageF3按下/释放；只导出本次指定键报告，不含其他键。EVIOCGKEYCODE查询scan0x700f3实际映射128/KEY_STOP，方向scan0x70052对应103/KEY_UP；明确不属于蓝牙丢报告。

用EVIOCSKEYCODE仅对已核对名字的当前event4，将0x700f3从128改为158/KEY_BACK，并读回一致；不更改其他按键/设备/Kodi全局STOP动作，未生成持久规则。旧值存/run/e900-bt-binary/return-keymap.json，可同ioctl恢复128，设备重建也恢复原映射。已请用户进入子菜单验证返回；待通过再以精确设备规则随镜像分发，避免每次手动修。

返回键后续：用户确认有效；精确型号udev规则已进源码decoder overlay及设备/storage持久规则，实际change触发128→158通过。[修复全程与未验按键](../../BLUETOOTH-REMOTE-FIX-20261204.md)。新完整镜像尚未构建验收。
