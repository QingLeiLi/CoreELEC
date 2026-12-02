# 老电视8bit显示恢复对照：失败（2026-12-03）

当前boot42370926。用户要求研究老电视WOL黑屏，AOC此前正常；历史“暂缓电视兼容”已被本次要求撤销，不沿用旧优先级。先读既有失败试验，不重复CEC-off、PHY-only或跳过末尾reset。

## 接收端及来源

实际电视EDID：KOA/0030、TV_MONITOR、2013年、HDMI MaxTMDS225MHz、SCDC0，当前1080p60/YUV444/12bit/SDR，支持444/8bit。历史AOC Q27P1B正常为1080p60/YUV444/8bit。端点及色深都不同，不能单说电视旧就是原因。

按[主线固定版本drm_hdmi_compute_mode_clock](https://github.com/torvalds/linux/blob/v6.18/drivers/gpu/drm/display/drm_hdmi_helper.c)的RGB/YUV444计算，148.5MHz像素钟的12bit对应222.75MHz、8bit148.5MHz。222.75仍在225上限内，接近上限只构成对照理由，不是EDID越界或已证信号质量故障。

## 实际单变量过程

用户确认电视菜单正常且方便。通过固定厂商源码store_attr支持的444,8bit,now仅改色深，实际config读回同1080p60/YUV444/8bit/SDR，其他格式相同；用户确认菜单正常、仍有横向遮挡。遮挡独立记录为过扫描待查，不凭8bit改变解释。

用户确认后仅legacy early_suspend_trigger1→等1s→0；无mem/PSCI/WOL，不牵涉eMMC实际深睡恢复。early/late都返回；实际前后格式8bit，HPD1/AVMUTE0/ready1，OSD完成90478→90558。用户明确“黑屏了”。据此**仅改8bit不足以兼容这台电视**；不把它设默认，不继续把12bit当单一已证根因。

原始television-baseline.json、set-8bit.py、运行/run目录包含before/after配置、同boot前后dmesg和legacy元数据；另user-confirmed-black.txt在用户反馈后只读保存。

## 当前停点及恢复

用户黑屏后没有追加模式切换、复位或PHY操作；已请只给电视断电重启，盒子保持上电，等待恢复反馈。当前盒子软件仍8bit（临时、不写启动配置），manual legacy sticky已设置：即使trigger读0，后续完整PM前必须重启清除此状态。原格式是12bit，可通过保留脚本rollback明确恢复，不把attr旧的逗号字符串冒充精确恢复12bit。当前尚未执行rollback或重启。

## 新候选：挂起入口PHY/PLL次序

实际原厂固定源码HDMITX_EARLY_SUSPEND先PLL reset→50us→PLL disable→hdmi_phy_suspend，故在PHY关前有时钟扰动。它与此前失败的“跳过late_resume末尾hw_reset_dbg”是不同阶段。8bit仍黑且稳态寄存器此前可一致，下一应隔离瞬态次序，不重跑被证伪候选。

Linux0061加入默认关闭gxlx2_suspend_phy_first，仅is_meson_gxlx2_cpu + directHDMI + GXL profile + 开关Y时，将同一个hdmi_phy_suspend调用提前到PLL操作前。PLL寄存器/位值及50us、其它early/late/CEC/模式均不改。begin/end日志确认分支，正常所有家族/开关N事件序列与原始相同。主机实际函数64组合GNU89/99通过，其他hdmitx_cntl分支字节等价；59/60等历史数量以当前全补丁检查为准。已入decoder/CI，ARM/线级瞬态/实机结果未验，默认N不构成自动兼容修复。

下一配套新构建后，先默认N正常参考（不反复让电视锁黑），用户可恢复时保持同端点/线/格式，仅Y验证一次legacy显示周期；日志命中+目视正常才可继续配对/真正PM。若仍黑，停止该候选而非叠加延时/新寄存器；再分析恢复时PHY启用早于DWC完整配置的窗口。不能把“输出已开/寄存器终值相同”当成接收端正常锁定。实际新构建尚未部署，本轮不宣称兼容成功。

## 后续本地隔离成功（非0061等价验证）

用户恢复电视并确认正常后，原生PHY0预关闭→同legacy链一次菜单正常；证据见[下一轮](../tv-phy-preoff-20261203/README.md)。预关点在整个handler组前，0061在HDMI handler的AVMUTE之后，二者不等价，不能据此验收0061。当前已从黑屏恢复，旧“等用户恢复”是此轮当时停点，不是最新状态。
