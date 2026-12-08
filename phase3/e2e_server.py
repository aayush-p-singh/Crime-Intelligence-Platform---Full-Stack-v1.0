"""Explicit isolated test backend for browser workflows; never used by local production/dev startup."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "crime-intelligence-platform"))
from application_config import ApplicationConfig
from app import create_app
from phase3.tests.support import ISSUER, TEST_USER, verifier, token

config = ApplicationConfig(environment="test", recovery_config_path=str(ROOT / ".recovery-local/test.local.json"),
                           auth_url=ISSUER, auth_public_key="test-public-key", request_limit=100)
application = create_app(config, auth_verifier=verifier(config))
session = {"access_token": token(), "token_type": "bearer", "expires_in": 3600,
           "expires_at": __import__("time").time() + 3600, "refresh_token": "test-only-no-live-refresh",
           "user": {"id": TEST_USER, "email": "phase3@example.invalid", "aud": "authenticated", "role": "authenticated",
                    "app_metadata": {"provider": "google"}, "user_metadata": {"full_name": "Phase3 Test Operator"}}}
(ROOT / ".recovery-local/phase3-evidence/session.local.json").write_text(json.dumps(session), encoding="utf-8")
if __name__ == "__main__":
    application.run(host="127.0.0.1", port=5001, debug=False, use_reloader=False)
