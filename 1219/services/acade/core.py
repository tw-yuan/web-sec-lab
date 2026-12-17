"""教務系統核心：登入狀態、角色、CSRF、共用工具。"""

import hashlib
import hmac
import os
from dataclasses import dataclass, field
from functools import wraps

from flask import g, make_response, render_template, request
from markupsafe import Markup

from labcommon import config, db
from labcommon.aspnet import FormsAuth, apply_iis_headers, eventvalidation, viewstate, viewstate_generator
from labcommon.soapclient import SsoWsClient
from labcommon.web import create_app

app = create_app(__name__, static_url_path="/NCLU/Content")
forms = FormsAuth(config.secret("machine_key_acade"))

STAFF_ROLES = {"TCH", "REG", "CRS", "SYS", "STF"}
ROLE_NAMES = {
    "STU": "學生", "TCH": "教師", "REG": "註冊組", "CRS": "課務組", "SYS": "系統管理", "STF": "教職員",
}
DAYS = "一二三四五六日"
PERIODS = [
    (1, "08:10", "09:00"), (2, "09:10", "10:00"), (3, "10:10", "11:00"), (4, "11:10", "12:00"),
    (5, "13:10", "14:00"), (6, "14:10", "15:00"), (7, "15:10", "16:00"), (8, "16:10", "17:00"),
    (9, "17:10", "18:00"), (10, "18:30", "19:15"),
]

_sso: SsoWsClient | None = None


def sso() -> SsoWsClient:
    global _sso
    if _sso is None:
        _sso = SsoWsClient(
            os.environ.get("SSO_WS_URL", "http://sso:8000/SSOWS/SSOGUID.asmx"),
            "ACADE",
            config.secret("ws_secret_acade"),
        )
    return _sso


@dataclass
class User:
    uid: str
    sid: str
    name: str
    roles: list[str] = field(default_factory=list)

    def has(self, *roles: str) -> bool:
        return any(r in self.roles for r in roles)

    @property
    def is_staff(self) -> bool:
        return bool(STAFF_ROLES & set(self.roles))

    @property
    def role_label(self) -> str:
        return "、".join(ROLE_NAMES[r] for r in self.roles)


# ---------------------------------------------------------------- 回應工具

TIMEOUT_SCRIPT = "<script>alert('Timeout Error!');top.location.href='/NCLU/Login.aspx';</script>"


def timeout_response():
    resp = make_response(TIMEOUT_SCRIPT, 200)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    return resp


def deny():
    return make_response(render_template("message.html", title="權限不足", message="您沒有使用此功能的權限。"), 403)


def require(*roles: str):
    def deco(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not g.user.has(*roles):
                return deny()
            return f(*args, **kwargs)
        return wrapper
    return deco


def csrf_token() -> str:
    return hmac.new(app.secret_key.encode(), f"csrf:{g.user.sid}".encode(), hashlib.sha256).hexdigest()


def webforms_fields(page_key: str) -> Markup:
    """WebForms 隱藏欄位＋綁 session 的 CSRF token。"""
    token = csrf_token() if getattr(g, "user", None) else ""
    html = (
        f'<input type="hidden" name="__VIEWSTATE" id="__VIEWSTATE" value="{viewstate(page_key)}" />'
        f'<input type="hidden" name="__VIEWSTATEGENERATOR" id="__VIEWSTATEGENERATOR" value="{viewstate_generator(page_key)}" />'
        f'<input type="hidden" name="__EVENTVALIDATION" id="__EVENTVALIDATION" value="{eventvalidation(page_key)}" />'
    )
    if token:
        html += f'<input type="hidden" name="__RequestVerificationToken" value="{token}" />'
    return Markup(html)


def csrf_field() -> Markup:
    return Markup(f'<input type="hidden" name="__RequestVerificationToken" value="{csrf_token()}" />')


app.jinja_env.globals.update(webforms_fields=webforms_fields, csrf_field=csrf_field, ROLE_NAMES=ROLE_NAMES, DAYS=DAYS, PERIODS=PERIODS)


# ---------------------------------------------------------------- 資料工具

def current_semester() -> dict:
    return db.one("SELECT * FROM semesters WHERE is_current")


def semesters() -> list[dict]:
    return db.query("SELECT * FROM semesters ORDER BY sem_code")


def param(key: str, default: str = "") -> str:
    row = db.one("SELECT value FROM sys_params WHERE key=%s", (key,))
    return row["value"] if row else default


def parse_schedule(text: str) -> set[tuple[int, int]]:
    """'二2,3,4 四5' → {(1,2),(1,3),(1,4),(3,5)}"""
    slots = set()
    for seg in (text or "").split():
        if seg[0] not in DAYS:
            continue
        day = DAYS.index(seg[0])
        for p in seg[1:].split(","):
            if p.isdigit():
                slots.add((day, int(p)))
    return slots


def schedule_valid(text: str) -> bool:
    segs = (text or "").split()
    if not segs:
        return False
    for seg in segs:
        if seg[0] not in DAYS[:5]:
            return False
        parts = seg[1:].split(",")
        if not all(p.isdigit() and 1 <= int(p) <= 10 for p in parts):
            return False
    return True


def parse_score(raw: str | None):
    """空字串 → None；0–100 的數字 → float；其他 → ValueError。"""
    raw = (raw or "").strip()
    if raw == "":
        return None
    value = float(raw)
    if not 0 <= value <= 100:
        raise ValueError(raw)
    return round(value, 2)


def client_ip() -> str | None:
    return request.remote_addr


def user_agent() -> str:
    return request.headers.get("User-Agent", "")[:300]


@app.after_request
def _headers(resp):
    apply_iis_headers(resp)
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp
