import pytest

from robot_builds_api.extensions import db
from robot_builds_api.models import User


@pytest.mark.parametrize("base", ["/robot-builds", "/robot_builds"])
def test_cross_owner(client, account, base):
    a, b = account("alice")[1], account("bob")[1]
    for owner, other in [(a, b), (b, a)]:
        item = client.post(
            base, headers=owner, json={"name": " Scout ", "description": "v1"}
        ).json["data"]
        path = f"{base}/{item['id']}"
        missing = client.get(base + "/999999", headers=other)
        assert missing.status_code == 404
        for method in ["GET", "PATCH", "PUT", "DELETE"]:
            for headers, expected in [
                ({}, 401),
                ({"Authorization": "Bearer broken"}, 401),
                (other, 404),
            ]:
                r = client.open(
                    path, method=method, headers=headers, json={"name": "changed"}
                )
                assert r.status_code == expected
                if expected == 404:
                    assert r.json == missing.json
            assert client.get(path, headers=owner).json["data"] == item
        for body in [
            {},
            {"name": " "},
            {"name": "x" * 256},
            {"description": 4},
            {"owner": 1},
            {"id": 1},
            {"created_at": "yesterday"},
            {"user_id": 1},
        ]:
            assert client.patch(path, headers=owner, json=body).status_code == 400
        assert (
            client.put(path, headers=owner, json={"description": "oops"}).status_code
            == 400
        )
        assert (
            client.patch(path, headers=owner, json={"name": "B"}).json["data"][
                "description"
            ]
            == "v1"
        )
        assert (
            client.put(path, headers=owner, json={"name": "C"}).json["data"][
                "description"
            ]
            is None
        )
        assert client.get(path, headers=owner).json["data"]["name"] == "C"
        r = client.delete(path, headers=owner)
        assert r.status_code == 204 and r.data == b""
        assert client.get(path, headers=owner).status_code == 404


def test_pagination_and_relationship(app, client, account):
    user, a = account("a")
    _, b = account("b")
    path = "/robot-builds"

    def page(query=""):
        return client.get(path + query, headers=a).json["data"]

    assert page() == {
        "items": [],
        "pagination": {"total": 0, "page": 1, "per_page": 20, "pages": 0},
    }
    ids = []
    for i in range(23):
        ids.append(
            client.post(path, headers=a, json={"name": str(i)}).json["data"]["id"]
        )
        if i == 1:
            client.post(path, headers=b, json={"name": "other"})
            with app.app_context():
                owner = db.session.get(User, user["id"])
                assert len(owner.robot_builds) == 2 and all(
                    r.owner is owner for r in owner.robot_builds
                )
    assert len(page()["items"]) == 20
    assert len(page("?per_page=50")["items"]) == 23
    for p in range(1, 5):
        data = page(f"?page={p}&per_page=10")
        assert data["pagination"] == dict(total=23, page=p, per_page=10, pages=3)
        assert [r["id"] for r in data["items"]] == ids[(p - 1) * 10 : p * 10]
    for q in ["per_page=51", "page=1&page=2"] + [
        f"{k}={v}"
        for k in ("page", "per_page")
        for v in ("", "0", "-1", "abc", "1.5", "9" * 50)
    ]:
        r = client.get(path + "?" + q, headers=a)
        assert r.status_code == 400 and r.json["error"]["code"] == "BAD_REQUEST"


def test_error_responses(app, client, account):
    @app.get("/failure")
    def failure():
        raise RuntimeError("hidden details")

    r = client.get("/failure")
    assert (
        r.status_code == 500
        and "hidden" not in r.text
        and r.json["error"]["code"] == "INTERNAL_SERVER_ERROR"
    )
    assert client.get("/absent").json["error"]["code"] == "NOT_FOUND"
    r = client.post("/health")
    assert r.status_code == 405 and "GET" in r.headers["Allow"] and r.is_json
    _, a = account()
    for path in ["/admin/ping", "/admin/robot-builds"]:
        for headers in [{}, {"Authorization": "Bearer broken"}]:
            r = client.get(path, headers=headers)
            assert r.status_code == 401 and r.headers["WWW-Authenticate"] == "Bearer"
        assert client.get(path, headers=a).status_code == 403
