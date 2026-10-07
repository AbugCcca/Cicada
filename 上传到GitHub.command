#!/bin/bash
# Finder provides a minimal PATH; include standard Homebrew locations.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo '请先安装 Python 3，再重新双击。'
  read -r -p '按回车关闭…' _cicada_close
  exit 1
fi
python3 scripts/github_upload.py "$@"
_cicada_result=$?
if [[ "$*" != *"--dry-run"* ]]; then
  read -r -p '按回车关闭窗口…' _cicada_close
fi
exit "$_cicada_result"
