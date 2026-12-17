"""SSO 管理後台（計網中心）：GUID 簽發紀錄、Web Service 呼叫紀錄、登入紀錄、帳號管理。"""

import csv
import io
import ipaddress
from datetime import datetime, time, timedelta

from flask import Blueprint, Response, g, redirect, render_template, request, url_for

from labcommon import db
from labcommon.config import TZ
from labcommon.web import fmt_dt, mask_guids

import auth
from asmx import OPS

bp = Blueprint("admin", __name__, url_prefix="/Admin")

PAGE_SIZE = 50
LAN = str(auth.CAMPUS_LAN)
SERVERS = str(auth.CAMPUS_SERVERS)

ZONE_SQL = {
    "server": "({col} <<= %s::inet)",
    "lan": "({col} <<= %s::inet)",
    "external": "({col} IS NOT NULL AND NOT ({col} <<= %s::inet OR {col} <<= %s::inet))",
}


class Filters:
    """把查詢字串轉成安全的 WHERE 片段（欄位名稱全部寫死，值一律參數化）。"""

    def __init__(self):
        self.where: list[str] = []
        self.params: list = []
        self.values: dict[str, str] = {}

    def text(self, key: str) -> str:
        v = (request.args.get(key) or "").strip()[:100]
        self.values[key] = v
        return v

    def add(self, sql: str, *params):
        self.where.append(sql)
        self.params.extend(params)

    def ip(self, key: str, col: str):
        v = self.text(key)
        if not v:
            return
        try:
            if "/" in v:
                self.add(f"{col} <<= %s::inet", str(ipaddress.ip_network(v, strict=False)))
            else:
                self.add(f"{col} = %s::inet", str(ipaddress.ip_address(v)))
        except ValueError:
            self.values[key + "_error"] = "IP 格式不正確"

    def zone(self, key: str, col: str):
        v = self.text(key)
        if v == "server":
            self.add(ZONE_SQL["server"].format(col=col), SERVERS)
        elif v == "lan":
            self.add(ZONE_SQL["lan"].format(col=col), LAN)
        elif v == "external":
            self.add(ZONE_SQL["external"].format(col=col), LAN, SERVERS)

    def user(self, key: str, col: str):
        v = self.text(key).lower()
        if v:
            escaped = v.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            self.add(f"{col} LIKE %s", escaped + "%")

    def dates(self, col: str):
        for key, op, shift in (("from", ">=", 0), ("to", "<", 1)):
            v = self.text(key)
            if not v:
                continue
            try:
                d = datetime.combine(datetime.strptime(v, "%Y-%m-%d").date(), time(), TZ) + timedelta(days=shift)
                self.add(f"{col} {op} %s", d)
            except ValueError:
                self.values[key + "_error"] = "日期格式不正確"

    def choice(self, key: str, allowed: set[str]) -> str:
        v = self.text(key)
        return v if v in allowed else ""

    def sql(self) -> str:
        return (" WHERE " + " AND ".join(self.where)) if self.where else ""


def page_number() -> int:
    try:
        return min(max(1, int(request.args.get("page", "1"))), 100000)
    except ValueError:
        return 1


def paged(base_sql: str, count_sql: str, f: Filters, order: str):
    page = page_number()
    total = db.one(count_sql + f.sql(), f.params)["n"]
    rows = db.query(f"{base_sql}{f.sql()} ORDER BY {order} LIMIT %s OFFSET %s",
                    [*f.params, PAGE_SIZE, (page - 1) * PAGE_SIZE])
    pages = max(1, -(-total // PAGE_SIZE))
    return rows, total, page, pages


def _csv_cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return fmt_dt(v)
    s = str(v)
    # 避免 CSV 公式注入（攻擊者可以控制 strUserId、User-Agent 等欄位）
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def csv_response(filename: str, header: list[str], rows: list[list]) -> Response:
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow([_csv_cell(c) for c in r])
    return Response(buf.getvalue(), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def page_args(**override) -> dict:
    args = {k: v for k, v in request.args.items() if k != "page"}
    args.update(override)
    return args


# ---------------------------------------------------------------- 總覽

@bp.route("/")
@bp.route("/Default.aspx")
@auth.admin_required
def overview():
    stats = db.one(
        """SELECT
            (SELECT count(*) FROM sso_guid WHERE created_at > now() - interval '24 hours' AND issuer='PORTAL') AS guid_portal,
            (SELECT count(*) FROM sso_guid WHERE created_at > now() - interval '24 hours' AND issuer='WS') AS guid_ws,
            (SELECT count(*) FROM ws_audit WHERE ts > now() - interval '24 hours') AS ws_calls,
            (SELECT count(*) FROM ws_audit WHERE ts > now() - interval '24 hours' AND client_id IS NULL) AS ws_anon,
            (SELECT count(*) FROM ws_audit WHERE ts > now() - interval '24 hours' AND fault IS NOT NULL) AS ws_fault,
            (SELECT count(*) FROM portal_login_log WHERE ts > now() - interval '24 hours' AND NOT success) AS login_fail,
            (SELECT count(*) FROM accounts WHERE locked_until > now()) AS locked"""
    )
    recent = db.query(
        """SELECT g.*, a.display_name, a.account_type FROM sso_guid g
           LEFT JOIN accounts a ON a.user_id = g.user_id
           WHERE g.issuer = 'WS' ORDER BY g.created_at DESC LIMIT 10"""
    )
    return render_template("admin/overview.html", stats=stats, recent=recent, zone=auth.ip_zone, tab="overview")


# ---------------------------------------------------------------- GUID 簽發紀錄

@bp.route("/GuidLog.aspx")
@auth.admin_required
def guid_log():
    f = Filters()
    issuer = f.choice("issuer", {"PORTAL", "WS"})
    if issuer:
        f.add("g.issuer = %s", issuer)
    f.ip("ip", "g.client_ip")
    f.zone("zone", "g.client_ip")
    f.user("user", "g.user_id")
    used = f.choice("used", {"yes", "no"})
    if used == "yes":
        f.add("g.consumed_at IS NOT NULL")
    elif used == "no":
        f.add("g.consumed_at IS NULL")
    f.dates("g.created_at")
    base = ("SELECT g.*, a.display_name, a.account_type, a.unit_code FROM sso_guid g"
            " LEFT JOIN accounts a ON a.user_id = g.user_id")
    if request.args.get("format") == "csv":
        rows = db.query(f"{base}{f.sql()} ORDER BY g.created_at DESC LIMIT 20000", f.params)
        return csv_response("guid_log.csv",
                            ["created_at", "guid", "user_id", "display_name", "issuer", "audience", "client_ip", "zone",
                             "user_agent", "expires_at", "consumed_at", "consumed_by", "consumed_ip"],
                            [[r["created_at"], mask_guids(r["guid"]), r["user_id"], r["display_name"], r["issuer"], r["audience"],
                              r["client_ip"], auth.ip_zone(r["client_ip"]), r["user_agent"], r["expires_at"],
                              r["consumed_at"], r["consumed_by"], r["consumed_ip"]] for r in rows])
    rows, total, page, pages = paged(base, "SELECT count(*) AS n FROM sso_guid g", f, "g.created_at DESC")
    return render_template("admin/guid_log.html", rows=rows, total=total, page=page, pages=pages, f=f.values,
                           zone=auth.ip_zone, page_args=page_args, tab="guid")


# ---------------------------------------------------------------- Web Service 呼叫紀錄

@bp.route("/WsLog.aspx")
@auth.admin_required
def ws_log():
    f = Filters()
    op = f.choice("op", set(OPS))
    if op:
        f.add("w.operation = %s", op)
    client = f.text("client")
    if client == "(none)":
        f.add("w.client_id IS NULL")
    elif client:
        f.add("w.client_id = %s", client)
    f.ip("ip", "w.client_ip")
    f.zone("zone", "w.client_ip")
    fault = f.choice("fault", {"yes", "no"})
    if fault == "yes":
        f.add("w.fault IS NOT NULL")
    elif fault == "no":
        f.add("w.fault IS NULL")
    f.dates("w.ts")
    base = "SELECT w.* FROM ws_audit w"
    if request.args.get("format") == "csv":
        rows = db.query(f"{base}{f.sql()} ORDER BY w.ts DESC LIMIT 20000", f.params)
        return csv_response("ws_audit.csv",
                            ["ts", "client_ip", "zone", "operation", "client_id", "soap_version", "params", "result",
                             "fault", "user_agent"],
                            [[r["ts"], r["client_ip"], auth.ip_zone(r["client_ip"]), r["operation"], r["client_id"],
                              r["soap_version"], mask_guids(r["params"]), mask_guids(r["result"]), r["fault"], r["user_agent"]] for r in rows])
    rows, total, page, pages = paged(base, "SELECT count(*) AS n FROM ws_audit w", f, "w.ts DESC")
    clients = [r["client_id"] for r in db.query("SELECT client_id FROM ws_clients ORDER BY client_id")]
    return render_template("admin/ws_log.html", rows=rows, total=total, page=page, pages=pages, f=f.values,
                           zone=auth.ip_zone, page_args=page_args, tab="ws",
                           op_options=[("", "全部")] + [(o, o) for o in OPS],
                           client_options=[("", "全部"), ("(none)", "（未帶）")] + [(c, c) for c in clients])


# ---------------------------------------------------------------- Portal 登入紀錄

@bp.route("/LoginLog.aspx")
@auth.admin_required
def login_log():
    f = Filters()
    f.user("user", "l.user_id")
    f.ip("ip", "l.client_ip")
    f.zone("zone", "l.client_ip")
    result = f.choice("result", {"ok", "fail"})
    if result == "ok":
        f.add("l.success")
    elif result == "fail":
        f.add("NOT l.success")
    f.dates("l.ts")
    base = "SELECT l.*, a.display_name FROM portal_login_log l LEFT JOIN accounts a ON a.user_id = l.user_id"
    rows, total, page, pages = paged(base, "SELECT count(*) AS n FROM portal_login_log l", f, "l.ts DESC")
    return render_template("admin/login_log.html", rows=rows, total=total, page=page, pages=pages, f=f.values,
                           zone=auth.ip_zone, page_args=page_args, tab="login")


# ---------------------------------------------------------------- 帳號管理

@bp.route("/Accounts.aspx")
@auth.admin_required
def accounts():
    f = Filters()
    q = f.text("q")
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        f.add("(a.user_id LIKE %s OR a.display_name LIKE %s)", escaped.lower() + "%", "%" + escaped + "%")
    t = f.choice("type", set(auth.ACCOUNT_TYPES))
    if t:
        f.add("a.account_type = %s", t)
    st = f.choice("status", {"active", "disabled", "locked"})
    if st == "locked":
        f.add("a.locked_until > now()")
    elif st:
        f.add("a.status = %s", st)
    unit = f.text("unit")
    if unit:
        f.add("a.unit_code = %s", unit)
    base = ("SELECT a.user_id, a.display_name, a.account_type, a.unit_code, u.name AS unit_name, a.title, a.status,"
            " a.locked_until > now() AS locked, a.last_login_at, a.is_sso_admin"
            " FROM accounts a LEFT JOIN units u ON u.unit_code = a.unit_code")
    rows, total, page, pages = paged(base, "SELECT count(*) AS n FROM accounts a", f, "a.account_type, a.user_id")
    units = db.query("SELECT unit_code, name FROM units ORDER BY sort")
    return render_template("admin/accounts.html", rows=rows, total=total, page=page, pages=pages, f=f.values,
                           types=auth.ACCOUNT_TYPES, units=units, page_args=page_args, tab="accounts")


ACCOUNT_ACTIONS = {
    "unlock": ("UPDATE accounts SET failed_logins=0, locked_until=NULL WHERE user_id=%s", "已解除鎖定。"),
    "disable": ("UPDATE accounts SET status='disabled' WHERE user_id=%s", "帳號已停用。"),
    "enable": ("UPDATE accounts SET status='active' WHERE user_id=%s", "帳號已啟用。"),
    "revoke": ("UPDATE portal_sessions SET revoked=true WHERE user_id=%s AND NOT revoked", "已強制登出所有工作階段。"),
}


@bp.route("/Account.aspx", methods=["GET", "POST"])
@auth.admin_required
def account():
    uid = (request.args.get("id") or "").strip().lower()
    acct = db.one(
        "SELECT a.*, u.name AS unit_name, a.locked_until > now() AS locked"
        " FROM accounts a LEFT JOIN units u ON u.unit_code = a.unit_code WHERE a.user_id=%s",
        (uid,),
    )
    if not acct:
        return render_template("message.html", title="查無帳號", message="找不到這個帳號。",
                               back=url_for("admin.accounts")), 404
    if request.method == "POST":
        action = request.form.get("action", "")
        if action in ACCOUNT_ACTIONS and not (action == "disable" and uid == g.user["user_id"]):
            db.execute(ACCOUNT_ACTIONS[action][0], (uid,))
            if action == "disable":
                db.execute("UPDATE portal_sessions SET revoked=true WHERE user_id=%s", (uid,))
            return redirect(url_for("admin.account", id=uid, done=action))
        return redirect(url_for("admin.account", id=uid))
    logins = db.query("SELECT * FROM portal_login_log WHERE user_id=%s ORDER BY ts DESC LIMIT 20", (uid,))
    guids = db.query("SELECT * FROM sso_guid WHERE user_id=%s ORDER BY created_at DESC LIMIT 20", (uid,))
    sessions = db.query(
        "SELECT * FROM portal_sessions WHERE user_id=%s AND NOT revoked AND expires_at > now() ORDER BY created_at DESC",
        (uid,),
    )
    done = ACCOUNT_ACTIONS.get(request.args.get("done", ""), (None, None))[1]
    return render_template("admin/account.html", a=acct, logins=logins, guids=guids, sessions=sessions, done=done,
                           types=auth.ACCOUNT_TYPES, zone=auth.ip_zone, tab="accounts")
