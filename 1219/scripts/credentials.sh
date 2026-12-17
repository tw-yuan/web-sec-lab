#!/usr/bin/env bash
# 顯示發給學員／藍隊的帳號密碼與旗標（講師專用）。
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose run --rm --no-deps -T seed cat /run/lab-secrets/credentials.txt
