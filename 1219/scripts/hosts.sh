#!/usr/bin/env bash
# 把 Lab 主機名加進 /etc/hosts。用法：sudo scripts/hosts.sh [Lab 主機 IP，預設 127.0.0.1]
set -euo pipefail
ip="${1:-127.0.0.1}"
line="$ip www.nclu.edu.test sso.nclu.edu.test acade.nclu.edu.test ca.nclu.edu.test"
if grep -q "sso.nclu.edu.test" /etc/hosts; then
  sed -i.bak "/nclu.edu.test/c\\$line" /etc/hosts
else
  echo "$line" >> /etc/hosts
fi
grep nclu.edu.test /etc/hosts
