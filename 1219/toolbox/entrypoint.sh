#!/bin/sh
# LAB_TLS=internal 時，從反向代理下載 Lab 根憑證並加入信任，讓 curl / requests 不用 -k。
# 使用 Let's Encrypt 正式憑證時不需要這一步。
if [ "${LAB_TLS:-internal}" = "internal" ]; then
  CA_URL="http://ca.${LAB_DOMAIN:-nclu.yuan-tw.net}:${LAB_HTTP_PORT:-80}/root.crt"
  i=0
  until curl -fsS -o /usr/local/share/ca-certificates/nclu-lab-root.crt "$CA_URL" 2>/dev/null; do
    i=$((i + 1))
    if [ "$i" -ge 30 ]; then
      echo "無法取得 Lab 根憑證（$CA_URL），HTTPS 連線需加 -k" >&2
      break
    fi
    sleep 1
  done
  update-ca-certificates >/dev/null 2>&1
fi
export REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
exec "$@"
