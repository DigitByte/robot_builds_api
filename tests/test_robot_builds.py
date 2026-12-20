def test_owner_and_admin_access(client, account, app):
    owner, auth = account("owner")
    other, guest = account("other")
    assert (
        client.post(
            "/robot-builds",
            headers=auth,
            json={"name": "Scout", "user_id": other["id"]},
        ).status_code
        == 400
    )
    created = client.post("/robot-builds", headers=auth, json={"name": "Scout"})
    assert created.status_code == 201
    build = created.json["data"]
    assert build["user_id"] == owner["id"]
    path = f"/robot-builds/{build['id']}"
    assert client.get("/robot-builds", headers=auth).json["data"]["items"] == [build]
    assert client.get(path, headers=auth).json["data"] == build
    assert client.get("/robot-builds", headers=guest).json["data"]["items"] == []
    for method in ("get", "patch", "delete"):
        assert getattr(client, method)(path, headers=guest).status_code == 404
    assert (
        client.patch(path, headers=auth, json={"description": "Line follower"}).json[
            "data"
        ]["description"]
        == "Line follower"
    )
    assert (
        client.patch(path, headers=auth, json={"user_id": other["id"]}).status_code
        == 400
    )
    assert app.test_cli_runner().invoke(args=["promote-admin", "other"]).exit_code == 0
    assert client.get("/robot-builds", headers=guest).json["data"]["items"] == []
    assert (
        client.get("/admin/robot-builds", headers=guest).json["data"]["items"][0]["id"]
        == build["id"]
    )
    for method in ("get", "patch", "put", "delete"):
        assert getattr(client, method)(path, headers=guest).status_code == 404
    assert client.delete(path, headers=auth).status_code == 204
    assert client.get(path, headers=auth).status_code == 404


def test_track_project_through_stages(client, account):
    _, headers = account()
    created = client.post("/robot-builds", headers=headers, json={"name": "Crawler"})
    project = created.json["data"]
    assert project["stage"] == "Planned"
    path = f"/robot-builds/{project['id']}"
    for stage in ["Building", "Testing", "Complete"]:
        assert (
            client.patch(path, headers=headers, json={"stage": stage}).status_code
            == 200
        )
        assert (
            client.get("/robot-builds", headers=headers).json["data"]["items"][0][
                "stage"
            ]
            == stage
        )
    assert (
        client.patch(path, headers=headers, json={"stage": "Unknown"}).status_code
        == 400
    )
    assert client.get(path, headers=headers).json["data"]["stage"] == "Complete"
