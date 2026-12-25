# 构建缓存消失调查：2026-11-21

构建44763949632与44689624531的compat相同：7f6c3ff9319de72d39dabe4c。切换image/linux及新增显示补丁没有使工具链兼容键失效。

成功任务136132057819的日志记录：2026-11-20 06:58:48 UTC上传完成10887846978字节（10.14GiB），随后报告保存完整state缓存成功。当前公开缓存API只列出ccache、downloads、debs三项，合计2746532431字节（2.56GiB），没有完整state。该单包已超过GitHub默认10GB缓存额度，容量淘汰与现象吻合；实际仓库storage-limit端点要求认证，未直接读取到限额，也未取得逐项淘汰审计。

旧缓存已不存在，当前运行中的构建无法恢复它。不要仅为部署后续缓存策略取消当前任务；取消会跳过旧工作流的保存步骤。

后续工作流增加独立toolchain保底：

- 完整state缺失时才恢复，仍按原compat及明确的previous_compat隔离主机、绝对目录、profile和编译选项。
- 单独保存已安装toolchain与完成的build_host/build_bootstrap印记，不保存目标或安装印记，避免缺失的目标文件被误判为已编译。
- 以保守未压缩大小计，toolchain最多3GiB、完整state最多4GiB；超预算的相应缓存跳过。较小完整state仍可复用，不能声称保留全部中间对象。
- 工具链保底最后保存，使它优先于较旧的大目录留存；下载和ccache策略保持原样。未修改正在运行的任务。

主机检查覆盖真实文件往返、符号链接/执行权限、兼容性拒绝、目标印记拒绝、现有目录保护和容量门限；尚未完成云端真实工具链恢复验证。保底快照不包含未完成主机包的编译目录，失败包可能重编，已安装且印记匹配的主机工具可复用。

参考：https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching

## 在本机重建参考树

旧的同级移植目录已删除。从 `github-CoreELEC` 根目录运行以下命令，从本仓库已有 Git 对象解出 `pins.json` 固定的上游树。参考树放在临时目录，退出后清理。缓存测试会自行准备本次测试的工作树，无需编译镜像。

```sh
(
  set -eu
  set -o pipefail
  ref_dir=$(mktemp -d)
  trap 'rm -rf -- "$ref_dir"' EXIT
  pin=$(python3 -c 'import json; print(json.load(open("e900-port/pins.json"))["coreelec"])')
  git archive "$pin" | tar -xf - -C "$ref_dir"
  E900_CE_REFERENCE="$ref_dir" python3 e900-port/tests/check-build-cache.py
)
```

浅克隆若缺少该提交，先获取 `pins.json` 固定的上游提交。需要已应用适配补丁的测试按 Actions 使用 `build.sh prepare` 后的工作树，详见[构建工作流](../../.github/workflows/e900-coreelec.yml)。
