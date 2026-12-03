# 板级DTS唯一维护入口

板级配置只手工修改`boards/gxlx2_p291_1g_e900v21c.dts`。

本次构建失败根因：该DTS已将PSCI suspend state改为实测`0x10000`，但旧`patches/linux/0003-e900v21c-usb-board.patch`未同步，实际内核仍继承P212的`0x20000`。`validate-board.py`正确阻止了该产物；不删除或放宽其断言。

当前链路：

```text
boards/gxlx2_p291_1g_e900v21c.dts（唯一手写板文件）
  → generate-board-patch.py:render
  → install-patches.py:patch_content
      ├─ 实际写入独立构建树的0003补丁
      ├─ profile安装manifest的SHA256
      └─ build-cache.py的状态缓存键
  → 顺序打补丁后的内核DTS
  → ARM构建DTB
  → validate-board.py校验产物
```

仓库中的0003仍保留为方便审阅的生成副本，并提供固定上游Makefile登记hunk。**它的DTS hunk不再作为实际安装或缓存的输入**。维护者可以运行`generate-board-patch.py`更新审阅副本；忘记运行不再使构建漏掉DTS修改。

为兼容已有补丁历史，render会从维护DTS逆向移除0049(WOL)/0050(SDIO)的准确变更，再生成0003；构建仍按顺序重新应用这两项。无法精确逆向时立即报错，不悄悄产出重复属性。修改这两个历史功能范围时须一并审查分层生成契约；其它板字段无需手动同步0003。

检查：

- `check-board-source.py`故意使生成副本的PSCI值过期，确认实际生成和缓存不受影响；随后只改唯一DTS，确认实际输入/缓存一起变化，工具链兼容键不变。
- `check-local.py`使用同一个render所得补丁应用到固定源码；剥除两层可选诊断hunk后，最终板文件必须与维护DTS逐字相同。
- CLI生成器另对固定上游Makefile SHA及实际应用结果校验。
- 原有最终DTB检查保留，ARM构建后的实际二进制仍须通过。主机检查不替代DTB实编或PM实测。

## 长编译前的真实DTB预检

`check-board-preflight.py`在Actions拉取固定源码fixture后立即作为独立步骤执行，先于整个主机测试组和`Compile selected target`。固定版本的19个DTS/include依赖全部按Git对象和SHA256取得；重新创建临时树，应用本轮实际选定板级补丁（含可选VDIN/source_trace），主机编译器预处理，再用dtc真正编译DTB，最后调用同一个`validate-board.validate`执行全部板级属性检查。

本机已测试普通模式与VDIN/source_trace同时开启，均通过；单轮约1秒，不需要ARM工具链。反例将有效板级override改回`0x20000`，重新编译真实DTB，确认以原BL31断言失败。主机DTB产物不是最终ARM构建产物，不能拿其哈希代替发布DTB。

Actions增加host `device-tree-compiler`，未改编译器依赖脚本或工具链兼容键。源码取得仍需网络/缓存；不承诺整个任务从启动到检查只需1秒。完整ARM模块符号、链接及硬件问题仍只能由后续构建/实机发现；预检不虚称能覆盖所有编译错误。

这次生成补丁只新增此前漏掉的PSCI override。兼容缓存仍复用；内核板补丁变化需要重新构建linux及相关模块安装状态。不要重跑旧commit的Actions期待获得修复，须从包含本次提交的新源码启动构建。未改盒子或触发新休眠。

## eMMC频率同源与内部/AML派生（2026-12-03）

本板50/25/50MHz对照已复现CRC的频率相关性，采用25MHz保守余量。唯一维护值为上述DTS的`E900_EMMC_MAX_HZ`，generic parent的max-frequency与vendor child的f_max引用同一宏。USB默认仍disabled；在内部/AML显式启用时继承该cap，Wi-Fi/SD频率不变。

`make-emmc-probe-dtb.py`从本轮编译DTB取父子相等值，记录frequency及frequency_source；不再把新25MHz改回50。`build-aml-image.py`调用相同helper，不另立默认。仅精确旧上游200/100MHz继承对保留历史50转换策略，并标legacy，不能用旧镜像打包冒充新策略。

早期`check-board-preflight.py`真实编板并执行raw-ro/mpt-ro/mpt-rw三种派生，验证25/25；故意注入仅child50的DTB，validator和converter都拒绝，原PSCI负例也保留。最终ARM产物校验仍要求25/25。该检查先于昂贵ARM编译。缓存状态由维护DTS自动改变，Linux/media失效，兼容工具链保留。

实机热态限速读写通过不是新25MHz冷启动/PM通过，见[证据与待验](evidence/emmc-frequency-20261203/README.md)。
