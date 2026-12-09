# A4-07 状态保存：按用户要求跳过后续工作

后续已恢复此项并完成白盒补审，见[A4-07 补审](A4-07-CACHE-RESTORE-REVIEW.md)。以下保留暂停时的交接状态。

2026-12-09，基准b1746cd00b。用户要求保存当前状态、跳过当前工作并推进下一项。本条只记录已完成结果，不继续实验，不标A4整体完成。

已完成：实际DVLL恢复函数的24组软件序列复现了“保存vd1_on_backup，却按已关闭的cur_vd1_on恢复”的问题；候选使用backup后恢复原软件状态。四段实际LUT拷贝片段共64组通道组合，原版8组红有/蓝空输入触发预期ASan错误，蓝通道独立更新被忽略；候选纠正蓝指针条件后通过。这些是主机合成边界，不是本机崩溃或黑屏证据。

产物均在[证据目录](../evidence/a4-07-cache-restore-20261209/)：audit-cache.py、actual-cache.c、model.json、dvll-trace.txt、lut-results.json；candidate-dvll.diff和candidate-lut.diff仅供审查，未加入patches/linux、未启用、未部署。前两批PQ/WB候选也保持未启用。

尚未完成：实际调用者是否满足触发条件；完整矩阵/LUT函数与真实RDMA提交；reload(NULL)对当前指针/备份身份的影响；TXLX原位缩放在重复reload时的行为；OSD影子缓存到硬件的交接；完整ARM编译和实机确认。不要恢复后直接按这些候选改设备或将其当成当前黑屏根因。

转到总表下一阶段A5-01：OSD设备匹配、寄存器表与CPU分支。A1/0067独立实测顺序不变，未有设备操作或默认行为改动。
