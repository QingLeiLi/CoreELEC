# 失链无线直连路由抢走有线回包：同boot A/B/A证据

2026-12-03，cd3a32ee；本轮不休眠、不重启，不重连无线射频、不改MAC/凭据。起点仅eth0 .11，wlan0保持UP/NO-CARRIER、无IPv4；两卡MAC02:c9:28:d4:bc:8f与48:7e:48:12:8e:eb全程不变，.102新DAD2次零响应。用/run脚本与独立30秒回退临时恢复原无线IPv4和模拟路由次序，最终恢复仅有线。

## 方法与先前无效阶段

V1/V2成功验证仅加回.102、eth0/24在前时正常，但关键阶段因重加普通route add返回File exists中止，均自动恢复。之前口头解释为BusyBox参数不支持是误判：后续读取具体stderr确认是同前缀/优先级已有路由，普通add不能按所需方式并列追加。它们不是路由顺序假设的反证；不将27/27 ping写成完整关键对照通过。route-delete-readback.json直接证实删除eth0/24后只剩wlan0/24，查Mac.36/from.11走wlan0。V3采用append追加eth0，正确保留两条相同前缀并控制先后。

## V3实际结果

| 阶段 | wlan0 ignore_routes_with_linkdown | 回包查路由 | eth0收到ICMP请求/发出Echo Reply |
| --- | --- | --- | --- |
| 仅有线参考 | 0 | eth0 | 3/3 |
| 加回.102，eth0路由仍在前 | 0 | eth0 | 2/2 |
| 模拟ETH重加，失链wlan0/24在前 | 0 | wlan0 | 5/0 |
| 只开启忽略失链路由，地址/顺序不变 | 1 | eth0 | 5/5 |
| 再关该开关 | 0 | wlan0 | 5/0 |
| 清理无线临时IPv4 | 0 | eth0 | 3/3 |

同阶段eth0 raw socket还能收到SSH SYN，在坏阶段没有正常SYN-ACK；host-ssh-v3按秒记录OK→FAIL→OK→FAIL→OK，ping27包17回包，丢失恰落在两段坏阶段。抓包只存IP/MAC/端口/标志元数据，无凭据或TCP负载。见results-v3.json原始包与路由/地址/开关读回。两MAC从未相同，无线没有重新关联，因而受控复现无需MAC冲突或新睡眠。

## 与原始PM现场的关系

原始PM日志已证wlan0 carrier下降但保留.102连接，随后ETH经历down→configuration并del/add .11。正常双接口时期已实测到Mac的/24回程可选wlan0。本轮精确证明这一保留失链无线/24、随后追加ETH/24的状态能够黑洞有线回包，同时默认路由仍eth0、外网online检查可成功。

因此“失链直连路由仍参与选择”是已实机证实且值得修复的网络缺陷，不再仅凭猜测改ARP/MAC。但原始挂起故障当时没有完整route-get/入包快照，不能把受控复现冒充当时的直接记录；新设置后的真实WOL尚待一次验收。无线FD09/POWER_SAVE缺ACK及BTfaultY是另一缺陷，本设置不修复它们。

## 持久修复与验证

默认只给wlan0设置net.ipv4.conf.wlan0.ignore_routes_with_linkdown=1，保留正常有线/无线carrier-up路由行为。新源镜像usr/lib/sysctl.d/90-e900-linkdown-routes.conf已由decoder image_overlay_files显式安装；不是仅放在开发projects目录中。现机同内容桥接在/storage/.config/sysctl.d，通过系统实际systemd-sysctl --prefix=/net/ipv4/conf/wlan0加载，读回1。99-systemd.rules已有net/add时每接口sysctl重放，故wlan0晚出现也适用；已实际读取该规则。没有额外网络重置服务或新守护进程。

真实固定CE镜像复制测试通过，确认文件与唯一作用范围；overlay-only缓存检查也保留已编译内核/工具链。新SYSTEM仍待正常image构建；这项配置本身不需要重编内核。最终applied.txt记录本机仅eth0 .11、查Mac走eth0、三服务active、timer0/tracer nop，临时地址/路由已清。30秒回退timer已自然完成，尝试stop显示unit未加载，不影响最终配置。

限制：此策略依赖接口实际NO-CARRIER；若固件失效但仍伪报carrier-up，不能据此保证有线不受影响。全局default/其它接口参数未改；MAC/ARP策略也未改。当前保留无线未关联，不自动追加新PM。

## 用户指出有线对称路径后的补充

前述A/B/A只验证失链wlan0抢有线回包。用户随后询问eth0侧，已将同一策略扩展至eth0，避免将来有线掉carrier仍抢无线回包；未改all/default或其它接口。新配置在现机通过标准systemd-sysctl加载，eth0/wlan0读回均1；eth0 carrier1、到Mac仍走eth0，本次SSH持续可用，无拔线/新PM。镜像实际复制回归确认两个接口条目完整，仍保留编译缓存。对称行为基于同一内核per-interface策略；真正拔线后无线接管尚未实测，不能把wlan0的A/B/A当成这项也已实测。
