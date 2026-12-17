import os
import re
from datetime import datetime

from flask import Flask, abort, request
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import TZ, secret


def now() -> datetime:
    return datetime.now(TZ)


def fmt_dt(value, fmt: str = "%Y/%m/%d %H:%M:%S") -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.astimezone(TZ).strftime(fmt)
    return str(value)


def roc_date(value) -> str:
    """西元日期 → 民國年格式 115/12/17。"""
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = value.astimezone(TZ)
    return f"{value.year - 1911}/{value.month:02d}/{value.day:02d}"


_GUID_RE = re.compile(r"\b([0-9a-fA-F]{8})-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")


def mask_guids(value) -> str:
    """稽核畫面只顯示 GUID 前 8 碼，避免管理者畫面成為可重放的憑證來源。"""
    if value is None:
        return ""
    return _GUID_RE.sub(r"\1-…", str(value))


def _reject_nul():
    # IIS 對含 NUL 的請求直接回 400；也避免 NUL 進到 PostgreSQL text 欄位
    values = [request.path, *request.args.values(), *request.form.values()]
    if any("\x00" in v for v in values):
        abort(400)


def create_app(import_name: str, **kwargs) -> Flask:
    app = Flask(import_name, **kwargs)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)
    app.secret_key = secret(os.environ.get("FLASK_SECRET_NAME", "flask_secret"))
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_AS_ASCII=False,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    app.jinja_env.filters["dt"] = fmt_dt
    app.jinja_env.filters["roc"] = roc_date
    app.jinja_env.filters["mask_guids"] = mask_guids
    app.before_request(_reject_nul)
    return app
