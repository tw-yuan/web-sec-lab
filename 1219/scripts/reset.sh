#!/usr/bin/env bash
# 清除所有資料（含成績異動、紀錄、密鑰、CA）並重新建立 Lab。
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile tools down -v
find workspace -mindepth 1 ! -name .gitkeep -exec rm -rf {} +
docker compose up -d --build
