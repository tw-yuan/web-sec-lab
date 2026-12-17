"""系統管理：權限、登入紀錄、Session、系統參數。"""

import re

from flask import g, render_template, request

from labcommon import db
from labcommon.soapclient import SoapFault

from core import ROLE_NAMES, app, require, sso

GRANTABLE = ["REG", "CRS", "SYS"]
USER_ID_RE = re.compile(r"^[a-z][a-z0-9]{1,19}$")


@app.route("/NCLU/SYS/Roles.aspx", methods=["GET", "POST"])
@require("SYS")
def sys_roles():
    message, ok = None, True
    if request.method == "POST":
        action = request.form.get("action")
        uid = (request.form.get("user_id") or "").strip().lower()
        role = request.form.get("role", "")
        if role not in GRANTABLE or not USER_ID_RE.match(uid):
            ok, message = False, "帳號或權限別錯誤"
        elif action == "grant":
            try:
                profile = sso().get_user_profile(uid)
            except (SoapFault, OSError):
                profile = None
            if not profile or profile.get("AccountType") not in ("faculty", "staff"):
                ok, message = False, f"{uid} 不是有效的教職員帳號"
            else:
                n = db.execute(
                    "INSERT INTO user_roles (user_id, role, granted_by) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                    (uid, role, g.user.uid))
                ok, message = (True, f"已授予 {uid} {ROLE_NAMES[role]}權限") if n else (False, "權限已存在")
        elif action == "revoke":
            n = db.execute("DELETE FROM user_roles WHERE user_id=%s AND role=%s", (uid, role))
            ok, message = (True, f"已移除 {uid} {ROLE_NAMES[role]}權限") if n else (False, "查無此權限")
    rows = db.query("SELECT * FROM user_roles ORDER BY role, user_id")
    return render_template("sys_roles.html", rows=rows, grantable=GRANTABLE, message=message, ok=ok)


@app.route("/NCLU/SYS/LoginLog.aspx")
@require("SYS")
def sys_login_log():
    uid = (request.args.get("user_id") or "").strip().lower()[:30]
    method = request.args.get("method", "")
    result = request.args.get("result", "")
    ip = (request.args.get("ip") or "").strip()[:45]
    rows = db.query(
        "SELECT * FROM login_log WHERE (%(uid)s = '' OR user_id=%(uid)s) AND (%(method)s = '' OR method=%(method)s)"
        " AND (%(result)s = '' OR success = (%(result)s = 'ok')) AND (%(ip)s = '' OR host(client_ip)=%(ip)s)"
        " ORDER BY ts DESC LIMIT 300",
        {"uid": uid, "method": method if method in ("GUID", "PASSWORD") else "",
         "result": result if result in ("ok", "fail") else "", "ip": ip})
    return render_template("sys_login_log.html", rows=rows, uid=uid, method=method, result=result, ip=ip)


@app.route("/NCLU/SYS/Sessions.aspx", methods=["GET", "POST"])
@require("SYS")
def sys_sessions():
    message = None
    if request.method == "POST":
        sid = request.form.get("session_id", "")
        n = db.execute("UPDATE sessions SET revoked=true WHERE session_id=%s AND NOT revoked", (sid,))
        message = "Session 已撤銷" if n else "查無此 Session"
    show_all = request.args.get("all") == "1"
    rows = db.query(
        "SELECT * FROM sessions WHERE %s OR (NOT revoked AND expires_at > now()) ORDER BY last_seen DESC LIMIT 300",
        (show_all,))
    return render_template("sys_sessions.html", rows=rows, message=message, show_all=show_all)


@app.route("/NCLU/SYS/Params.aspx", methods=["GET", "POST"])
@require("SYS")
def sys_params():
    message, ok = None, True
    if request.method == "POST":
        key = request.form.get("key", "")
        value = (request.form.get("value") or "").strip()[:500]
        n = db.execute(
            "UPDATE sys_params SET value=%s, updated_at=now(), updated_by=%s WHERE key=%s AND key NOT LIKE 'lab.%%'",
            (value, g.user.uid, key))
        ok, message = (True, f"{key} 已更新") if n else (False, "查無此參數")
    rows = db.query("SELECT * FROM sys_params ORDER BY key")
    return render_template("sys_params.html", rows=rows, message=message, ok=ok, edit=request.args.get("edit"))
