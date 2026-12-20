import os

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Config:
    DEBUG = TESTING = SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 1024 * 1024


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True


class ProductionConfig(Config):
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "hide_parameters": True}


def configure(app, name, overrides):
    configs = {
        "development": DevelopmentConfig,
        "testing": TestingConfig,
        "production": ProductionConfig,
    }
    if name not in configs:
        raise ValueError("Unknown APP_ENV")
    app.config.from_object(configs[name])
    cfg = app.config
    cfg["APP_ENV"] = name
    cfg["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
    cfg["JWT_ACCESS_LIFETIME_MINUTES"] = os.getenv("JWT_ACCESS_LIFETIME_MINUTES", "15")
    cfg["SQLALCHEMY_DATABASE_URI"] = (
        "sqlite://"
        if name == "testing"
        else os.getenv(
            "DATABASE_URL", "sqlite:///robot_builds.db" if name == "development" else ""
        )
    )
    cfg.update(overrides)
    key = cfg["JWT_SECRET_KEY"]
    if not isinstance(key, str) or len(key.strip().encode()) < 32:
        raise ValueError("Set JWT_SECRET_KEY to a random secret of at least 32 bytes.")
    minutes = str(cfg["JWT_ACCESS_LIFETIME_MINUTES"])
    if (
        len(minutes) > 6
        or not minutes.isascii()
        or not minutes.isdigit()
        or not 1 <= int(minutes) <= 525600
    ):
        raise ValueError("JWT_ACCESS_LIFETIME_MINUTES must be 1 to 525600.")
    cfg["JWT_ACCESS_LIFETIME_MINUTES"] = int(minutes)
    try:
        url = make_url(cfg["SQLALCHEMY_DATABASE_URI"])
    except (ArgumentError, ValueError, TypeError):
        raise ValueError("Set a valid DATABASE_URL.") from None
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    if name == "production":
        cfg.update(DEBUG=False, TESTING=False)
        if url.drivername != "postgresql+psycopg" or not url.host or not url.database:
            raise ValueError("Production requires a PostgreSQL DATABASE_URL.")
    cfg["SQLALCHEMY_DATABASE_URI"] = url
