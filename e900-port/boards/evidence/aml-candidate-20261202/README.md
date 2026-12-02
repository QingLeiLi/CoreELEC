# AML候选：来源与已验证范围

2026-12-02。用户唯一已构建提交68570169b9e64f224c8eddcce1330458ca454edd已足够，无需再构建内核。

- Actions46845869682成功，artifact15596110815；ZIP SHA256 03905b3aed4567c930c387ac84922ca1a3f73521353c387ef1f19ee1d288b489，与GitHub API digest一致。
- 成套Image/uInitrd/SYSTEM/DT来自该run；Image含0059，init具有源级post-sysroot钩子；没有混用297内核/系统。
- AML文件E900V21C-INTERNAL-CANDIDATE-NOT-VERIFIED.img，SHA256及组件见manifest.json。实际pack→check→unpack后所有非配置组件字节一致。
- raw boot装入三个互不重叠的RAM区，分区余520192字节；每个slot读回一致。环境从固定公开BL33默认值生成，没有复制设备环境、MAC、授权或凭据；合法多行irremote_update原样保留。
- bootfiles为512MiB FAT，data为4626317312字节ext4，转换Android sparse再展开散列一致；SYSTEM/各文件FAT回读一致。当前使用已写入本机的WOL前缀加原底包尾段，完整组件与先前读回一致，最终WOL验收仍待完成。
- 单独filesystem-result采用旧297内容仅验证文件系统格式，不是可刷镜像。旧297内核通过USB文件RO loop挂载新FAT、嵌套SYSTEM和完整data，root:root/仅lost+found，eMMC写统计0；具体见filesystem-hardware-filesystem-result.json。

未验证：受控0059真实枚举、内部root读写/独立启动、Windows无key导入与sparse烧入、实际线刷后MPT布局、SD/USB救援及更新。候选不是正式交付，NOT_READY标记保留。本证据无eMMC写入；不能用离线容器成功替代实机验收。

## 当前候选v3（替代v2，未刷）

同一685成套ARM产物，仅离线sparse编码改为显式FILL(0)，避免DONT_CARE保留旧内容；manifest-v3.json/tools-v3.log记录新的真实AML往返。v2仅保留开发证据，不作为下一轮写入输入。新零块定义不要求重新编译内核；Windows实际FILL烧入仍待验。

安装器默认只读预检已在a56cdc03通过，三个组件摘要/所有chunk及17分区/设备号/USB恢复系统均吻合，有线IPv4 .11存在；未打开写目标。最终预检和脚本摘要另附device-preflight-v3.json与installer-provenance.json。下一步写入授权仍待回复。
