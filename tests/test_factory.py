import secrets

import pytest

from robot_builds_api import create_app


def test_configuration(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_hex(32))
    monkeypatch.setenv("DATABASE_URL", "sqlite:///dummy.db")
    assert create_app("development").debug
    test = create_app("testing")
    assert test.testing and not test.debug
    assert test.test_client().get("/health").json == {"status": "ok"}
    for name in ["production", "unexpected"]:
        with pytest.raises(ValueError):
            create_app(name)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://db/example")
    prod = create_app()
    assert not prod.debug and not prod.testing
    assert prod.config["SQLALCHEMY_DATABASE_URI"].drivername == "postgresql+psycopg"
    for var in ("DATABASE_URL", "JWT_SECRET_KEY", "JWT_ACCESS_LIFETIME_MINUTES"):
        monkeypatch.setenv(var, "")
        with pytest.raises(ValueError):
            create_app()
        monkeypatch.undo()
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("DATABASE_URL", "postgresql://db/example")
        monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_hex(32))
