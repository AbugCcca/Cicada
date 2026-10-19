#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")" || exit 1
python3 scripts/local_qwen.py "$@"
_cicada_result=$?
read -r -p '按回车关闭窗口…' _cicada_close
exit "$_cicada_result"
