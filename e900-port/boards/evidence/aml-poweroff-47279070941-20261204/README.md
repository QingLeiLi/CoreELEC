# 最新系统＋关机WOL BL：完整AML已生成，待用户线刷

2026-12-04。用户要求准备线刷包，并明确不新增选项、先查找以前的整合脚本。已找到并复用 `scripts/build-aml-image.py`，补充无参数入口，没有重写另一套打包器、没有新增 Actions 或 CLI 选择选项。历史有参模式仍兼容。

实际运行 `python3 e900-port/scripts/build-aml-image.py` 成功，系统来源为 Actions47279070941 / 6d778b770a，打包器源码d4d46b43b870。输出：

```
/Users/lql/Downloads/E900V21C-CoreELEC-AML-47279070941-20261204-230237/
CoreELEC-E900V21C-6d778b77-POWEROFF-WOL-TEST.img
```

目录内有对应源码快照、烧录工具2.1.2、SHA256SUMS、build/delivery manifest、中文说明和独立恢复用安卓原包。没有访问或修改盒子，当前eMMC旧BL仍不变。本包尚未Windows导入/烧录，不能标正式验证通过。

## 固定流程

选择 `cloud-artifacts/<run>/unpacked/export/decoder` 中最新完整 image；同次 Image/uInitrd/SYSTEM/board输入绑定run/commit。使用固定Android底包，在本地提取BL30/BL301，应用关机WOL源码、加密并封装，再复用原AML分区/文件系统/ENV/容器流程。工具/Python环境首次复制至项目tools后可重复使用，不依赖临时目录。

BL2、BL31、BL33保持固定底包原字节；BL30/BL301解密明文须匹配已审阅的固定hash。gxlimg的AES key/IV有随机性，重新封装不能只与某次ciphertext SHA比较：新前缀由真实extract/decrypt核对明文与保留阶段，报告记录本轮真实密文摘要。已运行实际stage定位后的bl30/bl301/bl31/bl33变异拒绝检查，不能把FIP头部padding变异误记作可执行代码变异。[检查范围](local-validation.txt)。

## 本次确认与未确认

- AML pack/check/unpack全部组件一致；FAT文件读回、raw槽读回、sparse显式FILL与展开比对、干净ext4标签/features/root owner通过。
- 新系统已在当前盒子做过内部增量软启动，但这不证明新完整AML的公共ENV/干净data首次启动。
- 本AML确实包含关机WOL实验BL。内核参数仍默认N，先验普通启动/网络后，维护者再开启并做静默关机/Magic对照；不把“有BL”当实机WOL通过。
- 未把账号、蓝牙bond、Wi-Fi密码、当前机器ENV/MAC/HDCP等私有状态复制到新系统；恢复用原厂压缩包独立存放，其license不作为新CoreELEC包的keys。
- 完整Windows线刷会重建data并更换BL/ENV；需要用户自行执行并反馈。本轮未提供任何自动设备写入动作。

实际文件摘要见 [SHA256SUMS](SHA256SUMS)、[打包清单](build-manifest.json)、[交付清单](delivery-manifest.json)、[BL回读](bl-roundtrip.json)。适用本项目确认的GXLX2/P291/1GB/8GB；不能按同壳机型泛化。
