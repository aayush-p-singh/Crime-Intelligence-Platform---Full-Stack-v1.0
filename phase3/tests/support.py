"""Isolated test-only trusted verification boundary, with real HMAC signature checks."""
import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from application_config import ApplicationConfig
from security import SupabaseVerifier

TEST_USER = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER_USER = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
KEY = secrets.token_bytes(48)
ISSUER = "https://phase3-tests.supabase.co"


def token(subject=TEST_USER, **overrides):
    claims = {"sub": subject, "iss": ISSUER + "/auth/v1", "aud": "authenticated", "exp": time.time() + 3600, "role": "authenticated", **overrides}
    encode = lambda value: base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=")
    body = encode({"alg": "HS256", "typ": "JWT"}) + b"." + encode(claims)
    signature = base64.urlsafe_b64encode(hmac.digest(KEY, body, "sha256")).rstrip(b"=")
    return (body + b"." + signature).decode()


class AuthResponse:
    def __init__(self, status, user=None):
        self.status_code, self.user = status, user

    def json(self):
        return self.user


class SignedAuthTransport:
    """Never a production bypass: only injected by test-mode app factories."""
    def get(self, url, *, headers, timeout, allow_redirects):
        assert url == ISSUER + "/auth/v1/user" and not allow_redirects
        assert headers["apikey"] == "test-public-key"
        raw = headers["Authorization"].removeprefix("Bearer ")
        try:
            a, b, c = raw.split(".")
            valid = hmac.compare_digest(base64.urlsafe_b64decode(c + "=" * (-len(c) % 4)), hmac.digest(KEY, (a + "." + b).encode(), "sha256"))
            claims = json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)))
            return AuthResponse(200, {"id": claims["sub"]}) if valid else AuthResponse(401)
        except Exception:
            return AuthResponse(401)


def verifier(config):
    return SupabaseVerifier(config, SignedAuthTransport())
