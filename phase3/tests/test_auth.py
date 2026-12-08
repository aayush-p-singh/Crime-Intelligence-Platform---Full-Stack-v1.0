import base64
import json
import time
from dataclasses import replace
import pytest
from api_errors import APIError
from security import SupabaseVerifier, RequestLimiter
from phase3.tests.support import token, verifier, ISSUER, AuthResponse, TEST_USER


def test_trusted_auth_server_verifies_valid_signature(config):
    assert verifier(config).verify(token())["id"] == TEST_USER


@pytest.mark.parametrize("claims", [{"exp": time.time()-10}, {"iss": "https://wrong.invalid/auth/v1"},
    {"aud": "wrong"}, {"sub": "not-a-user-id"}, {"role": "service_role"}, {"nbf": time.time()+600},
    {"exp": float("nan")}, {"is_anonymous": True}])
def test_invalid_claims_rejected(config, claims):
    with pytest.raises(APIError) as error: verifier(config).verify(token(**claims))
    assert error.value.status == 401


def test_tampered_signature_rejected(config):
    original = token().split(".")
    original[2] = base64.urlsafe_b64encode(b"wrong-signature").rstrip(b"=").decode()
    with pytest.raises(APIError) as error: verifier(config).verify(".".join(original))
    assert error.value.status == 401


@pytest.mark.parametrize("malformed", ["", "abc", "a.b.c", "none.token."])
def test_malformed_tokens(config, malformed):
    with pytest.raises(APIError): verifier(config).verify(malformed)


def test_missing_auth_configuration_and_server_failure(config):
    with pytest.raises(APIError) as error: SupabaseVerifier(replace(config, auth_url=None)).verify(token())
    assert error.value.status == 503
    class Fail:
        def get(self,*a,**kw): raise TimeoutError("Never leak provider URL or token")
    with pytest.raises(APIError) as error: SupabaseVerifier(config, Fail()).verify(token())
    assert error.value.status == 503 and "token" not in error.value.message.lower()


def test_no_injected_auth_bypass_in_development(database, config):
    from app import create_app
    with pytest.raises(ValueError): create_app(replace(config, environment="development"), database=database, auth_verifier=verifier(config))


def test_resource_limit_is_bounded():
    limiter = RequestLimiter(2)
    limiter.check("user-a"); limiter.check("user-a")
    with pytest.raises(APIError) as error: limiter.check("user-a")
    assert error.value.status == 429
    limiter.check("user-b")
