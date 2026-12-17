"""/SSOWS/SSOGUID.asmx —— 模仿 .NET Framework 4 ASMX Web Service。

刻意的漏洞：vulnerable 模式下 GetGUIDValue 不檢查 AuthHeader，任何人都能替任意帳號產生 GUID。
"""

import ipaddress
import json
import re
import uuid
from dataclasses import dataclass, field
from xml.sax.saxutils import escape, quoteattr

from flask import Blueprint, Response, current_app, render_template, request
from lxml import etree
from markupsafe import Markup

from labcommon import db
from labcommon.config import is_patched

import auth

bp = Blueprint("asmx", __name__)

NS = "http://tempuri.org/"
SOAP11 = "http://schemas.xmlsoap.org/soap/envelope/"
SOAP12 = "http://www.w3.org/2003/05/soap-envelope"
SERVICE = "SSOGUID"
PATH = "/SSOWS/SSOGUID.asmx"

PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False,
                         huge_tree=False, remove_comments=True)

PROFILE_FIELDS = ["UserId", "DisplayName", "AccountType", "UnitCode", "UnitName", "Title", "Email", "Status"]

# 依字母排序，跟 ASMX 說明頁一致
OPS = {
    "AuthenticateUser": {"params": ["strUserId", "strPassword"], "auth": True, "result": "string"},
    "GetGUIDValue": {"params": ["strUserId"], "auth": False, "result": "string"},
    "GetUserIdByGUID": {"params": ["strGUID", "strAudience"], "auth": True, "result": "string"},
    "GetUserProfile": {"params": ["strUserId"], "auth": True, "result": "UserProfile"},
    "HelloWorld": {"params": [], "auth": False, "result": "string"},
}


def has_auth_header(op: str) -> bool:
    """WSDL 上有沒有宣告 AuthHeader。修補模式下 GetGUIDValue 也會要求。"""
    return OPS[op]["auth"] or (op == "GetGUIDValue" and is_patched())


def service_url() -> str:
    return request.host_url.rstrip("/") + PATH


# ================================================================ SOAP 錯誤

class Fault(Exception):
    def __init__(self, kind: str, message: str, audit: str | None = None):
        super().__init__(message)
        self.kind = kind          # Client / Server / VersionMismatch
        self.message = message
        self.audit = audit or message


def _stack(*frames: str) -> str:
    return "".join(f"\n   at {f}" for f in frames)


def unauthorized(reason: str) -> Fault:
    return Fault("Client", "Unauthorized client.", audit=f"Unauthorized client. ({reason})")


def server_error(message: str) -> Fault:
    return Fault("Server", f"Server was unable to process request. ---> {message}")


def read_error(detail: str) -> Fault:
    return Fault("Client", f"Server was unable to read request. ---> {detail}")


# ================================================================ 呼叫內容與稽核

@dataclass
class Call:
    version: str = "1.1"
    operation: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    params: dict = field(default_factory=dict)
    result: str | None = None


def audit(call: Call, fault: str | None):
    shown = {k: ("********" if k == "strPassword" and v is not None else v) for k, v in call.params.items()}
    db.execute(
        "INSERT INTO ws_audit (client_ip, operation, client_id, soap_version, params, result, fault, user_agent)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (auth.client_ip(), (call.operation or "")[:120] or None, (call.client_id or "")[:120] or None,
         call.version, json.dumps(shown, ensure_ascii=False), (call.result or "")[:300] or None,
         fault[:1000] if fault else None, auth.user_agent()),
    )


def authorize(call: Call, op: str):
    if call.client_id is None:
        raise unauthorized("missing AuthHeader")
    client = db.one("SELECT * FROM ws_clients WHERE client_id=%s", (call.client_id,))
    if not client or not client["enabled"]:
        raise unauthorized("unknown or disabled client")
    if not auth.safe_check(client["secret_hash"], call.client_secret or ""):
        raise unauthorized("bad secret")
    if op not in client["allowed_ops"]:
        raise unauthorized(f"operation {op} not granted")
    try:
        addr = ipaddress.ip_address(auth.client_ip() or "")
    except ValueError:
        raise unauthorized("source IP unknown")
    if not any(addr in net for net in client["allowed_cidrs"]):
        raise unauthorized(f"source IP {addr} not allowed")


# ================================================================ Operations

def op_hello_world(call: Call):
    return "Hello World"


def op_get_guid_value(call: Call, strUserId):
    if is_patched():
        authorize(call, "GetGUIDValue")
    # 漏洞所在：vulnerable 模式完全沒有呼叫 authorize()
    if strUserId is None:
        raise server_error("Object reference not set to an instance of an object.")
    user_id = strUserId.strip().lower()
    if len(user_id) > 50:
        raise server_error("String or binary data would be truncated.\r\nThe statement has been terminated.")
    if is_patched() and not db.one("SELECT 1 FROM accounts WHERE user_id=%s AND status='active'", (user_id,)):
        raise server_error("Invalid user.")
    guid = uuid.uuid4()
    db.execute(
        "INSERT INTO sso_guid (guid, user_id, issuer, audience, client_ip, user_agent, expires_at)"
        " VALUES (%s,%s,'WS',NULL,%s,%s, now() + make_interval(secs => %s))",
        (guid, user_id, auth.client_ip(), auth.user_agent(), auth.guid_ttl()),
    )
    return str(guid)


def _parse_guid(value):
    if value is None:
        raise server_error("Value cannot be null.\r\nParameter name: g")
    try:
        return uuid.UUID(value.strip())
    except ValueError:
        raise server_error("Guid should contain 32 digits with 4 dashes (xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx).")


def op_get_user_id_by_guid(call: Call, strGUID, strAudience):
    authorize(call, "GetUserIdByGUID")
    guid = _parse_guid(strGUID)
    if is_patched():
        if not strAudience:
            return ""
        row = db.one(
            """UPDATE sso_guid SET consumed_at = now(), consumed_by = %(c)s, consumed_ip = %(ip)s
               WHERE guid = %(g)s AND issuer = 'PORTAL' AND audience = %(a)s
                 AND expires_at > now() AND consumed_at IS NULL
               RETURNING user_id""",
            {"c": call.client_id, "ip": auth.client_ip(), "g": guid, "a": strAudience},
        )
    else:
        # 只看存在與未過期；記錄第一次使用但不強制一次性
        row = db.one(
            """UPDATE sso_guid SET consumed_at = COALESCE(consumed_at, now()),
                                   consumed_by = COALESCE(consumed_by, %(c)s),
                                   consumed_ip = COALESCE(consumed_ip, %(ip)s)
               WHERE guid = %(g)s AND expires_at > now()
               RETURNING user_id""",
            {"c": call.client_id, "ip": auth.client_ip(), "g": guid},
        )
    return row["user_id"] if row else ""


def op_authenticate_user(call: Call, strUserId, strPassword):
    authorize(call, "AuthenticateUser")
    if strUserId is None or strPassword is None:
        raise server_error("Object reference not set to an instance of an object.")
    status, _acct = auth.check_credentials(strUserId, strPassword, via=call.client_id)
    return status


def op_get_user_profile(call: Call, strUserId):
    authorize(call, "GetUserProfile")
    if strUserId is None:
        raise server_error("Object reference not set to an instance of an object.")
    row = db.one(
        """SELECT a.user_id, a.display_name, a.account_type, a.unit_code, u.name AS unit_name, a.title, a.email, a.status
           FROM accounts a LEFT JOIN units u ON u.unit_code = a.unit_code WHERE a.user_id = %s""",
        (strUserId.strip().lower(),),
    )
    if not row:
        return {}
    return dict(zip(PROFILE_FIELDS, [row["user_id"], row["display_name"], row["account_type"], row["unit_code"],
                                     row["unit_name"], row["title"], row["email"], row["status"]]))


HANDLERS = {
    "AuthenticateUser": op_authenticate_user,
    "GetGUIDValue": op_get_guid_value,
    "GetUserIdByGUID": op_get_user_id_by_guid,
    "GetUserProfile": op_get_user_profile,
    "HelloWorld": op_hello_world,
}


# ================================================================ SOAP 封包

def _env_ns(version: str) -> str:
    return SOAP11 if version == "1.1" else SOAP12


def _content_type(version: str) -> str:
    return "text/xml; charset=utf-8" if version == "1.1" else "application/soap+xml; charset=utf-8"


def _envelope(version: str, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<soap:Envelope xmlns:soap="{_env_ns(version)}" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
        f' xmlns:xsd="http://www.w3.org/2001/XMLSchema"><soap:Body>{body}</soap:Body></soap:Envelope>'
    )


def _result_xml(op: str, value) -> str:
    tag = f"{op}Result"
    if isinstance(value, dict):
        inner = "".join(f"<{k}>{escape(str(value[k]))}</{k}>" for k in PROFILE_FIELDS if value.get(k) is not None)
        return f"<{tag}>{inner}</{tag}>" if inner else f"<{tag} />"
    return f"<{tag}>{escape(value)}</{tag}>" if value else f"<{tag} />"


def ok_response(call: Call, value) -> Response:
    body = f'<{call.operation}Response xmlns="{NS}">{_result_xml(call.operation, value)}</{call.operation}Response>'
    return Response(_envelope(call.version, body), status=200, content_type=_content_type(call.version))


def fault_response(version: str, fault: Fault) -> Response:
    if version == "1.1":
        code = {"Client": "soap:Client", "Server": "soap:Server", "VersionMismatch": "soap:VersionMismatch"}[fault.kind]
        body = f"<soap:Fault><faultcode>{code}</faultcode><faultstring>{escape(fault.message)}</faultstring><detail /></soap:Fault>"
    else:
        code = {"Client": "soap:Sender", "Server": "soap:Receiver", "VersionMismatch": "soap:VersionMismatch"}[fault.kind]
        body = (f"<soap:Fault><soap:Code><soap:Value>{code}</soap:Value></soap:Code>"
                f'<soap:Reason><soap:Text xml:lang="en">{escape(fault.message)}</soap:Text></soap:Reason>'
                "<soap:Detail /></soap:Fault>")
    return Response(_envelope(version, body), status=500, content_type=_content_type(version))


def ysod(message: str, exc_type: str = "System.InvalidOperationException", status: int = 500) -> Response:
    html = render_template("asmx_ysod.html", message=message, exc_type=exc_type)
    return Response(html, status=status, content_type="text/html; charset=utf-8")


# ================================================================ 分派

def _route(call: Call, action: str, env, env_ns: str) -> etree._Element:
    body = env.find(f"{{{env_ns}}}Body")
    first = None if body is None else next((c for c in body if isinstance(c.tag, str)), None)
    if action:
        op = action[len(NS):] if action.startswith(NS) else None
        if op not in OPS:
            call.operation = action
            raise Fault("Client", f"System.Web.Services.Protocols.SoapException: Server did not recognize the value of "
                                  f"HTTP Header SOAPAction: {action}." + _stack(
                                      "System.Web.Services.Protocols.Soap11ServerProtocolHelper.RouteRequest()",
                                      "System.Web.Services.Protocols.SoapServerProtocol.RouteRequest(SoapServerMessage message)",
                                      "System.Web.Services.Protocols.SoapServerProtocol.Initialize()"))
    elif call.version == "1.2" and first is not None and etree.QName(first).namespace == NS \
            and etree.QName(first).localname in OPS:
        op = etree.QName(first).localname
    else:
        raise Fault("Client", "System.Web.Services.Protocols.SoapException: Server did not recognize the value of "
                              "HTTP Header SOAPAction: ." + _stack(
                                  "System.Web.Services.Protocols.Soap11ServerProtocolHelper.RouteRequest()",
                                  "System.Web.Services.Protocols.SoapServerProtocol.RouteRequest(SoapServerMessage message)"))
    call.operation = op
    if first is None:
        raise read_error("There is an error in XML document (1, 1). ---> Root element is missing.")
    qn = etree.QName(first)
    if qn.namespace != NS or qn.localname != op:
        ns_txt = qn.namespace or ""
        raise read_error(f"There is an error in XML document ({first.sourceline or 1}, 2). ---> "
                         f"<{qn.localname} xmlns='{ns_txt}'> was not expected.")
    return first


def handle_soap() -> Response:
    call = Call()
    mimetype = (request.mimetype or "").lower()
    if mimetype == "text/xml":
        call.version = "1.1"
        action = (request.headers.get("SOAPAction") or "").strip().strip('"')
    elif mimetype == "application/soap+xml":
        call.version = "1.2"
        action = (request.mimetype_params.get("action") or "").strip().strip('"')
    else:
        call.version = "-"
        msg = f"Request format is invalid: {request.content_type or ''}."
        audit(call, msg)
        return ysod(msg)

    if action:
        call.operation = action[len(NS):] if action.startswith(NS) else action
    try:
        env_ns = _env_ns(call.version)
        try:
            doc = etree.fromstring(request.get_data(), PARSER)
        except etree.XMLSyntaxError:
            raise read_error("There is an error in XML document (1, 1). ---> "
                             "Data at the root level is invalid. Line 1, position 1.")
        if doc.getroottree().docinfo.doctype:
            raise read_error("There is an error in XML document (1, 1). ---> "
                             "For security reasons DTD is prohibited in this XML document.")
        root = etree.QName(doc)
        if root.localname != "Envelope" or root.namespace != env_ns:
            raise Fault("VersionMismatch", f"Possible SOAP version mismatch: Envelope namespace {root.namespace or ''} "
                                           f"was unexpected. Expecting {env_ns}.")
        header = doc.find(f"{{{env_ns}}}Header/{{{NS}}}AuthHeader")
        if header is not None:
            call.client_id = header.findtext(f"{{{NS}}}ClientId")
            call.client_secret = header.findtext(f"{{{NS}}}ClientSecret")
        op_el = _route(call, action, doc, env_ns)
        for p in OPS[call.operation]["params"]:
            el = op_el.find(f"{{{NS}}}{p}")
            call.params[p] = None if el is None else (el.text or "")
        try:
            value = HANDLERS[call.operation](call, **call.params)
        except Fault:
            raise
        except Exception:
            current_app.logger.exception("SOAP operation %s failed", call.operation)
            raise server_error("An error occurred while processing the request.")
        call.result = json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else value
        audit(call, None)
        return ok_response(call, value)
    except Fault as f:
        audit(call, f.audit)
        return fault_response(call.version, f)


# ================================================================ 說明頁、WSDL、disco

def _sample(op: str, version: str, host: str) -> tuple[Markup, Markup]:
    """產生 ?op= 頁面的 SOAP 範例；{{v:xxx}} 會轉成灰色斜體的佔位字。"""
    p = "soap" if version == "1.1" else "soap12"
    ns = _env_ns(version)
    params = OPS[op]["params"]
    header = ""
    if has_auth_header(op):
        header = (f"  <{p}:Header>\n    <AuthHeader xmlns=\"{NS}\">\n"
                  "      <ClientId>{{v:string}}</ClientId>\n      <ClientSecret>{{v:string}}</ClientSecret>\n"
                  f"    </AuthHeader>\n  </{p}:Header>\n")
    if params:
        inner = "".join(f"      <{x}>{{{{v:string}}}}</{x}>\n" for x in params)
        call_el = f"    <{op} xmlns=\"{NS}\">\n{inner}    </{op}>\n"
    else:
        call_el = f"    <{op} xmlns=\"{NS}\" />\n"
    if OPS[op]["result"] == "UserProfile":
        fields = "".join(f"        <{f}>{{{{v:string}}}}</{f}>\n" for f in PROFILE_FIELDS)
        result = f"      <{op}Result>\n{fields}      </{op}Result>\n"
    else:
        result = f"      <{op}Result>{{{{v:string}}}}</{op}Result>\n"
    env_open = (f'<?xml version="1.0" encoding="utf-8"?>\n<{p}:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
                f' xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:{p}="{ns}">\n')
    if version == "1.1":
        req_head = (f"POST {PATH} HTTP/1.1\nHost: {host}\nContent-Type: text/xml; charset=utf-8\n"
                    f"Content-Length: {{{{v:length}}}}\nSOAPAction: \"{NS}{op}\"\n\n")
        resp_head = "HTTP/1.1 200 OK\nContent-Type: text/xml; charset=utf-8\nContent-Length: {{v:length}}\n\n"
    else:
        req_head = (f"POST {PATH} HTTP/1.1\nHost: {host}\nContent-Type: application/soap+xml; charset=utf-8\n"
                    "Content-Length: {{v:length}}\n\n")
        resp_head = "HTTP/1.1 200 OK\nContent-Type: application/soap+xml; charset=utf-8\nContent-Length: {{v:length}}\n\n"
    req = req_head + env_open + header + f"  <{p}:Body>\n{call_el}  </{p}:Body>\n</{p}:Envelope>"
    resp = (resp_head + env_open + f"  <{p}:Body>\n    <{op}Response xmlns=\"{NS}\">\n{result}"
            f"    </{op}Response>\n  </{p}:Body>\n</{p}:Envelope>")

    def mark(text: str) -> Markup:
        return Markup(re.sub(r"\{\{v:(\w+)\}\}", r'<font class=value>\1</font>', str(escape(text))))
    return mark(req), mark(resp)


def build_wsdl(location: str) -> str:
    s = []
    s.append('<?xml version="1.0" encoding="utf-8"?>\n'
             '<wsdl:definitions xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/" '
             'xmlns:tm="http://microsoft.com/wsdl/mime/textMatching/" xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/" '
             'xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/" xmlns:tns="http://tempuri.org/" '
             'xmlns:s="http://www.w3.org/2001/XMLSchema" xmlns:soap12="http://schemas.xmlsoap.org/wsdl/soap12/" '
             'xmlns:http="http://schemas.xmlsoap.org/wsdl/http/" targetNamespace="http://tempuri.org/" '
             'xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/">\n')
    s.append('  <wsdl:types>\n    <s:schema elementFormDefault="qualified" targetNamespace="http://tempuri.org/">\n')
    for op, meta in OPS.items():
        if meta["params"]:
            items = "".join(f'            <s:element minOccurs="0" maxOccurs="1" name="{p}" type="s:string" />\n'
                            for p in meta["params"])
            s.append(f'      <s:element name="{op}">\n        <s:complexType>\n          <s:sequence>\n{items}'
                     '          </s:sequence>\n        </s:complexType>\n      </s:element>\n')
        else:
            s.append(f'      <s:element name="{op}">\n        <s:complexType />\n      </s:element>\n')
        rtype = "tns:UserProfile" if meta["result"] == "UserProfile" else "s:string"
        s.append(f'      <s:element name="{op}Response">\n        <s:complexType>\n          <s:sequence>\n'
                 f'            <s:element minOccurs="0" maxOccurs="1" name="{op}Result" type="{rtype}" />\n'
                 '          </s:sequence>\n        </s:complexType>\n      </s:element>\n')
    s.append('      <s:element name="AuthHeader" type="tns:AuthHeader" />\n'
             '      <s:complexType name="AuthHeader">\n        <s:sequence>\n'
             '          <s:element minOccurs="0" maxOccurs="1" name="ClientId" type="s:string" />\n'
             '          <s:element minOccurs="0" maxOccurs="1" name="ClientSecret" type="s:string" />\n'
             '        </s:sequence>\n        <s:anyAttribute />\n      </s:complexType>\n')
    fields = "".join(f'          <s:element minOccurs="0" maxOccurs="1" name="{f}" type="s:string" />\n' for f in PROFILE_FIELDS)
    s.append(f'      <s:complexType name="UserProfile">\n        <s:sequence>\n{fields}        </s:sequence>\n'
             '      </s:complexType>\n    </s:schema>\n  </wsdl:types>\n')
    for op in OPS:
        s.append(f'  <wsdl:message name="{op}SoapIn">\n    <wsdl:part name="parameters" element="tns:{op}" />\n  </wsdl:message>\n'
                 f'  <wsdl:message name="{op}SoapOut">\n    <wsdl:part name="parameters" element="tns:{op}Response" />\n  </wsdl:message>\n')
        if has_auth_header(op):
            s.append(f'  <wsdl:message name="{op}AuthHeader">\n    <wsdl:part name="AuthHeader" element="tns:AuthHeader" />\n  </wsdl:message>\n')
    s.append(f'  <wsdl:portType name="{SERVICE}Soap">\n')
    for op in OPS:
        s.append(f'    <wsdl:operation name="{op}">\n      <wsdl:input message="tns:{op}SoapIn" />\n'
                 f'      <wsdl:output message="tns:{op}SoapOut" />\n    </wsdl:operation>\n')
    s.append('  </wsdl:portType>\n')
    for binding, pfx in ((f"{SERVICE}Soap", "soap"), (f"{SERVICE}Soap12", "soap12")):
        s.append(f'  <wsdl:binding name="{binding}" type="tns:{SERVICE}Soap">\n'
                 f'    <{pfx}:binding transport="http://schemas.xmlsoap.org/soap/http" />\n')
        for op in OPS:
            hdr = (f'\n        <{pfx}:header message="tns:{op}AuthHeader" part="AuthHeader" use="literal" />'
                   if has_auth_header(op) else "")
            s.append(f'    <wsdl:operation name="{op}">\n'
                     f'      <{pfx}:operation soapAction="http://tempuri.org/{op}" style="document" />\n'
                     f'      <wsdl:input>\n        <{pfx}:body use="literal" />{hdr}\n      </wsdl:input>\n'
                     f'      <wsdl:output>\n        <{pfx}:body use="literal" />{hdr}\n      </wsdl:output>\n'
                     '    </wsdl:operation>\n')
        s.append('  </wsdl:binding>\n')
    loc = escape(location, {'"': "&quot;"})
    s.append(f'  <wsdl:service name="{SERVICE}">\n'
             f'    <wsdl:port name="{SERVICE}Soap" binding="tns:{SERVICE}Soap">\n      <soap:address location="{loc}" />\n    </wsdl:port>\n'
             f'    <wsdl:port name="{SERVICE}Soap12" binding="tns:{SERVICE}Soap12">\n      <soap12:address location="{loc}" />\n    </wsdl:port>\n'
             '  </wsdl:service>\n</wsdl:definitions>')
    return "".join(s)


def build_disco(location: str) -> str:
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<discovery xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns="http://schemas.xmlsoap.org/disco/">\n'
            f'  <contractRef ref={quoteattr(location + "?wsdl")} docRef={quoteattr(location)} xmlns="http://schemas.xmlsoap.org/disco/scl/" />\n'
            f'  <soap address={quoteattr(location)} xmlns:q1="http://tempuri.org/" binding="q1:{SERVICE}Soap" xmlns="http://schemas.xmlsoap.org/disco/soap/" />\n'
            f'  <soap address={quoteattr(location)} xmlns:q2="http://tempuri.org/" binding="q2:{SERVICE}Soap12" xmlns="http://schemas.xmlsoap.org/disco/soap/" />\n'
            '</discovery>')


# ================================================================ 路由

@bp.route(PATH, methods=["GET", "POST"])
def service():
    if request.method == "POST":
        return handle_soap()
    keys = {k.lower(): v for k, v in request.args.items()}
    raw = request.query_string.decode("latin-1").lower()
    if raw == "wsdl" or "wsdl" in keys:
        return Response(build_wsdl(service_url()), content_type="text/xml; charset=utf-8")
    if raw == "disco" or "disco" in keys:
        return Response(build_disco(service_url()), content_type="text/xml; charset=utf-8")
    if "op" in keys:
        op = next((o for o in OPS if o.lower() == keys["op"].lower()), None)
        if op:
            req11, resp11 = _sample(op, "1.1", request.host)
            req12, resp12 = _sample(op, "1.2", request.host)
            return render_template("asmx_op.html", service=SERVICE, op=op,
                                   req11=req11, resp11=resp11, req12=req12, resp12=resp12)
    return render_template("asmx_help.html", service=SERVICE, ops=list(OPS))


@bp.route(PATH + "/<path:rest>", methods=["GET", "POST"])
def unknown_protocol(rest):
    msg = f"Request format is unrecognized for URL unexpectedly ending in '/{rest}'."
    if request.method == "POST":
        call = Call(version="HTTP POST", operation=rest[:120],
                    params={k: v for k, v in request.form.items() if k != "strPassword"})
        audit(call, msg)
    return ysod(msg)


@bp.route("/SSOWS/")
def ssows_dir():
    return render_template("iis_error.html", code="403", title="403 - 禁止: 存取被拒。",
                           detail="您沒有權限使用所提供的認證檢視此目錄或頁面。"), 403
