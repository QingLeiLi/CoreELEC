# AML版本无关输入与真实往返证据

日期2026-12-02。只读本地文件/构建准备，无设备操作、无eMMC写入、无正式CoreELEC AML。

- inputs-original.json：原清单原样归档；其中相对路径以原目录 ../aml-burn-work 为基准，不以本证据目录为基准。
- prepared-manifest.json：真实2.6.6 packer检查/解包/重打包/再解包，10组件内容一致，四CE文件暂存。来源是build297/Actions46262246099/d124f216d4ad16ed389f4a4a733edb5d942d7d63，不含后续PM修复，不拿它当新固件验收。
- 实际输出保留于IPTV/CoreELEC-E900V21C/aml-burn-work/prepared-build297-manifest-20261202；内含Android往返镜像，不可当CE烧录包。

主机测试check-aml-inputs.py覆盖正常绑定、禁止覆盖、跨run、DTB/文件改动、角色缺失以及legacy参数混用；未覆盖内部启动或真实烧录。

下一阻断：CE eMMC可写控制器、真实MPT/env布局、内部启动/存储挂载、身份及救援策略。完整AML尚未生成，final_burn_image=null。
