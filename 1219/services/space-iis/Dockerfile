FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends mono-devel sqlite3 ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -r -m -u 10002 -s /usr/sbin/nologin iis
WORKDIR /build
COPY IisHost.cs .
RUN mcs -out:IisHost.exe -r:System.Web.dll IisHost.cs
COPY site/ /srv/www/GA/Space/
COPY init/ /srv/init/
COPY entrypoint.sh /entrypoint.sh
RUN mkdir -p /srv/www/GA/Space/bin /srv/www/GA/Space/Documents /srv/data \
 && cp IisHost.exe /srv/www/GA/Space/bin/ \
 && chown -R root:root /srv/www /srv/init \
 && chmod -R a+rX /srv/www /srv/init \
 && chmod 755 /entrypoint.sh
ENV ASP_VDIR=/GA/Space ASP_PDIR=/srv/www/GA/Space ASP_PORT=8080 TZ=Asia/Taipei
EXPOSE 8080
ENTRYPOINT ["/entrypoint.sh"]
