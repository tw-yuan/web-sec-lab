"""模仿 ASP.NET WebForms 的外觀細節：.ASPXAUTH 票據、SessionId、ViewState 隱藏欄位、IIS 標頭。"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SESSION_ALPHABET = "abcdefghijklmnopqrstuvwxyz012345"


def new_session_id() -> str:
    return "".join(secrets.choice(_SESSION_ALPHABET) for _ in range(24))


class FormsAuth:
    """AES-256-GCM 加密的表單驗證票據，輸出大寫 hex（看起來像真的 .ASPXAUTH）。"""

    _PAD_TO = 100  # 12 nonce + 100 密文 + 16 tag = 128 bytes = 256 hex，與真實票據等長

    def __init__(self, key_hex: str, cookie_name: str = ".ASPXAUTH", timeout_minutes: int = 30):
        key = bytes.fromhex(key_hex)
        if len(key) != 32:
            raise ValueError("machine key 必須是 32 bytes（64 hex）")
        self._aead = AESGCM(key)
        self.cookie_name = cookie_name
        self.timeout = timeout_minutes * 60

    def issue(self, user_id: str, data: dict | None = None) -> tuple[str, datetime]:
        now = int(time.time())
        payload = {"uid": user_id, "iat": now, "exp": now + self.timeout, **(data or {})}
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()
        size = max(self._PAD_TO, -(-len(raw) // 16) * 16)
        raw = raw.ljust(size, b" ")
        nonce = os.urandom(12)
        token = (nonce + self._aead.encrypt(nonce, raw, b"FormsAuth")).hex().upper()
        return token, datetime.fromtimestamp(payload["exp"], tz=timezone.utc)

    def read(self, token: str | None) -> dict | None:
        if not token:
            return None
        try:
            blob = bytes.fromhex(token)
            payload = json.loads(self._aead.decrypt(blob[:12], blob[12:], b"FormsAuth"))
        except Exception:
            return None
        if payload.get("exp", 0) < time.time():
            return None
        return payload


def _blob(page_key: str, prefix: bytes, length: int) -> str:
    seed = hashlib.sha256(page_key.encode()).digest()
    out = bytearray(prefix)
    counter = 0
    while len(out) < length:
        out += hmac.new(seed, counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    return base64.b64encode(bytes(out[:length])).decode()


def viewstate(page_key: str) -> str:
    return _blob("vs:" + page_key, b"\xff\x01\x0f\x0f\x64\x0f\x16\x02", 186)


def viewstate_generator(page_key: str) -> str:
    return hashlib.md5(page_key.encode()).hexdigest()[:8].upper()


def eventvalidation(page_key: str) -> str:
    return _blob("ev:" + page_key, b"\xff\x01\x64\x02\x05", 96)


def apply_iis_headers(response):
    response.headers["X-AspNet-Version"] = "4.0.30319"
    response.headers["X-Powered-By"] = "ASP.NET"
    response.headers.setdefault("Cache-Control", "no-cache, no-store")
    return response
