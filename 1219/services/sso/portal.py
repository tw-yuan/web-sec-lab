"""校務單一入口：登入、我的系統、啟動子系統、變更密碼、登入紀錄、登出。"""

import re

from flask import Blueprint, Response, g, jsonify, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from labcommon import db
from labcommon.config import ACADE_PUBLIC_URL, SPACE_PUBLIC_URL, WWW_PUBLIC_URL

import auth
import captcha

bp = Blueprint("portal", __name__)

# 子系統代碼 → 子系統登入頁（帶 ?GUID=）
LAUNCH_TARGETS = {
    "ACADE": f"{ACADE_PUBLIC_URL}/NCLU/Login.aspx",
    "SPACE": f"{SPACE_PUBLIC_URL}/GA/Space/login.aspx",
}

MESSAGES = {
    "logout": "您已安全登出。",
    "timeout": "登入逾時，請重新登入。",
    "pwchanged": "密碼已變更。",
}


@bp.route("/")
@bp.route("/Portal/")
def root():
    return redirect(url_for("portal.login"))


# ---------------------------------------------------------------- 登入

def _render_login(error=None, user_id="", status=200):
    cid = captcha.new_captcha() if captcha.ENABLED else None
    return render_template(
        "login.html", error=error, user_id=user_id, captcha_id=cid, captcha_enabled=captcha.ENABLED,
        notice=MESSAGES.get(request.args.get("msg", "")),
    ), status


@bp.route("/Portal/Login.aspx", methods=["GET", "POST"])
def login():
    target = auth.safe_return_url(request.args.get("ReturnUrl"))
    if request.method == "GET":
        if g.user:
            return redirect(target)
        return _render_login()

    user_id = (request.form.get("txtUserID") or "").strip().lower()[:64]
    password = request.form.get("txtPassword") or ""
    if not user_id or not password:
        return _render_login("請輸入帳號與密碼。", user_id)
    if captcha.ENABLED and not captcha.verify(request.form.get("hidCaptchaId"), request.form.get("txtCaptcha")):
        return _render_login("驗證碼錯誤。", user_id)

    status, acct = auth.check_credentials(user_id, password)
    if status == "LOCKED":
        return _render_login(f"密碼錯誤次數過多，帳號已暫時鎖定，請 {auth.LOCK_MINUTES} 分鐘後再試。", user_id)
    if status == "DISABLED":
        return _render_login("此帳號已停用，請洽計算機與網路中心。", user_id)
    if status != "OK":
        return _render_login("帳號或密碼錯誤。", user_id)

    token, expires = auth.start_session(acct["user_id"])
    resp = redirect(target)
    auth.set_auth_cookie(resp, token, expires)
    return resp


@bp.route("/Portal/Captcha.ashx")
def captcha_image():
    if request.args.get("renew"):
        return jsonify(id=captcha.new_captcha())
    answer = captcha.answer_of(request.args.get("id", ""))
    if not answer:
        return Response(status=404)
    return Response(captcha.render_png(answer), content_type="image/png")


@bp.route("/Portal/Logout.aspx", methods=["GET", "POST"])
def logout():
    if request.method == "GET":
        return redirect(url_for("portal.default") if g.user else url_for("portal.login"))
    auth.end_session()
    resp = redirect(url_for("portal.login", msg="logout"))
    auth.clear_auth_cookie(resp)
    return resp


# ---------------------------------------------------------------- 首頁

@bp.route("/Portal/Default.aspx")
@auth.login_required
def default():
    u = g.user
    unit = db.one("SELECT name FROM units WHERE unit_code=%s", (u["unit_code"],))
    apps = db.query(
        "SELECT * FROM portal_apps WHERE %s = ANY(audience_types) ORDER BY sort", (u["account_type"],)
    )
    prev = db.one(
        "SELECT ts, client_ip FROM portal_login_log WHERE user_id=%s AND success AND reason IS NULL"
        " ORDER BY ts DESC OFFSET 1 LIMIT 1",
        (u["user_id"],),
    )
    news = db.query(
        "SELECT n.news_id, n.title, n.category, n.published_at, u.name AS unit_name"
        " FROM news n LEFT JOIN units u ON u.unit_code = n.unit_code"
        " ORDER BY n.pinned DESC, n.published_at DESC LIMIT 6"
    )
    return render_template(
        "default.html", unit_name=unit["name"] if unit else "", apps=apps, prev=prev, news=news,
        www=WWW_PUBLIC_URL, type_label=auth.ACCOUNT_TYPES.get(u["account_type"], ""),
    )


@bp.route("/Portal/Launch.aspx")
@auth.login_required
def launch():
    code = (request.args.get("sys") or "").upper()
    app_row = db.one("SELECT * FROM portal_apps WHERE app_code=%s", (code,))
    if (not app_row or not app_row["enabled"] or code not in LAUNCH_TARGETS
            or g.user["account_type"] not in app_row["audience_types"]):
        return render_template("message.html", title="無法開啟系統", message="此系統目前無法使用，請稍後再試。",
                               back=url_for("portal.default")), 404
    guid = auth.issue_portal_guid(g.user["user_id"], code)
    return redirect(f"{LAUNCH_TARGETS[code]}?GUID={guid}")


# ---------------------------------------------------------------- 帳號

_PW_LETTER = re.compile(r"[A-Za-z]")
_PW_DIGIT = re.compile(r"\d")


@bp.route("/Portal/ChangePassword.aspx", methods=["GET", "POST"])
@auth.login_required
def change_password():
    if request.method == "GET":
        return render_template("change_password.html")
    old = request.form.get("txtOldPassword") or ""
    new = request.form.get("txtNewPassword") or ""
    confirm = request.form.get("txtConfirmPassword") or ""
    acct = db.one("SELECT password_hash FROM accounts WHERE user_id=%s", (g.user["user_id"],))
    error = None
    if g.user["user_id"] in auth.PROTECTED_ACCOUNTS:
        error = "此帳號由計網中心統一管理，無法自行變更密碼。"
    elif not auth.safe_check(acct["password_hash"], old):
        error = "目前密碼不正確。"
    elif new != confirm:
        error = "兩次輸入的新密碼不一致。"
    elif not (8 <= len(new) <= 64 and _PW_LETTER.search(new) and _PW_DIGIT.search(new)):
        error = "新密碼需 8 至 64 字元，且同時包含英文字母與數字。"
    elif new == old:
        error = "新密碼不可與目前密碼相同。"
    if error:
        return render_template("change_password.html", error=error), 400
    db.execute(
        "UPDATE accounts SET password_hash=%s, password_changed_at=now() WHERE user_id=%s",
        (generate_password_hash(new), g.user["user_id"]),
    )
    db.execute(
        "UPDATE portal_sessions SET revoked=true WHERE user_id=%s AND session_id <> %s",
        (g.user["user_id"], g.user["session_id"]),
    )
    return render_template("change_password.html", done=True)


@bp.route("/Portal/LoginHistory.aspx")
@auth.login_required
def login_history():
    rows = db.query(
        "SELECT ts, client_ip, user_agent, success, reason FROM portal_login_log"
        " WHERE user_id=%s ORDER BY ts DESC LIMIT 50",
        (g.user["user_id"],),
    )
    return render_template("login_history.html", rows=rows, zone=auth.ip_zone)
