#!/usr/bin/env bash
# 沒有設定 DNS 時，把 Lab 主機名加進 /etc/hosts。
# 用法：sudo scripts/hosts.sh [Lab 主機 IP，預設 127.0.0.1]；網域讀 .env 的 LAB_DOMAIN
set -euo pipefail
cd "$(dirname "$0")/.."
ip="${1:-127.0.0.1}"
domain=$(sed -n 's/^LAB_DOMAIN=//p' .env 2>/dev/null | tail -1)
domain="${domain:-nclu.yuan-tw.net}"
line="$ip www.$domain sso.$domain acade.$domain ccsys.$domain ca.$domain"
if grep -q "sso.$domain" /etc/hosts; then
  sed -i.bak "/sso\.${domain//./\\.}/c\\$line" /etc/hosts
else
  echo "$line" >> /etc/hosts
fi
grep "$domain" /etc/hosts
