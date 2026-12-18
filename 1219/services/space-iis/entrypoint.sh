#!/bin/sh
# 以 root 準備設定與資料，再降權成 iis 執行 ASP.NET 主機（模擬 IIS 應用程式集區身分）
set -eu
SITE=/srv/www/GA/Space
SECRETS=/run/space-secrets

i=0
while [ ! -s "$SECRETS/ws_secret_space" ] || [ ! -s "$SECRETS/flag_rce" ]; do
  i=$((i + 1))
  if [ "$i" -ge 60 ]; then
    echo "space-secrets 尚未產生" >&2
    exit 1
  fi
  sleep 1
done

esc() { printf '%s' "$1" | sed -e 's/[\/&|]/\\&/g'; }
sed -e "s|__SSO_WS_URL__|$(esc "${SSO_WS_URL:-http://sso:8000/SSOWS/SSOGUID.asmx}")|" \
    -e "s|__WS_SECRET__|$(esc "$(cat "$SECRETS/ws_secret_space")")|" \
    -e "s|__SSO_PUBLIC_URL__|$(esc "${SSO_PUBLIC_URL:-https://sso.nclu.yuan-tw.net}")|" \
    -e "s|__LAB_MODE__|$(esc "${LAB_MODE:-vulnerable}")|" \
    -e "s|__FLAG_RCE__|$(esc "$(cat "$SECRETS/flag_rce")")|" \
    /srv/init/web.config.template > "$SITE/web.config"
chmod 644 "$SITE/web.config"

if [ ! -f /srv/data/space.db ]; then
  sqlite3 /srv/data/space.db < /srv/init/schema.sql > /dev/null
  sqlite3 /srv/data/space.db < /srv/init/seed.sql
  cp /srv/init/docs/*.pdf "$SITE/Documents/"
fi

if [ "${LAB_MODE:-vulnerable}" = "patched" ]; then
  cp /srv/init/Documents.web.config.patched "$SITE/Documents/web.config"
else
  rm -f "$SITE/Documents/web.config"
fi

chown -R iis:iis /srv/data "$SITE/Documents"
export HOME=/home/iis
exec setpriv --reuid=iis --regid=iis --init-groups --inh-caps=-all \
  mono "$SITE/bin/IisHost.exe"
