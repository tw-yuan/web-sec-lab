"""登入驗證、帳號鎖定、Portal 工作階段、CSRF、GUID 簽發等共用邏輯。"""

import hashlib
import hmac
import ipaddress
import os
import re
import secrets
import time
import uuid
from functools import wraps
from urllib.parse import urlsplit

from flask import current_app, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from labcommon import db
from labcommon.aspnet import FormsAuth, new_session_id
from labcommon.config import GUID_TTL_SECONDS, PATCHED_GUID_TTL_SECONDS, is_patched, secret

LOCK_THRESHOLD = 5
LOCK_MINUTES = 15
# 發給學員與藍隊的共用帳號：不鎖定、不可自行改密碼，避免教室共用時互相干擾
PROTECTED_ACCOUNTS = {
    u.strip().lower() for u in os.environ.get("LAB_PROTECTED_ACCOUNTS", "b11305018,b11305027,hsiehml").split(",") if u.strip()
}
SESSION_MINUTES = 30
AUTH_COOKIE = ".ASPXAUTH"
SID_COOKIE = "ASP.NET_SessionId"

CAMPUS_SERVERS = [ipaddress.ip_network(c.strip()) for c in
                  os.environ.get("CAMPUS_CIDR", "172.30.80.0/24,172.30.82.0/24").split(",") if c.strip()]
CAMPUS_LAN = ipaddress.ip_network("10.0.0.0/8")

ACCOUNT_TYPES = {"student": "學生", "faculty": "教師", "staff": "職員", "service": "服務帳號"}

_DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(16), method="scrypt:16384:8:1")
_SID_RE = re.compile(r"^[a-z0-5]{24}$")
_forms: FormsAuth | None = None


def forms() -> FormsAuth:
    global _forms
    if _forms is None:
        _forms = FormsAuth(secret("machine_key_sso"), cookie_name=AUTH_COOKIE, timeout_minutes=SESSION_MINUTES)
    return _forms


def client_ip() -> str | None:
    return request.remote_addr


def user_agent() -> str:
    return (request.headers.get("User-Agent") or "")[:500]


def ip_zone(ip) -> str:
    """把來源 IP 分成：校內伺服器 / 校園網路 / 校外。"""
    try:
        addr = ipaddress.ip_address(str(ip))
    except ValueError:
        return "未知"
    if any(addr in net for net in CAMPUS_SERVERS):
        return "校內伺服器"
    if addr in CAMPUS_LAN:
        return "校園網路"
    return "校外"


def safe_check(pwhash: str | None, password: str) -> bool:
    try:
        return check_password_hash(pwhash or "", password)
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------- 帳密驗證與鎖定

def check_credentials(user_id: str | None, password: str | None, via: str | None = None):
    """回傳 (狀態, 帳號列)。狀態：OK / FAIL / LOCKED / DISABLED。via 有值代表經 Web Service 呼叫。"""
    uid = (user_id or "").strip().lower()[:64]
    password = password or ""

    def log(success: bool, reason: str | None):
        if via:
            reason = f"{reason or '登入成功'}（WS:{via}）"
        db.execute(
            "INSERT INTO portal_login_log (user_id, client_ip, user_agent, success, reason) VALUES (%s,%s,%s,%s,%s)",
            (uid or None, client_ip(), user_agent(), success, reason),
        )

    acct = db.one(
        "SELECT *, (locked_until IS NOT NULL AND locked_until > now()) AS locked FROM accounts WHERE user_id=%s",
        (uid,),
    )
    if not acct:
        safe_check(_DUMMY_HASH, password)
        log(False, "帳號不存在")
        return "FAIL", None
    if acct["status"] != "active":
        log(False, "帳號停用")
        return "DISABLED", None
    if acct["locked"]:
        log(False, "帳號鎖定中")
        return "LOCKED", None
    if safe_check(acct["password_hash"], password):
        db.execute(
            "UPDATE accounts SET failed_logins=0, locked_until=NULL, last_login_at=now() WHERE user_id=%s", (uid,)
        )
        log(True, None)
        return "OK", acct
    if uid in PROTECTED_ACCOUNTS:
        log(False, "密碼錯誤")
        return "FAIL", None
    row = db.one(
        """UPDATE accounts SET
               failed_logins = CASE WHEN failed_logins + 1 >= %(n)s THEN 0 ELSE failed_logins + 1 END,
               locked_until = CASE WHEN failed_logins + 1 >= %(n)s
                                   THEN now() + make_interval(mins => %(m)s) ELSE locked_until END
           WHERE user_id = %(u)s
           RETURNING (locked_until IS NOT NULL AND locked_until > now()) AS locked""",
        {"n": LOCK_THRESHOLD, "m": LOCK_MINUTES, "u": uid},
    )
    if row and row["locked"]:
        log(False, "密碼錯誤，帳號鎖定")
        return "LOCKED", None
    log(False, "密碼錯誤")
    return "FAIL", None


# ---------------------------------------------------------------- Portal 工作階段

def start_session(user_id: str) -> tuple[str, object]:
    sid = new_session_id()
    db.execute(
        "INSERT INTO portal_sessions (session_id, user_id, expires_at, client_ip, user_agent)"
        " VALUES (%s,%s, now() + make_interval(mins => %s), %s, %s)",
        (sid, user_id, SESSION_MINUTES, client_ip(), user_agent()),
    )
    return forms().issue(user_id, {"sid": sid})


def load_user():
    g.user = None
    ticket = forms().read(request.cookies.get(AUTH_COOKIE))
    if not ticket or not ticket.get("sid"):
        return
    row = db.one(
        """UPDATE portal_sessions s SET last_seen = now()
           FROM accounts a
           WHERE s.session_id = %s AND s.user_id = %s AND NOT s.revoked AND s.expires_at > now()
             AND a.user_id = s.user_id AND a.status = 'active'
           RETURNING a.*, s.session_id""",
        (ticket["sid"], ticket["uid"]),
    )
    if not row:
        return
    g.user = row
    # 滑動到期：過了一半就換發新票據
    if time.time() - ticket.get("iat", 0) > SESSION_MINUTES * 30:
        db.execute(
            "UPDATE portal_sessions SET expires_at = now() + make_interval(mins => %s) WHERE session_id=%s",
            (SESSION_MINUTES, row["session_id"]),
        )
        g.new_ticket = forms().issue(row["user_id"], {"sid": row["session_id"]})


def end_session():
    if g.get("user"):
        db.execute("UPDATE portal_sessions SET revoked=true WHERE session_id=%s", (g.user["session_id"],))


def set_auth_cookie(resp, token: str, expires):
    resp.set_cookie(AUTH_COOKIE, token, expires=expires, path="/", httponly=True, samesite="Lax",
                    secure=request.is_secure)


def clear_auth_cookie(resp):
    resp.delete_cookie(AUTH_COOKIE, path="/", httponly=True, samesite="Lax", secure=request.is_secure)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.get("user"):
            return redirect(url_for("portal.login", ReturnUrl=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.user["is_sso_admin"]:
            return render_template("message.html", title="權限不足", message="您沒有使用此功能的權限。"), 403
        return view(*args, **kwargs)
    return wrapper


def safe_return_url(url: str | None, default: str = "/Portal/Default.aspx") -> str:
    """只接受站內相對路徑，擋掉 //evil、/\\evil、http: 等開放式重導。"""
    if not url or not url.startswith("/") or url.startswith("//") or "\\" in url:
        return default
    if any(ord(c) < 0x20 for c in url):
        return default
    parts = urlsplit(url)
    if parts.scheme or parts.netloc:
        return default
    return url


# ---------------------------------------------------------------- CSRF（綁定 ASP.NET_SessionId）

def asp_session_id() -> str:
    sid = request.cookies.get(SID_COOKIE, "")
    if _SID_RE.match(sid):
        return sid
    if not g.get("new_asp_sid"):
        g.new_asp_sid = new_session_id()
    return g.new_asp_sid


def csrf_token() -> str:
    return hmac.new(current_app.secret_key.encode(), f"csrf:{asp_session_id()}".encode(), hashlib.sha256).hexdigest()


def csrf_valid() -> bool:
    sid = request.cookies.get(SID_COOKIE, "")
    if not _SID_RE.match(sid):
        return False
    expected = hmac.new(current_app.secret_key.encode(), f"csrf:{sid}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(request.form.get("__RequestVerificationToken", ""), expected)


# ---------------------------------------------------------------- GUID

def guid_ttl() -> int:
    return PATCHED_GUID_TTL_SECONDS if is_patched() else GUID_TTL_SECONDS


def issue_portal_guid(user_id: str, audience: str) -> uuid.UUID:
    guid = uuid.uuid4()
    db.execute(
        "INSERT INTO sso_guid (guid, user_id, issuer, audience, client_ip, user_agent, expires_at)"
        " VALUES (%s,%s,'PORTAL',%s,%s,%s, now() + make_interval(secs => %s))",
        (guid, user_id, audience, client_ip(), user_agent(), guid_ttl()),
    )
    return guid
