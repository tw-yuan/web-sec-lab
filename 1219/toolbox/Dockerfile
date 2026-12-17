FROM python:3.14-slim

ARG TARGETARCH
ARG FFUF_VERSION=2.3.0
ARG SECLISTS_REF=master
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DEBIAN_FRONTEND=noninteractive \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      curl jq dnsutils netcat-openbsd vim-tiny less ca-certificates git procps iputils-ping \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
      requests==2.34.2 lxml==6.2.1 beautifulsoup4==4.15.0 zeep==5.0.0 httpie==3.2.4

# ffuf：優先用 GitHub release；抓不到時退回 Debian 套件
RUN arch="${TARGETARCH:-$(dpkg --print-architecture)}" \
 && url="https://github.com/ffuf/ffuf/releases/download/v${FFUF_VERSION}/ffuf_${FFUF_VERSION}_linux_${arch}.tar.gz" \
 && if curl -fsSL "$url" -o /tmp/ffuf.tgz; then \
      tar -xzf /tmp/ffuf.tgz -C /usr/local/bin ffuf && rm /tmp/ffuf.tgz; \
    else \
      echo "ffuf release 下載失敗，改用 Debian 套件" \
      && apt-get update && apt-get install -y --no-install-recommends ffuf && rm -rf /var/lib/apt/lists/*; \
    fi \
 && ffuf -V

RUN mkdir -p /usr/share/wordlists \
 && curl -fsSL "https://raw.githubusercontent.com/danielmiessler/SecLists/${SECLISTS_REF}/Discovery/Web-Content/common.txt" \
      -o /usr/share/wordlists/common.txt \
 && test -s /usr/share/wordlists/common.txt

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
COPY bashrc /root/.bashrc
RUN chmod 755 /usr/local/bin/entrypoint.sh && rm -f /etc/motd

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["bash"]
