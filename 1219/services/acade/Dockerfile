FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/srv/common
WORKDIR /srv/app
COPY common/requirements.txt /tmp/common-req.txt
COPY services/acade/requirements.txt /tmp/req.txt
RUN pip install --no-cache-dir -r /tmp/common-req.txt -r /tmp/req.txt
COPY common /srv/common
COPY services/acade /srv/app
COPY common/assets/nclu-logo.svg /srv/app/static/nclu-logo.svg
RUN useradd -r -m -u 10001 app
USER app
EXPOSE 8000
CMD ["gunicorn", "-w", "3", "-b", "0.0.0.0:8000", "--access-logfile", "-", "app:app"]
