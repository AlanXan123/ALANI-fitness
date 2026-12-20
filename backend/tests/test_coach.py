from app import coach, llm
from app.safety import DISCLAIMER
from conftest import make_profile


def _user_with_program(client):
    user_id = client.post("/users", json=make_profile()).json()["user_id"]
    assert client.post(f"/users/{user_id}/programs/generate").status_code == 200
    return user_id


def test_coach_without_program_asks_to_generate_one(client):
    user_id = client.post("/users", json=make_profile()).json()["user_id"]
    body = client.post("/coach/chat", json={"user_id": user_id, "message": "Как мне лучше разминаться?"}).json()
    assert body["reply"] == coach.NO_PROGRAM
    assert body["actions"] == []


def test_coach_answers_with_disclaimer_in_mock_mode(client):
    user_id = _user_with_program(client)
    body = client.post("/coach/chat", json={"user_id": user_id, "message": "Что делать на второй день?"}).json()
    assert body["reply"].startswith("Тестовый ответ тренера")
    assert body["reply"].endswith(DISCLAIMER)


def test_red_flag_is_refused_and_model_is_not_called(client, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("the model must not be called for a red-flag message")

    monkeypatch.setattr(llm, "chat_text", fail)
    user_id = _user_with_program(client)
    body = client.post("/coach/chat", json={"user_id": user_id, "message": "У меня боль в груди при беге"}).json()
    assert body["reply"].startswith(coach.RED_FLAG)
    assert body["reply"].endswith(DISCLAIMER)


def test_model_error_gives_friendly_text(client, monkeypatch):
    def broken(*args, **kwargs):
        raise llm.LLMError("LLM request failed (HTTP 500).")

    monkeypatch.setattr(llm, "chat_text", broken)
    user_id = _user_with_program(client)
    body = client.post("/coach/chat", json={"user_id": user_id, "message": "Сколько отдыхать?"}).json()
    assert body["reply"] == coach.UNAVAILABLE


def test_empty_message_is_rejected(client):
    user_id = _user_with_program(client)
    assert client.post("/coach/chat", json={"user_id": user_id, "message": ""}).status_code == 422


def test_too_long_message_is_rejected(client):
    user_id = _user_with_program(client)
    message = "а" * 501
    assert client.post("/coach/chat", json={"user_id": user_id, "message": message}).status_code == 422


def test_unknown_user_is_not_found(client):
    assert client.post("/coach/chat", json={"user_id": 999999, "message": "Привет"}).status_code == 404


def test_program_summary_lists_each_day_and_exercise(client):
    user_id = _user_with_program(client)
    program = client.get(f"/users/{user_id}/programs/current").json()
    summary = coach.program_summary(program)
    assert f"Week {program['week_number']}:" in summary
    for day in program["days"]:
        assert f"Day {day['day_index']} ({day['focus']})" in summary
        for ex in day["exercises"]:
            assert ex["name"] in summary
