"""登入（帳密 / SSO GUID）、登出、登入狀態載入、框架頁。"""

import hmac
import time
import uuid

from flask import abort, g, make_response, redirect, render_template, request

from labcommon import config, db
from labcommon.aspnet import new_session_id
from labcommon.soapclient import SoapFault

from core import (TIMEOUT_SCRIPT, User, app, client_ip, csrf_token, current_semester, forms, sso,
                  timeout_response, user_agent)

PUBLIC_ENDPOINTS = {"login", "logout", "root", "nclu_root", "static"}
SESSION_MINUTES = 30


# ---------------------------------------------------------------- 角色解析

def resolve_identity(uid: str) -> tuple[list[str], str] | None:
    """依 DESIGN §5 解析教務系統角色；回傳 (roles, 顯示名稱)，查無此人回傳 None。"""
    roles, name = [], None
    stu = db.one("SELECT name FROM students WHERE user_id=%s", (uid,))
    if stu:
        roles.append("STU")
        name = stu["name"]
    tch = db.one("SELECT name FROM teachers WHERE user_id=%s", (uid,))
    if tch:
        roles.append("TCH")
        name = name or tch["name"]
    roles += [r["role"] for r in db.query("SELECT role FROM user_roles WHERE user_id=%s ORDER BY role", (uid,))]
    if roles and name:
        return roles, name
    profile = sso().get_user_profile(uid)
    if profile and profile.get("Status", "active") == "active" and profile.get("AccountType") in ("faculty", "staff"):
        if not roles:
            roles = ["STF"]
        return roles, profile.get("DisplayName") or uid
    if roles:
        return roles, uid
    return None


def log_login(uid, method, success, reason=None, guid=None):
    db.execute(
        "INSERT INTO login_log (user_id, method, guid, client_ip, user_agent, success, reason)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (uid, method, guid, client_ip(), user_agent(), success, reason),
    )


def render_login(alert: str | None = None, redirect_main: bool = False, user_id: str = ""):
    resp = make_response(render_template(
        "login.html", alert=alert, redirect_main=redirect_main, user_id=user_id,
        sso_login_url=f"{config.SSO_PUBLIC_URL}/Portal/Login.aspx",
    ))
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    return resp


def start_session(uid: str, roles: list[str], name: str, method: str, guid: str | None = None):
    sid = new_session_id()
    db.execute(
        "INSERT INTO sessions (session_id, user_id, roles, expires_at, client_ip, user_agent)"
        " VALUES (%s,%s,%s, now() + make_interval(mins => %s), %s, %s)",
        (sid, uid, roles, SESSION_MINUTES, client_ip(), user_agent()),
    )
    log_login(uid, method, True, guid=guid)
    token, expires = forms.issue(uid, {"sid": sid, "n": name})
    resp = render_login(redirect_main=True)
    resp.set_cookie("ASP.NET_SessionId", sid, path="/", httponly=True, samesite="Lax")
    resp.set_cookie(forms.cookie_name, token, expires=expires, path="/", httponly=True, samesite="Lax")
    return resp


# ---------------------------------------------------------------- 路由

@app.route("/")
def root():
    return redirect("/NCLU/Login.aspx")


@app.route("/NCLU/")
def nclu_root():
    return redirect("/NCLU/Login.aspx")


@app.route("/NCLU/Login.aspx", methods=["GET", "POST"], endpoint="login")
def login():
    if request.method == "POST":
        return password_login()
    guid_key = next((k for k in request.args if k.lower() == "guid"), None)  # ASP.NET QueryString 不分大小寫
    if guid_key:
        return guid_login(request.args.get(guid_key, ""))
    return render_login()


def guid_login(raw: str):
    raw_logged = raw[:100]
    try:
        guid = str(uuid.UUID(raw.strip()))
    except ValueError:
        log_login(None, "GUID", False, "GUID 格式錯誤", raw_logged)
        return render_login("GUID資料型態錯誤!")

    audience = "ACADE" if config.is_patched() else ""
    try:
        uid = sso().get_user_id_by_guid(guid, audience)
    except (SoapFault, OSError) as exc:
        log_login(None, "GUID", False, f"SSO 呼叫失敗：{exc}"[:200], guid)
        return render_login("系統忙碌中，請稍後再試!")

    uid = (uid or "").strip().lower()
    if not uid:
        log_login(None, "GUID", False, "GUID 查無對應或逾時", guid)
        return render_login("Timeout Error!")

    try:
        ident = resolve_identity(uid)
    except (SoapFault, OSError) as exc:
        log_login(uid, "GUID", False, f"SSO 呼叫失敗：{exc}"[:200], guid)
        return render_login("系統忙碌中，請稍後再試!")
    if not ident:
        log_login(uid, "GUID", False, "查無使用者資料", guid)
        return render_login("查無使用者資料!")
    roles, name = ident
    return start_session(uid, roles, name, "GUID", guid)


def password_login():
    uid = (request.form.get("txtUserId") or "").strip().lower()
    password = request.form.get("txtPassword") or ""
    if not uid or not password:
        return render_login("請輸入帳號及密碼!", user_id=uid)
    try:
        result = sso().authenticate_user(uid, password)
    except (SoapFault, OSError) as exc:
        log_login(uid, "PASSWORD", False, f"SSO 呼叫失敗：{exc}"[:200])
        return render_login("系統忙碌中，請稍後再試!", user_id=uid)
    messages = {"FAIL": "帳號或密碼錯誤!", "LOCKED": "帳號已鎖定，請稍後再試!", "DISABLED": "帳號已停用!"}
    if result != "OK":
        log_login(uid, "PASSWORD", False, result or "FAIL")
        return render_login(messages.get(result, "帳號或密碼錯誤!"), user_id=uid)
    try:
        ident = resolve_identity(uid)
    except (SoapFault, OSError) as exc:
        log_login(uid, "PASSWORD", False, f"SSO 呼叫失敗：{exc}"[:200])
        return render_login("系統忙碌中，請稍後再試!", user_id=uid)
    if not ident:
        log_login(uid, "PASSWORD", False, "查無使用者資料")
        return render_login("查無使用者資料!", user_id=uid)
    roles, name = ident
    return start_session(uid, roles, name, "PASSWORD")


@app.route("/NCLU/Logout.aspx", endpoint="logout")
def logout():
    ticket = forms.read(request.cookies.get(forms.cookie_name))
    if ticket:
        db.execute("UPDATE sessions SET revoked=true WHERE session_id=%s AND user_id=%s", (ticket.get("sid"), ticket["uid"]))
    resp = make_response("<script>top.location.href='/NCLU/Login.aspx';</script>")
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.delete_cookie(forms.cookie_name, path="/")
    resp.delete_cookie("ASP.NET_SessionId", path="/")
    return resp


# ---------------------------------------------------------------- 登入狀態

@app.before_request
def load_user():
    g.user = None
    g.refresh_ticket = False
    if request.url_rule is None or request.endpoint in PUBLIC_ENDPOINTS:
        return None
    ticket = forms.read(request.cookies.get(forms.cookie_name))
    if not ticket or not ticket.get("sid"):
        return timeout_response()
    row = db.one(
        "UPDATE sessions SET last_seen=now(), expires_at=now() + make_interval(mins => %s)"
        " WHERE session_id=%s AND user_id=%s AND NOT revoked AND expires_at > now() RETURNING roles",
        (SESSION_MINUTES, ticket["sid"], ticket["uid"]),
    )
    if not row:
        return timeout_response()
    g.user = User(uid=ticket["uid"], sid=ticket["sid"], name=ticket.get("n") or ticket["uid"], roles=list(row["roles"]))
    g.ticket = ticket
    g.refresh_ticket = ticket["exp"] - time.time() < SESSION_MINUTES * 60 / 2
    if request.method == "POST":
        sent = request.form.get("__RequestVerificationToken", "")
        if not hmac.compare_digest(sent, csrf_token()):
            abort(400)
    return None


@app.after_request
def refresh_ticket(resp):
    if getattr(g, "refresh_ticket", False) and g.user:
        token, expires = forms.issue(g.user.uid, {"sid": g.user.sid, "n": g.user.name})
        resp.set_cookie(forms.cookie_name, token, expires=expires, path="/", httponly=True, samesite="Lax")
    return resp


# ---------------------------------------------------------------- 框架頁

@app.route("/NCLU/MainFrame.aspx")
def mainframe():
    return render_template("mainframe.html")


@app.route("/NCLU/Top.aspx")
def top():
    return render_template("top.html", sem=current_semester())


@app.route("/NCLU/Menu.aspx")
def menu():
    return render_template("menu.html")


@app.errorhandler(404)
def not_found(_e):
    return render_template("error404.html", path=request.path), 404


@app.errorhandler(400)
def bad_request(_e):
    return render_template("message.html", title="要求無效", message="頁面已過期，請重新整理後再試一次。"), 400


@app.errorhandler(500)
def server_error(_e):
    return render_template("error500.html"), 500


__all__ = ["TIMEOUT_SCRIPT"]
