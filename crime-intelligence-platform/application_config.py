"""Explicit application boundaries. Never discovers or loads a historical .env."""
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@dataclass(frozen=True)
class ApplicationConfig:
    environment: str = "development"
    recovery_config_path: str | None = None
    query_timeout: float = 10
    connection_timeout: float = 3
    auth_url: str | None = None
    auth_public_key: str | None = field(default=None, repr=False)
    auth_audience: str = "authenticated"
    external_ai_enabled: bool = False
    origins: tuple = ("http://127.0.0.1:5173", "http://localhost:5173")
    request_limit: int = 20
    reader_mode: str = "legacy"

    @classmethod
    def from_env(cls):
        auth = {}
        if os.getenv("CIP_AUTH_CONFIG"):
            path = Path(os.environ["CIP_AUTH_CONFIG"]).resolve()
            if not path.is_relative_to((ROOT / ".recovery-local").resolve()):
                raise ValueError("Authentication config must be in the ignored local workspace")
            auth = json.loads(path.read_text(encoding="utf-8"))
        return cls(environment=os.getenv("CIP_ENV", "development"), recovery_config_path=os.getenv("CIP_RECOVERY_CONFIG"),
                   query_timeout=float(os.getenv("CIP_QUERY_TIMEOUT", "10")), connection_timeout=float(os.getenv("CIP_CONNECTION_TIMEOUT", "3")),
                   auth_url=os.getenv("SUPABASE_URL") or auth.get("url"),
                   auth_public_key=os.getenv("SUPABASE_PUBLISHABLE_KEY") or auth.get("public_key"),
                   external_ai_enabled=os.getenv("CIP_ENABLE_EXTERNAL_AI") == "true",
                   reader_mode=os.getenv("CIP_READER_MODE", "legacy"))

    def database_target(self):
        from recovery.graph import read_config
        if self.environment not in {"development", "test"}:
            raise ValueError("Phase 3 only connects to isolated development/test databases")
        if self.reader_mode not in {"legacy", "temporal"}:
            raise ValueError("Explicit valid reader mode is required")
        if not self.recovery_config_path or not 0 < self.query_timeout <= 30 or not 0 < self.connection_timeout <= 10:
            raise ValueError("Explicit valid recovery database configuration is required")
        target = read_config(self.recovery_config_path)
        allowed = {"test", "temporal-test", "cade-test"} if self.environment == "test" else {"primary"}
        if target["role"] not in allowed:
            raise ValueError("Application database role does not match environment")
        return target

    def validate_auth(self):
        parsed = urlsplit(self.auth_url or "")
        if (parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".supabase.co")
                or parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.username
                or parsed.port not in {None, 443} or not self.auth_public_key):
            raise ValueError("Trusted Supabase authentication is not configured")
        return self.auth_url.rstrip("/")
