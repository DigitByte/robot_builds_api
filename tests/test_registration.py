import pytest

from robot_builds_api.extensions import db
from robot_builds_api.models import User


def test_registration(client, app):
    data = {"email": " DeV@example.com ", "password": "test-password", "role": "admin"}
    assert client.post("/registration", json=data).status_code == 400
    data.pop("role")
    result = client.post("/registration", json=data)
    assert result.status_code == 201
    profile = result.json["user"]
    assert set(profile) == {"id", "email", "created_at"}
    assert profile["created_at"].endswith("Z")
    assert profile["email"] == "dev@example.com"
    with app.app_context():
        user = db.session.get(User, profile["id"])
        assert user.role == "user"
        assert user.password_hash != data["password"]
        assert user.check_password(data["password"])
        assert not user.check_password("wrong-password")
    duplicate = client.post("/registration", json=data)
    assert duplicate.status_code == 409
    assert duplicate.json["error"]["code"] == "EMAIL_TAKEN"


@pytest.mark.parametrize(
    "field,value",
    [
        ("email", None),
        ("email", " "),
        ("email", 7),
        ("email", "e" * 256),
        ("password", None),
        ("password", 123),
        ("password", "p" * 7),
        ("password", "p" * 129),
    ],
)
def test_invalid_fields(client, field, value):
    data = {"email": "dev", "password": "password"}
    data[field] = value
    result = client.post("/registration", json=data)
    assert result.status_code == 400
    assert field in result.json["error"]["fields"]


def test_missing_fields(client):
    assert set(client.post("/registration", json={}).json["error"]["fields"]) == {
        "email",
        "password",
    }


def test_salts_and_aliases(app, client):
    for i, path in enumerate(["/register", "/auth/register"]):
        data = {"email": f" Test{i} ", "password": "  test password "}
        assert client.post(path, json=data).status_code == 201
        data["email"] = data["email"].strip().lower()
        assert client.post("/auth/login", json=data).status_code == 200
        assert client.post(path, json=data).status_code == 409
    with app.app_context():
        a, b = db.session.scalars(db.select(User)).all()
        assert (
            a.password_hash.startswith("scrypt:") and a.password_hash != b.password_hash
        )
        assert a.check_password(data["password"]) and not a.check_password(
            data["password"].strip()
        )


def test_bad_bodies(client):
    for path in ["/register", "/login"]:
        for body in ["{", "[]", "null", '{"email":"a","password":"        "}']:
            r = client.post(path, data=body, content_type="application/json")
            assert (
                r.status_code == 400 and r.json["error"]["code"] == "VALIDATION_ERROR"
            )
