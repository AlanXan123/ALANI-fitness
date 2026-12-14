from conftest import make_profile


def new_user_with_program(client, **kw):
    uid = client.post("/users", json=make_profile(**kw)).json()["user_id"]
    prog = client.post(f"/users/{uid}/programs/generate").json()
    assert "days" in prog  # mock LLM always produces a program for the default profile
    return uid, prog


def log_for(uid, prog, day_index=1, date="2026-12-14", exercise_id=None):
    day = next((d for d in prog["days"] if d["day_index"] == day_index), prog["days"][0])
    ex_id = exercise_id or day["exercises"][0]["exercise_id"]
    return {"user_id": uid, "program_id": prog["id"], "day_index": day_index, "date": date,
            "sets": [{"exercise_id": ex_id, "set_no": 1, "reps": 10, "weight_kg": 20, "rpe": 7}]}


def assert_not_saved(client, uid):
    assert client.get(f"/users/{uid}/workouts").json() == []


def test_valid_log_is_saved(client):
    uid, prog = new_user_with_program(client)
    r = client.post("/workouts", json=log_for(uid, prog))
    assert r.status_code == 200
    assert r.json()["workout_id"] > 0
    assert len(client.get(f"/users/{uid}/workouts").json()) == 1


def test_unknown_user_returns_404(client):
    uid, prog = new_user_with_program(client)
    body = log_for(uid, prog)
    body["user_id"] = 999999
    assert client.post("/workouts", json=body).status_code == 404


def test_unknown_program_returns_404(client):
    uid, prog = new_user_with_program(client)
    body = log_for(uid, prog)
    body["program_id"] = 999999
    assert client.post("/workouts", json=body).status_code == 404
    assert_not_saved(client, uid)


def test_program_of_another_user_returns_400(client):
    owner_id, prog = new_user_with_program(client)
    other_id = client.post("/users", json=make_profile()).json()["user_id"]
    r = client.post("/workouts", json=log_for(other_id, prog))
    assert r.status_code == 400
    assert_not_saved(client, other_id)


def test_day_not_in_program_returns_400(client):
    uid, prog = new_user_with_program(client)
    r = client.post("/workouts", json=log_for(uid, prog, day_index=99))
    assert r.status_code == 400
    assert_not_saved(client, uid)


def test_exercise_not_in_that_day_returns_400(client):
    uid, prog = new_user_with_program(client)
    r = client.post("/workouts", json=log_for(uid, prog, exercise_id="not_a_real_exercise"))
    assert r.status_code == 400
    assert_not_saved(client, uid)


def test_list_is_newest_first(client):
    uid, prog = new_user_with_program(client)
    client.post("/workouts", json=log_for(uid, prog, date="2026-12-01"))
    client.post("/workouts", json=log_for(uid, prog, date="2026-12-10"))
    dates = [w["date"] for w in client.get(f"/users/{uid}/workouts").json()]
    assert dates == ["2026-12-10", "2026-12-01"]
