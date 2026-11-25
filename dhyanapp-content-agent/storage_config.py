"""S3 (SeaweedFS) storage settings shared by the content generators.

Every host (MacBook, epilepto-linux / Rajasthan, Bangalore) serves object
storage from SeaweedFS's S3 gateway on 127.0.0.1:8333 — the same endpoint
dhyanapp-services uses (migration/config/minio_storage.py). The variable names
stay MINIO_* for compatibility with that module and the existing env files.

Resolution order for each MINIO_* setting (first hit wins):
  1. process env / this agent's .env (load_dotenv, already done by callers)
  2. dhyanapp-services' migration/.env.mongo — the file minio_storage.py loads;
     located via $DHYANAPP_SERVICES_DIR or the usual checkout paths
  3. SeaweedFS defaults below (same as minio_storage.py)
"""

import os
from pathlib import Path

from dotenv import dotenv_values

_SERVICES_DIR_CANDIDATES = [
    os.getenv("DHYANAPP_SERVICES_DIR", ""),
    str(Path.home() / "dhyanapp-services"),
    "/home/epilepto-dev/dhyanapp-services",
    "/Users/epilepto/dhyanapp-services",
]


def _services_env() -> dict:
    for d in _SERVICES_DIR_CANDIDATES:
        if not d:
            continue
        env_file = Path(d) / "migration" / ".env.mongo"
        if env_file.is_file():
            try:
                return {k: v for k, v in dotenv_values(env_file).items() if v is not None}
            except Exception:
                return {}
    return {}


_svc = _services_env()


def _setting(key: str, default: str) -> str:
    return os.getenv(key) or _svc.get(key) or default


_minio_host = _setting("MINIO_ENDPOINT", "127.0.0.1:8333")
_minio_port = _setting("MINIO_PORT", "")
MINIO_ENDPOINT = (
    f"{_minio_host}:{_minio_port}" if _minio_port and ":" not in _minio_host else _minio_host
)
MINIO_ACCESS_KEY = _setting("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = _setting("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = _setting("MINIO_BUCKET", "dhyanapp-recordings")
MINIO_SECURE = _setting("MINIO_SECURE", "false").lower() == "true"
MINIO_PUBLIC_URL = _setting("MINIO_PUBLIC_URL", "https://storage.dhyanapp.org")
