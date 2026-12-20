"""Exercise a running API using two fresh synthetic users and real curl requests."""

import json
import secrets
import subprocess
import sys

base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def call(method, path, status, token=None, body=None):
    args = [
        "curl",
        "-q",
        "-sS",
        "--max-time",
        "90",
        "-X",
        method,
        "-w",
        "\\n%{http_code}",
        "--config",
        "-",
        base + path,
    ]
    config = 'header = "Content-Type: application/json"\n'
    if token:
        config += f'header = "Authorization: Bearer {token}"\n'
    if body is not None:
        config += "data = " + json.dumps(json.dumps(body)) + "\n"
    output = subprocess.check_output(args, input=config, text=True)
    raw, actual = output.rsplit("\n", 1)
    if int(actual) != status:
        raise RuntimeError(f"{method} {path} expected {status}, received {actual}")
    data = json.loads(raw) if raw else {}
    print(method, path, actual, data.get("error", {}).get("code", ""))
    if status >= 400:
        assert data["error"]["message"]
    if status == 204:
        assert not raw
    return data


def signup():
    fields = {
        "email": secrets.token_hex(8) + "@example.invalid",
        "password": secrets.token_hex(20),
    }
    user = call("POST", "/registration", 201, body=fields)["user"]
    call("POST", "/registration", 409, body=fields)
    token = call("POST", "/login", 200, body=fields)["access_token"]
    assert call("GET", "/me", 200, token) == user
    return token, user["id"]


def main():
    assert call("GET", "/health", 200) == {"status": "ok"}
    call("GET", "/me", 401)
    a, owner = signup()
    b, _ = signup()
    call("GET", "/admin/ping", 403, a)
    path = "/robot-builds"
    call("POST", path, 400, a, {"user_id": owner, "name": "test"})
    build = call("POST", path, 201, a, {"name": "Scout", "description": "test"})["data"]
    assert build["user_id"] == owner
    item = f"{path}/{build['id']}"
    for method in ("GET", "PATCH", "PUT", "DELETE"):
        result = call(
            method,
            item,
            404,
            b,
            {"name": "changed"} if method in ("PATCH", "PUT") else None,
        )
        assert result["error"]["message"] == "Robot build not found."
    assert call("GET", item, 200, a)["data"] == build
    assert call("GET", path, 200, b)["data"]["pagination"]["total"] == 0
    assert call("GET", path + "?per_page=1", 200, a)["data"]["items"] == [build]
    assert (
        call("PATCH", item, 200, a, {"stage": "Testing"})["data"]["stage"] == "Testing"
    )
    assert (
        call("PUT", item, 200, a, {"name": "Scout II"})["data"]["description"] is None
    )
    assert call("GET", item, 200, a)["data"]["name"] == "Scout II"
    call("DELETE", item, 204, a)
    call("GET", item, 404, a)
    print("Owner isolation and CRUD passed.")


if __name__ == "__main__":
    main()
