from conftest import make_profile


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "llm_mode": "mock"}


def test_create_user(client):
    r = client.post("/users", json=make_profile())
    assert r.status_code == 200
    assert isinstance(r.json()["user_id"], int)


def test_create_user_rejects_unknown_equipment(client):
    r = client.post("/users", json=make_profile(equipment=["spaceship"]))
    assert r.status_code == 422


def test_exercise_search(client):
    r = client.get("/exercises", params={"q": "squat", "limit": 5})
    assert r.status_code == 200
    names = [e["name"].lower() for e in r.json()]
    assert names and all("squat" in n for n in names)
