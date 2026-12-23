"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me-in-env")
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql://campusfix_user:campusfix_dev@localhost:5432/campusfix",
    )
    DATABASE_SSLMODE = os.getenv("DATABASE_SSLMODE", "")
    UPLOAD_FOLDER = str(
        (BASE_DIR / os.getenv("UPLOAD_FOLDER", "uploads")).resolve()
    )
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", "5")) * 1024 * 1024

    # Uploaded image storage: local for development, s3 for deployment.
    UPLOAD_STORAGE = os.getenv("UPLOAD_STORAGE", "local").lower()
    NEON_STORAGE_BUCKET = os.getenv("NEON_STORAGE_BUCKET", "")
    AWS_ENDPOINT_URL_S3 = os.getenv("AWS_ENDPOINT_URL_S3", "")
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_REGION = os.getenv("AWS_REGION", "")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "en")
    SUPPORTED_LANGUAGES = ("en", "bn")
    DEMO_BANNER_ENABLED = os.getenv("DEMO_BANNER_ENABLED", "true").lower() == "true"
    TRUST_PROXY = os.getenv("TRUST_PROXY", "false").lower() == "true"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "campusfix_session")
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 hours

    TESTING = False
    RATELIMIT_ENABLED_IN_TESTS = False


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    TRUST_PROXY = True


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None) -> type[Config]:
    env_name = (name or os.getenv("FLASK_ENV", "development")).lower()
    if env_name == "testing":
        test_database_url = os.getenv("TEST_DATABASE_URL", "").strip()

        if not test_database_url:
            raise RuntimeError(
                "TEST_DATABASE_URL must be set before running tests. "
                "Use a dedicated test database."
            )

        TestingConfig.DATABASE_URL = test_database_url

    cfg = CONFIG_MAP.get(env_name, DevelopmentConfig)
    if env_name == "production":
        secret = os.getenv("SECRET_KEY", "")
        if not secret or secret.startswith("replace-with") or secret == "dev-only-change-me-in-env":
            raise RuntimeError("Production requires a strong, unique SECRET_KEY environment variable.")
    return cfg
