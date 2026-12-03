# 现场逐项TODO验收（2026-12-04）

用户已到设备旁并要求逐项验收。最新基准、原包目录和结果见session.json。当前同boot、HDMI HPD1、BT已连接、空余3.3GiB；仍含临时MTU模块，不能冒充新SYSTEM的蓝牙源码验收。

顺序：先安全蓝牙按键（OK/主页/菜单/媒体音量等依实物逐个），再遥控器普通待机重连、显示播放/屏保、原生IR默认、双网拔线接管、实卡/救援介质；整机冷启动和有线WOL最后做。冷启动会丢掉当前临时蓝牙模块，必须记录基准变化，不能把其后的原模块结果混进当前键测。需要看屏幕/按键/插拔/断电时逐项等用户明确回复。

无线WoWLAN候选和ATT正式源候选尚未部署，本轮不无条件勾选；没有实卡/救援介质时相应项记录待提供。电源键可能关机/休眠，暂不作为普通键盲测。

15分钟只读BT观察器已启动，不修改配对/连接参数。第1项OK：已提示用户遮IR，在不直接播放的菜单入口按一次确认，等待功能反馈和同窗HID报告。尚无新通过项，不复用上一轮返回键反馈冒充本轮全键通过。原始btsnoop含潜在密钥，仅在设备私有目录保存。

## 用户调整优先级：不做逐键体力验收

用户明确跳过逐键，认为不是卡点。已结束15分钟按键观察，未新增OK或其他键通过记录，也不反复要求用户验普通键。优先MTU源码/构建链和已配对重连，休眠/WOL另行安排。

## MTU已接入源码，未替换当前设备

canonical patch `patches/bluez/0001-opt-in-att-mtu23.patch`，候选重复实现已删除；decoder将其放入上游packages/network/bluez/patches。新增补丁仅失效bluez包，保持兼容内核/工具链，基础profile不选补丁。

镜像默认服务drop-in 30-e900-att-mtu.conf通过ExecStartPre运行e900-bt-att-policy.sh，读取coreelec-dt-id精确E900板型，写/run环境文件；默认仅此板开启E900_BT_ATT_MTU23=1，其他/未知板型关闭。/storage/.config/e900-bt-att-mtu23写0可关闭，1可开启（仍须板型匹配），无效配置关闭并报诊断。该策略当前作用于该板BlueZ进程的LE ATT，不依赖某一遥控器MAC，可能降低其他BLE设备的长属性吞吐，其他BLE设备仍需回归；返回键规则则另行精确限定型号。

固定BlueZ官方tag5.75解析到249216dce21f97d92144f0f72cc8b97f25203184，其gatt-helpers.c Git blob和SHA256与已使用发行源码逐字一致；fixtures已纳入构建前抓取与校验。实际exchange/response函数测试、精确板型和override矩阵、镜像接线与bluez-only失效、全部补丁顺序/installer重复保护、缓存回归均通过。CI提前运行check-bt-att-mtu.py，不等ARM完整构建末尾才检查。

在实际旧系统以独立oneshot验证ExecStartPre写文件→ExecStart读取EnvironmentFile，得到E900_BT_ATT_MTU23=1，临时检查unit已移除；未重启bluez，不将此作为新BlueZ代码部署通过。当前盒子继续加载2d626d临时模块，ARM新BlueZ编译、源实现替代改包后的配对/重连仍待验。
