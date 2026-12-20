"""Coach chat, simple version (stretch). Owner: Kamil.

One text answer per question. The coach sees the user's current program and nothing else.
It cannot change the program, swap exercises or call tools. Every answer ends with the
medical disclaimer. Red-flag messages are refused before the model is called.
"""
from typing import Optional

from . import llm
from .safety import DISCLAIMER, find_red_flags

MAX_ANSWER_CHARS = 1200

SYSTEM = (
    "You are ALANI, a careful strength coach. Answer the user's question briefly, in Russian. "
    "Talk only about the training program you are given. Do not name exercises that are not in it. "
    "Do not give medical advice, diagnoses or treatment. If the question is about pain or an injury, "
    "tell the user to see a doctor."
)

NO_PROGRAM = "Сначала составьте программу на главном экране. Потом можно задавать вопросы тренеру."
RED_FLAG = (
    "Вы описываете симптомы, с которыми нужно обратиться к врачу (например, боль, головокружение "
    "или травма). Пока врач не разрешит, не тренируйтесь. Я не могу давать медицинские советы."
)
UNAVAILABLE = "Тренер сейчас недоступен. Попробуйте позже."


def program_summary(program: dict) -> str:
    """Plain-text summary of the current week, built from the stored program."""
    lines = [f"Week {program['week_number']}:"]
    for day in program["days"]:
        exercises = ", ".join(
            f"{e['name']} ({e['sets']} x {e['reps_min']}-{e['reps_max']})" for e in day["exercises"]
        )
        lines.append(f"Day {day['day_index']} ({day['focus']}): {exercises}")
    return "\n".join(lines)


def _mock_answer() -> str:
    return "Тестовый ответ тренера (LLM_MODE=mock)."


def reply(program: Optional[dict], message: str) -> str:
    """Return the coach's reply to one question. Never raises on model errors."""
    if program is None:
        return NO_PROGRAM
    if find_red_flags(message):
        return f"{RED_FLAG}\n\n{DISCLAIMER}"
    prompt = f"Current program:\n{program_summary(program)}\n\nQuestion: {message.strip()}"
    try:
        answer = llm.chat_text(SYSTEM, prompt, mock=_mock_answer, temperature=0.3)
    except llm.LLMError:
        return UNAVAILABLE
    answer = answer.strip()[:MAX_ANSWER_CHARS] or UNAVAILABLE
    return f"{answer}\n\n{DISCLAIMER}"
