#!/usr/bin/env bash
# 匯出 Caddy 內部 CA 根憑證，匯入瀏覽器或 Burp 後就不會出現憑證警告。
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose cp proxy:/data/caddy/pki/authorities/local/root.crt ./nclu-lab-root.crt
echo "已匯出 nclu-lab-root.crt"
