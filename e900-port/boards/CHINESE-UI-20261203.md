# 简体中文预装与蓝牙提示

## 原因与当前实现

原E900镜像没有内置`resource.language.zh_cn`。CoreELEC设置插件自带中文翻译，不等于Kodi系统语言插件已安装；系统语言列表依赖已安装或软件仓库能提供的语言资源。

现已把Kodi 21 / Omega官方`resource.language.zh_cn` **11.0.105**原包保存在`vendor/kodi/`，构建前核对SHA256，离线展开到最终SYSTEM，并在Kodi系统addon manifest登记。安装不依赖盒子访问插件仓库，不更改用户已有语言/皮肤/字体偏好。元数据和原始下载地址随镜像保存在`/usr/share/e900/language-zh-cn.json`。

`language-image.py`在SquashFS生成前检查资源完整、addon身份/Unicode标志、自带Arial字体和manifest；可重复执行，不重复登记。支持现有仅含hwdb的旧image hook升级。语言包属于image overlay，不要求重编内核或工具链。

界面名称使用官方的 **Chinese (Simple)**，不一定直接显示“中文”。新镜像启动后选择：

`Settings → Interface → Regional → Language → Chinese (Simple)`

固定Kodi源码`acc0fc66bc6af69c31a93c5d17e36900343263b7`自带`media/Fonts/arial.ttf`，已核查其cmap覆盖“中文蓝牙配对遥控器”等常用字，Estuary提供Arial字体集，中文插件声明`unicodefont=true`。若使用自定义皮肤出现方框，可在`Interface → Skin → Fonts`选择Arial；本改动不强制修改已有皮肤或字体设置，实际电视渲染待验。

## 蓝牙设置插件

基于当前CE固定`service.coreelec.settings`源码`e579bf72b6ec27871e05c2b926fe05c070496c0b`，settings/0001补丁将原来写死英文的PIN/数字码输入、配对确认、授权、连接/断开通知及文件传输标题接入语言资源。新增中英双语文本；常见BlueZ具名错误使用中文解释，未知错误保留完整详情。数字码仍按六位显示，前导零保留；对方输入与本机输入的提示分别说明。

配对弹窗重新分开代码/辅助文字/进度条位置，避免原行高与间距重叠。保持原BlueZ调用、输入返回类型和确认逻辑；没有借UI修改控制器策略。已验证设备名仍按Python3 Unicode字符串传递，没有额外编码/解码改动。

settings补丁变化只使`CoreELEC-settings`软件包缓存失效。官方语言zip/镜像覆盖变化只影响最终镜像组装。未改变usb-build.options，避免因该项顺带触发linux/media重编。

## 现有系统手工安装

若暂不构建，也可以使用同一官方ZIP：

`vendor/kodi/resource.language.zh_cn-11.0.105.zip`

在Kodi选`Add-ons → Install from zip file`安装，再到语言列表选择`Chinese (Simple)`。此步骤只安装Kodi中文资源；新增蓝牙提示翻译须随新构建的CoreELEC设置插件一起更新。当前没有远程安装、重启Kodi或切换用户语言。

## 验证边界

已通过：原补丁应用、Python语法、真实配对回调本地化与前导零、翻译格式占位符、弹窗行不重叠、资源损坏拒绝、manifest幂等、旧hook迁移、实际CE镜像覆盖复制、全补丁/installer检查和兼容缓存保留。

待验：完整image构建、新系统语言列表、实际中文字体和蓝牙弹窗显示。新构建使用`decoder` profile和`image`目标；仅构建linux不会带入语言与设置插件。

## 组合镜像钩子测试环境修正

用户CI报告`check-hwdb-image.py`缺`repo/scripts/e900-language-image.py`。原因是测试仅复制旧hwdb helper，却执行新增语言登记后的完整hook；macOS在Linux专属段之前退出，原测试没有本地覆盖这一组合。实际installer overlay已提供脚本，本次不修改生产镜像钩子或降低检查。

测试现在通过`installer.image_overlay_files('decoder')`统一准备脚本和中文资源，提供合成字体/manifest，在所有主机执行完整未改shell hook两次；仅用替身替换外部systemd-hwdb工具，实际language/hwdb Python helper均运行，检查中文登记唯一及数据库结果。macOS通过后，Linux CI仍额外用真实systemd生成、原生libsystemd查询和unit条件验收；本机通过不冒充Linux真实工具通过。本修正只改测试/文档，不要求清理内核或工具链缓存。
