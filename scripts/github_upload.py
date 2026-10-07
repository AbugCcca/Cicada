"""First GitHub upload from an isolated source-only snapshot, via official gh CLI."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from package_release import ROOT, copy_source


def run(arguments, cwd=None, capture=False):
    return subprocess.run(arguments, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None)


def initialize(snapshot, name, email):
    run(['git', 'init', '-b', 'main'], snapshot, capture=True)
    run(['git', 'config', 'user.name', name], snapshot)
    run(['git', 'config', 'user.email', email], snapshot)
    run(['git', '-c', 'core.excludesFile=/dev/null', 'add', '--all'], snapshot)
    run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false',
         'commit', '-m', 'Cicada v0.1.0: companion-led learning interface'], snapshot, capture=True)


def main():
    parser = argparse.ArgumentParser(description='上传当前源码的干净副本；不包含用户数据')
    parser.add_argument('--dry-run', action='store_true', help='仅本地生成并提交副本，不登录或上传')
    args = parser.parse_args()
    if not shutil.which('git'):
        raise ValueError('未找到 Git。请在终端运行 xcode-select --install，再重新双击。')
    if not args.dry_run and not shutil.which('gh'):
        raise ValueError('未找到 GitHub CLI。请先安装：https://cli.github.com/ ，再重新双击。')
    repo = ''
    if not args.dry_run:
        status = subprocess.run(['gh', 'auth', 'status', '--hostname', 'github.com'],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if status.returncode:
            print('首次使用需要登录 GitHub。请按浏览器提示完成授权。', flush=True)
            run(['gh', 'auth', 'login', '--hostname', 'github.com', '--git-protocol', 'https', '--web'])
        user = json.loads(run(['gh', 'api', 'user'], capture=True).stdout)
        print('当前 GitHub 账户：' + user['login'])
        repo = input('新仓库名称 [cicada]：').strip() or 'cicada'
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', repo) or repo.endswith('.git'):
            raise ValueError('仓库名称请使用英文字母、数字、横线、下划线或点，不要填写网址。')
        full_name = user['login'] + '/' + repo
        print('即将创建并上传：' + full_name)
        visibility = input('选择仓库可见性：回车=私有；输入 public=公开：').strip().lower()
        if visibility not in ('', 'private', 'public'):
            raise ValueError('可见性输入无效。请重新运行，回车使用私有仓库。')
        visibility = '--public' if visibility == 'public' else '--private'
        identity = (user['login'], str(user['id']) + '+' + user['login'] + '@users.noreply.github.com')
    else:
        identity = ('Cicada local verification', 'local-verification@example.invalid')
    snapshot = ROOT / '.github-upload' / ('source-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    files = copy_source(snapshot)
    initialize(snapshot, *identity)
    print('干净源码副本：' + str(snapshot))
    print('包含 ' + str(len(files)) + ' 个文件；密钥、数据库和私人课件已排除。', flush=True)
    if args.dry_run:
        print('本地检查通过：已生成 Git 提交，没有登录、创建仓库或上传。')
        return
    run(['gh', 'auth', 'setup-git', '--hostname', 'github.com'])
    run(['gh', 'repo', 'create', full_name, visibility, '--source', str(snapshot),
         '--remote', 'origin', '--push', '--description', 'Cicada 蝉语 · 虚拟伙伴陪伴的专业语言学习助手'])
    print('\n上传成功：https://github.com/' + full_name)
    print('这个源码副本已绑定 GitHub，可用于后续 Git 操作；原工程和学习数据没有改变。')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
        print('\n操作停止：' + str(error), file=sys.stderr)
        print('源码副本会保留。若创建仓库成功但推送失败，可按上传说明在副本中重试 git push。', file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。原工程和数据没有改变。')
        sys.exit(1)
