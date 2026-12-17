#!/usr/bin/env bash
# 在攻擊端工作站執行解題腳本（講師專用）。用法：solutions/run.sh [exploit.py 參數]
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile tools run --rm --no-deps -T -v "$PWD/solutions:/solutions:ro" toolbox python3 /solutions/exploit.py "$@"
