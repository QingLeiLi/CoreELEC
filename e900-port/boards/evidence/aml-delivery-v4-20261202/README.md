# AML v4导入验收包已整理

用户要求先制作AML线刷包，后续用晶晨工具导入。2026-12-02本地整理于`/Users/lql/Downloads/E900V21C-CoreELEC-AML-v4-20261202`，未访问或改动盒子。

主文件`CoreELEC-E900V21C-GXLX2-1G-8G-68570169-AML-v4-TEST.img`，290722280字节，SHA256 b88ae04561e550af35affffa72a05bd88243d25fc64624be6947271b5ff05386。它来自前述v4真实AML容器pack/check/unpack，未改名为正式已验固件。仅匹配已收敛的GXLX2/P291/1GB/8GB主板。

配套source81ae0f678a79归档、build-manifest、delivery-manifest、SHA256SUMS、USB_Burning_Tool_v2.1.2.zip及中文导入/首次烧录验收说明。源码是git archive跟踪文件，不含忽略目录里的私有eMMC/ENV备份、license及Android大镜像；上游固定源码通过pins与构建入口取得。OS来自68570169/run46845869682，离线打包修正另有源码提交。

下一步Windows工具导入/解析即可，不要求立刻接盒子或烧写。该候选公共默认ENV及全包FILL sparse、烧后MPT仍需真正线刷；不能把本机分阶段最小ENV安装当作全包线刷已验。擦除选项未实测固定，说明中明确不照搬Android底包参数、不复制MAC授权/覆盖秘钥。
