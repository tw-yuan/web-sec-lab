"""國立青嵐大學 校務單一入口（sso.nclu.edu.test）。"""

from flask import Response, g, render_template, request

from labcommon.config import WWW_PUBLIC_URL
from labcommon.aspnet import apply_iis_headers, eventvalidation, viewstate, viewstate_generator
from labcommon.web import create_app

import admin
import asmx
import auth
import portal

app = create_app(__name__, static_url_path="/Portal/Content")
app.register_blueprint(portal.bp)
app.register_blueprint(asmx.bp)
app.register_blueprint(admin.bp)

app.jinja_env.globals.update(
    csrf_token=auth.csrf_token, viewstate=viewstate, viewstate_generator=viewstate_generator,
    eventvalidation=eventvalidation, account_types=auth.ACCOUNT_TYPES, www_url=WWW_PUBLIC_URL,
)


@app.before_request
def before():
    g.user = None
    if request.endpoint in ("static", None) or request.blueprint == "asmx":
        return None
    auth.load_user()
    if request.method == "POST" and not auth.csrf_valid():
        return render_template("message.html", title="表單已失效", message="頁面停留過久或來源不正確，請重新操作。"), 400
    return None


@app.after_request
def after(resp):
    if g.get("new_asp_sid"):
        resp.set_cookie(auth.SID_COOKIE, g.new_asp_sid, path="/", httponly=True, samesite="Lax",
                        secure=request.is_secure)
    if g.get("new_ticket"):
        auth.set_auth_cookie(resp, *g.new_ticket)
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    return apply_iis_headers(resp)


@app.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /SSOWS/\nDisallow: /Admin/\n", content_type="text/plain")


@app.errorhandler(404)
def not_found(_e):
    return render_template("iis_error.html", code="404", title="404 - 找不到檔案或目錄。",
                           detail="您要尋找的資源可能已經移除、名稱已變更，或暫時無法使用。"), 404


@app.errorhandler(405)
def method_not_allowed(_e):
    return render_template("iis_error.html", code="405", title="405 - 不允許用來存取此頁面的 HTTP 指令動詞。",
                           detail="您要尋找的頁面無法顯示，因為嘗試存取時使用了無效的方法 (HTTP 指令動詞)。"), 405


@app.errorhandler(413)
def too_large(_e):
    return render_template("iis_error.html", code="413", title="413 - 要求實體太大。",
                           detail="要求的內容超過伺服器允許的大小。"), 413


@app.errorhandler(500)
def server_error(_e):
    return render_template("iis_error.html", code="500", title="500 - 內部伺服器錯誤。",
                           detail="您要尋找的資源有問題，因此無法顯示。"), 500
