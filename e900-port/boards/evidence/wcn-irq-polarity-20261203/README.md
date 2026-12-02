# WCN恢复缺ACK：实际GPIO IRQ类型与软件请求不一致

2026-12-03，c5fb748e WOL恢复后BTfaultY、WiFi无carrier、有线因路由保护可访问。用户要求继续修WiFi/BT。本轮未增加休眠、未写控制器寄存器。

## 实测断点

固定IRQ47 sysfs显示chip meson-gpio-irqchip、hwirq96、type level；源DT GPIOX_7/HIGH，原始驱动host_irq_init选择IRQF_TRIGGER_HIGH。IRQ47计数532无新增长，GPIOX_7（gpio487）读取hi，TX/RX线程均回到等待信号量，不是仍卡在物理写内部。注意后续WiFi主动dump会disable_irq，故当前计数/电平不能证明首次超时前IRQ已正常unmask。

运行DT控制器/soc/cbus@c1100000/interrupt-controller@9880，reg0x9880/0x10，父ranges映射c1100000；固定0xc1109880..8f通过/dev/mem只读、PROT_READ，没有提供任意地址新接口。实际EDGE_POL=00010001，PIN_03_SEL=60，PIN_47_SEL=0，FILTER_SEL=7。通道0仍选择hwirq0x60=GPIOX_7；GPIO驱动定义bit0边沿、bit16低极性，所以当前实际为下降沿，而源驱动请求高电平。此不一致是已观测配置事实，不把它直接等同已证全部缺ACK根因。

## 固定源码核对

来自manifest所列精确内核提交。meson_gpio_irq_request_channel在申请时配置pin选择；set_type配置EDGE_POL并设置父GIC触发类型；mask/unmask仅转父控制器；文件没有PM/syscore恢复接口。BSP sdiohal_resume恢复只enable_irq，正常sdiohal_enable_rx_irq却先irq_set_irq_type。若firmware改了极性，unmask不会主动重放GPIO触发配置。仍需正常基线和修复后真实PM证实具体因果，不能用GPIOhi+driver请求type代替父GIC状态。

## 正常基线暂被存储故障阻断

安排一次软重启建立正常读值；boot仍c5fb748e，systemctl list-jobs显示kodi.service stop运行、reboot等待，journal实际再次出现CMD18/-84循环。纠正较早“6次短暂CRC、暂未阻断”的阶段状态：其后确实恶化并阻碍重启。没有把同boot输出当作新正常对照，没强制重启。已请求用户断电重上电，等待回复；此前正常菜单用户反馈不保证后续存储长期正常。

## 候选补丁，不是已部署修复

wireless/0005-gxlx2-wcn-resume-irq-trigger.patch：仅GXLX2/外部合法IRQ，在resume enable_irq前，通过irq_set_irq_type重设原p_data->irq_trigger_type；保持disable/enable计数配对，失败时先unmask再跳过BT/WiFi命令，保留错误。非GXLX2/其它接收类型零变更。不写固定寄存器、不改变原IRQ请求极性、不轮询绕过ACK、不reset芯片。check-wcn-irq-restore.py应用真实0003+0005并编译真实helper，GNU89/99族/type/IRQ/errno矩阵通过，恢复顺序静态检查通过；ARM/硬件未验证。

尚未加入installer选中列表或workflow，因此普通构建不会自动带该候选。下一用户冷恢复后先读取同固定四寄存器与正常无线响应；若正常EDGE_POL与故障确有预期差异，才转成默认构建修复并安排同输入PM对照。若正常值相同，不把假设继续当根因，转查父IRQ及物理CMD53返回。

## 冷恢复基线已取得，候选已选入构建

用户断电后新boot42370926-fbbc-4651-9785-0eb11f0e4551：EDGE_POL0、PIN_03_SEL60/PIN_47_SEL0、FILTER_SEL0，BTfaultN，WiFi ready、有线online。和故障c5同通道对照，触发模式两位确实0→10001；FILTER0→7也发生变化，当前候选只恢复请求类型，不擅自改filter。不同boot对照支持模式被PM路径改变，精确写者及变更瞬间仍未实测，不把它叫已证固件哪行代码写错。

正常基线取得后wireless0005已加入decoder installer并加CI检查。真实helper GNU89/99、59条全补丁顺序与installer检查通过；ARM编译和修复后实机仍待。补丁仅调用已有irq_set_irq_type，不写物理内存，错误先平衡unmask再不提交命令。旧SYSTEM/模块仍685，本轮没有二进制部署。准备构建不等于已修复WiFi/BT。

存储纠正：本次冷启动也有一次CMD18 CRC/-84，rx_phase0→1后正常启动，无当前EXT4错误。故不能继续把eMMC故障限定在resume；50MHz/4bit时序或相位初始化需单独查。不能从CRC诊断为eMMC物理损坏，亦不能保证重复重试不影响数据。当前没有改存储参数、刷写或再PM。
