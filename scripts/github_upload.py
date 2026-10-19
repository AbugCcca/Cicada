"""Publish a clean source snapshot; update existing repositories without rewriting history."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from package_release import ROOT, copy_source

COMMIT_MESSAGE = 'Cicada: local Qwen3, API connections and interactive whiteboards'


def run(arguments, cwd=None, capture=False):
    return subprocess.run(arguments, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None)


def commit(snapshot, name, email):
    run(['git', 'config', 'user.name', name], snapshot)
    run(['git', 'config', 'user.email', email], snapshot)
    run(['git', '-c', 'core.excludesFile=/dev/null', 'add', '--all'], snapshot)
    if not run(['git', 'diff', '--cached', '--name-only'], snapshot, capture=True).stdout.strip():
        return False
    run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false',
         'commit', '-m', COMMIT_MESSAGE], snapshot, capture=True)
    return True


def initialize(snapshot, name, email):
    run(['git', 'init', '-b', 'main'], snapshot, capture=True)
    commit(snapshot, name, email)


def overlay(snapshot, checkout):
    """Keep remote-only files; never follow remote symlinks or replace its Git history."""
    files = [p for p in snapshot.rglob('*') if p.is_file()]
    for source in files:
        target = checkout / source.relative_to(snapshot)
        for part in (target, *target.parents):
            if part == checkout.parent:
                break
            if part.is_symlink():
                raise ValueError('远程包含符号链接，停止覆盖：' + str(target.relative_to(checkout)))
        if target.exists() and not target.is_file():
            raise ValueError('远程路径类型冲突：' + str(target.relative_to(checkout)))
    for source in files:
        target = checkout / source.relative_to(snapshot)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def repository_name(value):
    value = value.strip().removeprefix('https://github.com/').removesuffix('.git').rstrip('/')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', value):
        raise ValueError('请填写 GitHub 仓库网址或 用户名/仓库名。')
    return value


def main():
    parser = argparse.ArgumentParser(description='上传干净源码；保留原仓库历史和学习数据')
    parser.add_argument('--dry-run', action='store_true', help='仅生成本地提交，不联网或上传')
    parser.add_argument('--repo', help='现有 GitHub 仓库：用户名/仓库名或 HTTPS 网址')
    parser.add_argument('--new', action='store_true', help='明确创建新仓库，默认私有')
    args = parser.parse_args()
    if args.dry_run and (args.repo or args.new):
        raise ValueError('--dry-run 仅离线验证，不与 --repo 或 --new 混用。')
    if not shutil.which('git'):
        raise ValueError('未找到 Git。请先安装 Xcode Command Line Tools。')
    if not args.dry_run and not shutil.which('gh'):
        raise ValueError('请先安装 GitHub CLI：https://cli.github.com/')
    target_file = ROOT / '.github-upload' / 'target.json'
    if not args.dry_run:
        status = subprocess.run(['gh', 'auth', 'status', '--hostname', 'github.com'],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if status.returncode:
            print('需要登录 GitHub，请在浏览器完成授权。', flush=True)
            run(['gh', 'auth', 'login', '--hostname', 'github.com', '--git-protocol', 'https', '--web'])
        user = json.loads(run(['gh', 'api', 'user'], capture=True).stdout)
        print('当前 GitHub 账户：' + user['login'])
        saved = json.loads(target_file.read_text()).get('repo', '') if target_file.exists() else ''
        default = saved or user['login'] + '/Cicada'
        full_name = repository_name(args.repo or input('仓库网址或名称 [' + default + ']：') or default)
        if args.new:
            visibility = input('新仓库可见性：回车=私有；public=公开：').strip().lower()
            if visibility not in ('', 'private', 'public'):
                raise ValueError('可见性无效。')
        else:
            info = json.loads(run(['gh', 'repo', 'view', full_name, '--json', 'nameWithOwner,defaultBranchRef,isPrivate'], capture=True).stdout)
            full_name = info['nameWithOwner']
            branch = (info.get('defaultBranchRef') or {}).get('name')
            if not branch:
                raise ValueError('现有仓库没有默认分支；请先创建初始提交。')
            print('更新现有仓库：' + full_name + '；保留历史及当前可见性。')
        identity = (user['login'], str(user['id']) + '+' + user['login'] + '@users.noreply.github.com')
    else:
        identity = ('Cicada local verification', 'local-verification@example.invalid')
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    snapshot = ROOT / '.github-upload' / ('source-' + stamp)
    files = copy_source(snapshot)
    print('干净源码副本：' + str(snapshot))
    print('包含 ' + str(len(files)) + ' 个文件；密钥、数据库、私人课件和模型权重已排除。', flush=True)
    if args.dry_run:
        initialize(snapshot, *identity)
        print('离线检查通过；没有登录、创建仓库或上传。')
        return
    if args.new:
        initialize(snapshot, *identity)
        run(['gh', 'repo', 'create', full_name, '--public' if visibility == 'public' else '--private',
             '--source', str(snapshot), '--remote', 'origin', '--push',
             '--description', 'Cicada 蝉语 · 虚拟伙伴陪伴的专业语言学习助手'])
    else:
        checkout = ROOT / '.github-upload' / ('update-' + stamp)
        run(['gh', 'repo', 'clone', full_name, str(checkout), '--', '--single-branch', '--branch', branch])
        overlay(snapshot, checkout)
        changed = commit(checkout, *identity)
        if changed:
            # Use gh only for this push; do not modify global credential helpers.
            run(['git', '-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential',
                 'push', 'origin', 'HEAD:refs/heads/' + branch], checkout)
        else:
            print('远程已是最新版，无需新建提交。')
        expected = run(['git', 'rev-parse', 'HEAD'], checkout, capture=True).stdout.strip()
        actual = run(['git', '-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential',
                      'ls-remote', 'origin', 'refs/heads/' + branch], checkout, capture=True).stdout.split()[0]
        if expected != actual:
            raise ValueError('远程已变化，请重新更新；本次没有强制覆盖。')
        print('已核对远程提交：' + expected)
    target_file.write_text(json.dumps({'repo': full_name}, indent=2) + '\n')
    print('\n上传成功：https://github.com/' + full_name)
    print('原工程、课程和学习记录保持不变；再次双击可更新同一仓库。')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        print('\n操作停止：' + str(error), file=sys.stderr)
        print('源码副本已保留。请解决登录、网络或分支权限后重新运行；不会强制推送。', file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。原工程和数据没有改变。')
        sys.exit(1)
