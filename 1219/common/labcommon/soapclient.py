"""SSOGUID.asmx 的 SOAP 1.1 用戶端（子系統用）。"""

from xml.sax.saxutils import escape

import requests
from lxml import etree

NS = "http://tempuri.org/"
SOAP11 = "http://schemas.xmlsoap.org/soap/envelope/"


class SoapFault(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class SsoWsClient:
    def __init__(self, url: str, client_id: str | None = None, client_secret: str | None = None, timeout: float = 5):
        self.url = url
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout = timeout
        self.session = requests.Session()

    def _call(self, op: str, params: dict[str, str], with_auth: bool = True) -> etree._Element:
        header = ""
        if with_auth and self.client_id:
            header = (
                "<soap:Header>"
                f'<AuthHeader xmlns="{NS}">'
                f"<ClientId>{escape(self.client_id)}</ClientId>"
                f"<ClientSecret>{escape(self.client_secret or '')}</ClientSecret>"
                "</AuthHeader>"
                "</soap:Header>"
            )
        body = "".join(f"<{k}>{escape(v or '')}</{k}>" for k, v in params.items())
        envelope = (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<soap:Envelope xmlns:soap="{SOAP11}">'
            f"{header}<soap:Body><{op} xmlns=\"{NS}\">{body}</{op}></soap:Body></soap:Envelope>"
        )
        resp = self.session.post(
            self.url,
            data=envelope.encode(),
            headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{NS}{op}"'},
            timeout=self.timeout,
        )
        doc = etree.fromstring(resp.content)
        fault = doc.find(f".//{{{SOAP11}}}Fault")
        if fault is not None:
            raise SoapFault(fault.findtext("faultcode") or "", fault.findtext("faultstring") or "")
        result = doc.find(f".//{{{NS}}}{op}Result")
        if result is None:
            raise SoapFault("soap:Client", "missing result element")
        return result

    def get_guid_value(self, user_id: str) -> str:
        return (self._call("GetGUIDValue", {"strUserId": user_id}).text or "").strip()

    def get_user_id_by_guid(self, guid: str, audience: str = "") -> str:
        return (self._call("GetUserIdByGUID", {"strGUID": guid, "strAudience": audience}).text or "").strip()

    def authenticate_user(self, user_id: str, password: str) -> str:
        return (self._call("AuthenticateUser", {"strUserId": user_id, "strPassword": password}).text or "").strip()

    def get_user_profile(self, user_id: str) -> dict | None:
        el = self._call("GetUserProfile", {"strUserId": user_id})
        profile = {etree.QName(child).localname: (child.text or "") for child in el}
        return profile if profile.get("UserId") else None
