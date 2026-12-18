#!/usr/bin/env bash
# 端對端測試。用法：tests/run.sh vulnerable|patched
# 會以 SSO_CAPTCHA=false 與指定模式重啟 sso、acade、space，測完恢復 .env 設定。
set -euo pipefail
cd "$(dirname "$0")/.."
mode="${1:?用法：tests/run.sh vulnerable|patched}"
creds=$(scripts/credentials.sh)
stu=$(awk '$1=="b11305018"{print $2}' <<<"$creds")
sec=$(awk '$1=="hsiehml"{print $2}' <<<"$creds")
LAB_MODE="$mode" SSO_CAPTCHA=false docker compose up -d sso acade space >/dev/null 2>&1
sleep 8
status=0
docker compose --profile tools run --rm --no-deps -T \
  -e LAB_STUDENT_PASSWORD="$stu" -e LAB_SECOPS_PASSWORD="$sec" \
  -v "$PWD/tests:/tests:ro" toolbox python3 /tests/e2e.py --mode "$mode" || status=$?
docker compose up -d sso acade space >/dev/null 2>&1
exit $status
