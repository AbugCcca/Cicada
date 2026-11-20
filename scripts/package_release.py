"""Create a source-only distribution; never include a checkout or study data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOP_FILES = {'.gitignore', '.dockerignore', '.env.example', 'README.md', 'README.zh-CN.md',
             'docker-compose.yml', 'Makefile', 'voices.example.json', '上传到GitHub.command', '启动本地千问.command'}
SOURCE_DIRS = {'backend', 'frontend', 'scripts', 'docs', 'examples', 'supabase', '.github'}
EXCLUDED_DIRS = {'.git', '.venv', 'venv', 'node_modules', '.next', 'out', 'coverage',
                 '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', 'data',
                 '.logs', 'tmp', 'dist', '.github-upload', 'sources'}
EXCLUDED_SUFFIXES = {'.pyc', '.pyo', '.sqlite', '.sqlite3', '.db', '.log', '.tsbuildinfo',
                     '.pem', '.key', '.p12', '.pfx', '.mp3', '.wav', '.webm', '.mp4'}
SECRET_PATTERNS = [re.compile(rb'\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{24,}'),
                   re.compile(rb'\bgh[pousr]_[A-Za-z0-9]{30,}'),
                   re.compile(rb'\bgithub_pat_[A-Za-z0-9_]{30,}'),
                   re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')]
BINARY_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.pdf', '.ico'}


def permitted(path):
    if any(part in EXCLUDED_DIRS for part in path.parts):
        return False
    if path.name == '.DS_Store' or path.name == 'voices.json':
        return False
    if path.name.startswith('.env') and path.name != '.env.example':
        return False
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    return path.as_posix() in TOP_FILES or (len(path.parts) > 1 and path.parts[0] in SOURCE_DIRS)


def source_files(root=ROOT):
    files = []
    # Walking only the approved roots avoids even traversing personal data.
    for name in sorted(TOP_FILES | SOURCE_DIRS):
        target = root / name
        if target.is_symlink():
            raise ValueError('不打包符号链接：' + name)
        if target.is_file():
            files.append(target.relative_to(root))
        elif target.is_dir():
            for directory, dirs, names in os.walk(target, followlinks=False):
                dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not (Path(directory) / d).is_symlink()]
                for filename in names:
                    file = Path(directory) / filename
                    relative = file.relative_to(root)
                    if file.is_symlink():
                        raise ValueError('不打包符号链接：' + relative.as_posix())
                    if permitted(relative):
                        files.append(relative)
    return sorted(set(files))


def copy_source(destination, root=ROOT):
    files = source_files(root)
    if not files:
        raise ValueError('没有找到可打包的源码。')
    for relative in files:
        source = root / relative
        if source.stat().st_size > 50 * 1024 * 1024:
            raise ValueError('文件超过 50 MB，请检查：' + relative.as_posix())
        contents = source.read_bytes()
        if source.suffix.lower() not in BINARY_SUFFIXES and any(pattern.search(contents) for pattern in SECRET_PATTERNS):
            raise ValueError('发现疑似密钥，已停止。请检查文件：' + relative.as_posix())
    destination.mkdir(parents=True, exist_ok=False)
    entries = []
    for relative in files:
        source = root / relative
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        entries.append({'path':relative.as_posix(), 'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
    (destination / 'RELEASE-MANIFEST.json').write_text(json.dumps({'version':'0.2.0-local-ai-whiteboard',
        'files':entries, 'excludes':'Credentials, study records/files, dependencies, builds, logs and Git history.'}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return files


def package(output, root=ROOT):
    import tempfile
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    # A fresh path prevents silently replacing an earlier handoff.
    if output.exists():
        raise ValueError('压缩包已存在，请换一个输出文件名：' + str(output))
    with tempfile.TemporaryDirectory(prefix='cicada-source-') as directory:
        source = Path(directory) / 'cicada-app'
        files = copy_source(source, root)
        with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(source.rglob('*')):
                if file.is_file():
                    archive.write(file, file.relative_to(source.parent))
        with zipfile.ZipFile(output) as archive:
            if archive.testzip():
                raise ValueError('压缩包完整性校验失败。')
    return files


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='生成不含私人学习数据的 GitHub 源码包')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        files = package(args.output)
        print('源码包：' + str(args.output.resolve()))
        print('已验证：' + str(len(files)) + ' 个源码/文档/示例/素材文件；压缩包完整性通过。')
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
