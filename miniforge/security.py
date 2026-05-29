from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from http.cookies import SimpleCookie
from typing import Any

from .exceptions import HTTPException
from .requests import Request


@dataclass(frozen=True)
class BasicCredentials:
    username: str
    password: str


def require_basic_auth(request: Request) -> BasicCredentials:
    """Parse an HTTP Basic Authorization header or raise 401.

    Intended for demos and internal tools. Prefer HTTPS and stronger auth in production.
    """
    header = request.headers.get("authorization")
    if not header or not header.lower().startswith("basic "):
        raise HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Basic"})
    try:
        decoded = base64.b64decode(header.split(" ", 1)[1]).decode("utf-8")
        username, password = decoded.split(":", 1)
    except Exception:
        raise HTTPException(401, "Invalid basic authentication", headers={"WWW-Authenticate": "Basic"})
    return BasicCredentials(username=username, password=password)


def verify_password(candidate: str, expected: str) -> bool:
    return hmac.compare_digest(candidate, expected)


class SignedCookieSession:
    """Small signed-cookie session helper.

    It stores JSON data client-side and signs it with HMAC-SHA256. It is not encrypted.
    """

    def __init__(self, secret_key: str, cookie_name: str = "miniforge_session", max_age: int = 14 * 24 * 60 * 60) -> None:
        self.secret_key = secret_key.encode("utf-8")
        self.cookie_name = cookie_name
        self.max_age = max_age

    def load(self, request: Request) -> dict[str, Any]:
        raw_cookie = request.headers.get("cookie", "")
        cookie = SimpleCookie(raw_cookie)
        morsel = cookie.get(self.cookie_name)
        if morsel is None:
            return {}
        return self.loads(morsel.value)

    def save_headers(self, data: dict[str, Any]) -> dict[str, str]:
        value = self.dumps(data)
        return {"Set-Cookie": f"{self.cookie_name}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={self.max_age}"}

    def clear_headers(self) -> dict[str, str]:
        return {"Set-Cookie": f"{self.cookie_name}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"}

    def dumps(self, data: dict[str, Any]) -> str:
        payload = {"data": data, "iat": int(time.time()), "nonce": secrets.token_hex(8)}
        body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
        sig = self._sign(body)
        return f"{body}.{sig}"

    def loads(self, value: str) -> dict[str, Any]:
        try:
            body, sig = value.rsplit(".", 1)
        except ValueError:
            return {}
        if not hmac.compare_digest(sig, self._sign(body)):
            return {}
        try:
            padded = body + "=" * (-len(body) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        except Exception:
            return {}
        iat = int(payload.get("iat", 0))
        if self.max_age and time.time() - iat > self.max_age:
            return {}
        data = payload.get("data", {})
        return data if isinstance(data, dict) else {}

    def _sign(self, body: str) -> str:
        digest = hmac.new(self.secret_key, body.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")
