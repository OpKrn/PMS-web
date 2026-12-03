"""Configuration read from the environment, with safe local defaults."""
import os


def _is_hosted():
    """True on a PaaS that terminates TLS in front of the app."""
    return bool(os.environ.get("RENDER") or os.environ.get("RAILWAY_ENVIRONMENT")
                or os.environ.get("FLY_APP_NAME") or os.environ.get("DYNO"))


def _secret_key():
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    # Local development: keep one key between restarts.
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        ".secret_key")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            stored = fh.read().strip()
        if stored:
            return stored
    except OSError:
        pass
    generated = os.urandom(32).hex()
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(generated)
        os.chmod(path, 0o600)
    except OSError:
        # Read-only filesystem (containers): the key lives for one process only,
        # so set SECRET_KEY in the environment to keep sessions across restarts.
        pass
    return generated


def _database_url():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        return None
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


class Config:
    SECRET_KEY = _secret_key()
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # HTTPS-only cookies when the platform terminates TLS for us.
    SESSION_COOKIE_SECURE = os.environ.get(
        "COOKIE_SECURE", "1" if _is_hosted() else "0") == "1"
    PREFERRED_URL_SCHEME = "https" if _is_hosted() else "http"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8
    MAX_CONTENT_LENGTH = 4 * 1024 * 1024
    SEED_DEMO = os.environ.get("SEED_DEMO", "1") == "1"
    # 1 = also create six sample requisitions, for a public demonstration.
    SEED_SAMPLE = os.environ.get("SEED_SAMPLE", "0") == "1"
    APP_VERSION = "1.0.0"
    BUILD_STAMP = "2026-12-03"
