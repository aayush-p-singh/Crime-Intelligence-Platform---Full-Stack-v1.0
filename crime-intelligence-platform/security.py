"""Central Supabase Auth-server verification and bounded resource controls."""
import base64
import json
import time
import math
import threading
import uuid
from collections import OrderedDict, deque
import requests
from api_errors import APIError


def parse_claims(token):
    try:
        parts = token.split(".")
        if len(parts) != 3 or not all(parts) or len(token) > 16000:
            raise ValueError()
        header, claims = [json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))) for part in parts[:2]]
        if not isinstance(header, dict) or not isinstance(claims, dict) or header.get("alg") not in {"HS256", "ES256", "RS256", "EdDSA"}:
            raise ValueError()
        return claims
    except Exception:
        raise APIError("INVALID_TOKEN", "Invalid access token.", 401) from None


class SupabaseVerifier:
    """GET /auth/v1/user validates signature with Supabase's actual project signing mechanism."""
    def __init__(self, config, transport=None):
        self.config = config
        self.transport = transport or requests.Session()
        if transport is None:
            self.transport.trust_env = False

    def verify(self, token):
        claims = parse_claims(token)
        try:
            base = self.config.validate_auth()
        except ValueError:
            raise APIError("AUTH_UNAVAILABLE", "Authentication service is not configured.", 503) from None
        self.validate_claims(claims, base)
        try:
            response = self.transport.get(base + "/auth/v1/user", headers={"apikey": self.config.auth_public_key,
                "Authorization": "Bearer " + token}, timeout=(3, 5), allow_redirects=False)
            if response.status_code in {401, 403}:
                raise APIError("INVALID_TOKEN", "Access token rejected. Sign in again.", 401)
            if response.status_code != 200:
                raise APIError("AUTH_UNAVAILABLE", "Authentication verification temporarily unavailable.", 503)
            user = response.json()
        except APIError:
            raise
        except Exception:
            raise APIError("AUTH_UNAVAILABLE", "Authentication verification temporarily unavailable.", 503) from None
        self.validate_claims(claims, base)
        if not isinstance(user, dict) or user.get("id") != claims.get("sub") or user.get("is_anonymous") is True:
            raise APIError("FORBIDDEN", "An authenticated user session is required.", 403)
        return {"id": user["id"]}

    def validate_claims(self, claims, base):
        now = time.time()
        audience = claims.get("aud")
        audience_ok = audience == self.config.auth_audience or isinstance(audience, list) and self.config.auth_audience in audience
        try:
            valid_subject = str(uuid.UUID(claims["sub"])) == claims["sub"]
        except (ValueError, TypeError, KeyError):
            valid_subject = False
        if (type(claims.get("exp")) not in {int, float} or not math.isfinite(claims["exp"]) or claims["exp"] <= now
                or claims.get("iss") != base + "/auth/v1" or not audience_ok or not valid_subject
                or claims.get("role") != "authenticated"
                or claims.get("is_anonymous") is True
                or (claims.get("nbf") is not None and (type(claims["nbf"]) not in {int, float} or not math.isfinite(claims["nbf"]) or claims["nbf"] > now))):
            raise APIError("INVALID_TOKEN", "Invalid or expired authenticated session.", 401)


class RequestLimiter:
    def __init__(self, limit):
        self.limit, self._buckets, self._lock = limit, OrderedDict(), threading.RLock()

    def check(self, subject):
        with self._lock:
            now = time.monotonic()
            bucket = self._buckets.setdefault(subject, deque())
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
            if len(bucket) >= self.limit:
                raise APIError("RATE_LIMITED", "Request limit reached; retry shortly.", 429)
            bucket.append(now)
            self._buckets.move_to_end(subject)
            while len(self._buckets) > 256:
                self._buckets.popitem(last=False)
