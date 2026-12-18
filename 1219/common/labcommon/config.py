import os
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Taipei")

LAB_MODE = os.environ.get("LAB_MODE", "vulnerable").strip().lower()
LAB_FLAGS = os.environ.get("LAB_FLAGS", "true").strip().lower() == "true"
GUID_TTL_SECONDS = int(os.environ.get("GUID_TTL_SECONDS", "120"))
PATCHED_GUID_TTL_SECONDS = 30

LAB_DOMAIN = os.environ.get("LAB_DOMAIN", "nclu.yuan-tw.net").strip().lower()
WWW_PUBLIC_URL = os.environ.get("WWW_PUBLIC_URL", f"https://www.{LAB_DOMAIN}").rstrip("/")
SSO_PUBLIC_URL = os.environ.get("SSO_PUBLIC_URL", f"https://sso.{LAB_DOMAIN}").rstrip("/")
ACADE_PUBLIC_URL = os.environ.get("ACADE_PUBLIC_URL", f"https://acade.{LAB_DOMAIN}").rstrip("/")
SPACE_PUBLIC_URL = os.environ.get("SPACE_PUBLIC_URL", f"https://ccsys.{LAB_DOMAIN}").rstrip("/")


def is_patched() -> bool:
    return LAB_MODE == "patched"


@cache
def secret(name: str) -> str:
    """環境變數（大寫同名）優先，否則讀 seed 產生在 LAB_SECRETS_DIR 的檔案。"""
    env = os.environ.get(name.upper())
    if env:
        return env
    path = Path(os.environ.get("LAB_SECRETS_DIR", "/run/lab-secrets")) / name
    return path.read_text().strip()
