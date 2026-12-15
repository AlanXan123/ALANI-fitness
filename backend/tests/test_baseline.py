import pytest

from app.baseline import decide
from app.schemas import LoggedSet, PlannedExercise


def planned(exercise_id="Dumbbell_Bench_Press", weight=40.0, reps_max=12):
    return PlannedExercise(
        exercise_id=exercise_id, name=exercise_id, sets=3, reps_min=8, reps_max=reps_max,
        target_rpe=8, rest_sec=90, weight_kg=weight,
    )


def logged(exercise, *efforts, weight=40.0):
    return [
        LoggedSet(exercise_id=exercise.exercise_id, set_no=index, reps=reps, rpe=rpe, weight_kg=weight)
        for index, (reps, rpe) in enumerate(efforts, start=1)
    ]


@pytest.mark.parametrize(("exercise_id", "weight", "new_weight"), [
    ("Dumbbell_Bench_Press", 40, 42.5),
    ("Barbell_Squat", 80, 85),
    ("Dumbbell_Bench_Press", 10, 11),
    ("Barbell_Squat", 30, 33),
])
def test_increase_uses_body_region_and_respects_weekly_cap(exercise_id, weight, new_weight):
    exercise = planned(exercise_id, weight)
    change = decide(exercise, logged(exercise, (12, 7), (13, 7.5), (12, 8)), [])
    assert change.exercise_id == exercise_id
    assert change.action == "increase"
    assert change.new_weight_kg == pytest.approx(new_weight)


def test_increase_uses_last_logged_weight_if_plan_has_no_weight():
    exercise = planned(weight=None)
    sets = logged(exercise, (12, 7), (12, 8), weight=20)
    sets[-1] = sets[-1].model_copy(update={"weight_kg": 30})
    change = decide(exercise, sets, [])
    assert change.action == "increase"
    assert change.new_weight_kg == pytest.approx(32.5)


@pytest.mark.parametrize("hard_set", [(7, 7), (12, 9.5), (12, 10)])
def test_single_hard_set_triggers_decrease(hard_set):
    exercise = planned()
    sets = logged(exercise, (12, 6), hard_set, (12, 8))
    change = decide(exercise, sets, [False, False])
    assert change.action == "decrease"
    assert change.new_weight_kg == pytest.approx(36)


def test_decrease_with_no_external_load_leaves_weight_unset():
    exercise = planned("Pushups", weight=None)
    change = decide(exercise, logged(exercise, (12, 10), weight=0), [])
    assert change.action == "decrease"
    assert change.new_weight_kg is None
    assert change.reason


def test_swap_after_two_missed_planned_weeks():
    exercise = planned()
    change = decide(exercise, [], [True, False, False])
    assert change.action == "swap"
    assert change.new_exercise_id is None
    assert change.new_weight_kg is None


@pytest.mark.parametrize("history", [[], [False], [True, False], [False, True]])
def test_keep_with_empty_log_and_no_two_recent_misses(history):
    change = decide(planned(), [], history)
    assert change.action == "keep"
    assert change.new_weight_kg is None


@pytest.mark.parametrize(("reps_max", "action", "rep_target"), [
    (12, "increase", "10–14 reps"),
    (29, "increase", "9–30 reps"),
    (30, "keep", "30-rep limit"),
])
def test_bodyweight_progresses_by_reps_within_limit(reps_max, action, rep_target):
    exercise = planned("Pushups", weight=None, reps_max=reps_max)
    change = decide(exercise, logged(exercise, (reps_max, 8), (reps_max, 7), weight=0), [])
    assert change.action == action
    assert change.new_weight_kg is None
    assert rep_target in change.reason


@pytest.mark.parametrize("middle_set", [(12, 8.5), (12, 9.49), (8, 8)])
def test_keep_when_sets_neither_exceed_effort_threshold_nor_all_qualify(middle_set):
    exercise = planned()
    change = decide(exercise, logged(exercise, (12, 7), middle_set, (12, 8)), [])
    assert change.action == "keep"
    assert change.new_weight_kg is None


def test_other_exercises_do_not_count_as_logged():
    exercise = planned()
    other_sets = logged(planned("Barbell_Squat"), (12, 7), (12, 8))
    assert decide(exercise, other_sets, [False, False]).action == "swap"


def test_unknown_exercise_id_is_rejected():
    with pytest.raises(ValueError, match="exercise catalog"):
        decide(planned("unknown_exercise"), [], [])
