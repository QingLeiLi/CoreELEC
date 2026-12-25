#!/usr/bin/env python3
"""Archive reproducible port sources and local materials, without touching hardware.

This is an inventory/archive tool, NOT an AML image generator or installer.
Local archives contain private recovery data and must not be published wholesale.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import shutil
import subprocess
import tarfile


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args]).decode().strip()


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=pathlib.Path,
                        help='New archive directory; must not already exist')
    args = parser.parse_args()
    repo = pathlib.Path(__file__).resolve().parents[2]
    port = repo/'e900-port'
    local = port/'local'
    if git(repo, 'status', '--porcelain', '--untracked-files=no'):
        raise SystemExit('Commit tracked edits before capturing a source baseline')
    tracked = git(repo, 'ls-files', '-z').split('\0')
    # New port source files must not silently disappear from the snapshot.
    untracked = git(repo, 'ls-files', '--others', '--exclude-standard', 'e900-port')
    if untracked:
        raise SystemExit('Commit new e900-port files before archiving')
    output = args.output.resolve()
    archive_root = local/'E900V21C-交付归档'
    if output.exists() or output == repo or (repo in output.parents and archive_root not in output.parents):
        raise SystemExit('Use a new output directory outside the repository or under e900-port/local/E900V21C-交付归档')
    output.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(output.parent).free < 3 * 1024 ** 3:
        raise SystemExit('At least 3 GiB free space required')
    output.mkdir()
    manifest = dict(schema=1, created_at=datetime.datetime.now().astimezone().isoformat(),
                    source_commit=git(repo, 'rev-parse', 'HEAD'),
                    branch=git(repo, 'branch', '--show-current'),
                    release_status='NO_FINAL_AML_IMAGE', complete=False,
                    pins=json.loads((repo/'e900-port/pins.json').read_text()),
                    running_reference='build297; runtime overrides and WOL BL differ from original image',
                    pending_hardware_validation='PM fixes through 60de21da8a',
                    private_archive=True, files=[], missing=[])

    def record(path, original, role, eligibility):
        manifest['files'].append(dict(path=str(path.relative_to(output)),
            original=str(original), bytes=path.stat().st_size, sha256=digest(path),
            role=role, new_machine_use=eligibility))

    def copy(source, dest, role, eligibility='reference_only'):
        if not source.is_file():
            manifest['missing'].append(dict(original=str(source), role=role))
            return
        target = output/dest
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        record(target, source, role, eligibility)

    guide = repo/'e900-port/device-guides/E900V21C-GXLX2'
    for name in tracked:
        source = repo/name
        if name.startswith(str(guide.relative_to(repo))+'/') and source.is_file():
            copy(source, '01-手册/'+str(source.relative_to(guide)), 'installation/documentation')

    def archive(dest, names, role):
        target = output/dest
        target.parent.mkdir(parents=True, exist_ok=True)
        members = []
        with tarfile.open(target, 'w:gz', dereference=False) as stream:
            for name in sorted(names):
                source = repo/name
                if source.is_file():
                    stream.add(source, arcname=name, recursive=False)
                    members.append(dict(path=name, sha256=digest(source), bytes=source.stat().st_size))
        record(target, 'git:'+manifest['source_commit'], role, 'reference_only')
        index = target.parent/(target.name+'.members.json')
        index.write_text(json.dumps(members, ensure_ascii=False, indent=2)+'\n')
        record(index, 'git:'+manifest['source_commit'], role+' member inventory', 'reference_only')

    source_names = [n for n in tracked if
        (n.startswith('e900-port/') and not n.startswith('e900-port/boards/evidence/'))
        or n in ('AGENTS.md', '.github/workflows/e900-coreelec.yml')]
    archive('02-源码/port-source.tar.gz', source_names, 'tracked port source/workflow/docs/tests')
    archive('03-证据/evidence.tar.gz',
            [n for n in tracked if n.startswith('e900-port/boards/evidence/')],
            'raw development evidence, including unsuccessful experiments')

    materials = guide/'本地刷机材料'
    for name in ('E900V22E-YYFROM.img', 'android_tv_e900v22e_e900v22d_s905l3b.tar.xz'):
        copy(materials/'01-Android'/name, '04-已用工具和底包/'+name,
             'known-working Android transition firmware; review bundled per-device license',
             'android_transition_only_identity_review_required')
    for name in ('USB_Burning_Tool_v2.1.2.zip', 'Term-1.0.70.apk'):
        copy(materials/'02-工具'/name, '04-已用工具和底包/'+name, 'used installation tool', 'tool')
    platform = materials/'02-工具/Mac-platform-tools-37.0.2'
    if not platform.is_dir():
        manifest['missing'].append(dict(original=str(platform), role='ADB tools directory'))
    for source in sorted(platform.rglob('*')):
        if source.is_file():
            copy(source, '04-已用工具和底包/Mac-platform-tools-37.0.2/'+str(source.relative_to(platform)),
                 'ADB platform tool', 'tool')
    for source in (port/'aml-burn-work/tools/aml_image_v2_packer', local/'tools/gxlimg/gxlimg'):
        copy(source, '04-已用工具和底包/'+source.name, 'local packaging tool; host/platform specific', 'tool')

    build297_archive = archive_root/'20261202-c8586ba37d'
    for name in ('e900-Image297', 'e900-uInitrd297', 'SYSTEM297', 'e900-dtb297',
                 'e900-dtb297-suspend10000', 'boot297.script', 'provenance.json'):
        copy(build297_archive/'05-运行基准'/name, '05-运行基准/'+name, 'build297 running reference; NOT a release installer')
    for folder in ('wol-live-write-20261201', 'wol-offline-v4-packed', 'android-audit-20261201'):
        base = build297_archive/'06-私有恢复与BL研究'/folder
        if not base.is_dir():
            manifest['missing'].append(dict(original=str(base), role='private recovery directory'))
        for source in sorted(base.rglob('*')):
            if source.is_file():
                copy(source, '06-私有恢复与BL研究/'+folder+'/'+str(source.relative_to(base)),
                     'device-specific bootloader audit/recovery; NEVER clone to other boxes', 'forbidden')
    for source in sorted((materials/'01-Android/license').glob('*')):
        if source.is_file():
            copy(source, '06-私有恢复与BL研究/Android-license/'+source.name,
                 'original license configuration; private, per-device identity review', 'forbidden')

    readme = output/'README.md'
    readme.write_text('''# E900V21C 构建与交付归档

先读 [总览与大纲](01-手册/交付与构建/00-总览与大纲.md)。

新用户交付：固定版本源码＋已验完整CoreELEC AML＋简短刷机说明；最终AML尚待产出。
本目录是开发归档，Android/FTP/ADB/USB过程不作为新用户必经步骤。
**尚无通过验收的完整 CoreELEC AML 包；05 是运行参考，06 是本机私有恢复资料，均不得当作其他机器线刷镜像。**

- 01：成功操作手册、源码/构建/AML集成方案和发布验收。
- 02：适配源码、补丁、测试、工作流和文档快照；完整上游按 pins 拉取。
- 03：原始开发证据；失败实验只在证据层保留。
- 04：已经用过的 Android 底包和工具，不含实验系统镜像。原压缩包含 license，复制到其他机器前审查身份配置。
- 05：build297 配套运行参考；没有包含最新 PM 修复，也不包含完整运行 storage 覆盖状态。
- 06：本机 BL 备份、回退、已写候选和审阅，不分发，不自动刷其他机器。

manifest.json 记录源提交、固定上游、文件来源、大小和 SHA256；missing 非空时归档并不完整。
该归档整体含私有材料，禁止整体公开。原厂完整备份仍保留在原 IPTV/backup 目录，未删除或移动。
''')
    record(readme, 'generated', 'archive entry and safety boundaries', 'documentation')
    manifest['complete'] = not manifest['missing']
    (output/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(dict(output=str(output), files=len(manifest['files']),
                         missing=manifest['missing'], source_commit=manifest['source_commit']),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
