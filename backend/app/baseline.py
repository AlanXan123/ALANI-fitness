"""Rule-based workout adaptation using a fixed exercise catalog and supplied logs."""

from collections.abc import Sequence
from math import isfinite

from . import exercises
from .schemas import Change, LoggedSet, PlannedExercise


def decide(
    planned_exercise: PlannedExercise,
    logged_sets: Sequence[LoggedSet],
    history: Sequence[bool],
) -> Change:
    """Evaluate the supplied sets for one exercise.

    Supply sets in logging order. History is oldest first, with one entry per
    week the exercise was planned (including the current week if applicable).
    True means the exercise was logged at least once that week.
    """
    exercise_id = planned_exercise.exercise_id
    exercise = exercises.get_by_id(exercise_id)
    if exercise is None:
        raise ValueError("The planned exercise must exist in the exercise catalog.")

    sets = [entry for entry in logged_sets if entry.exercise_id == exercise_id]
    if not sets:
        if len(history) >= 2 and not any(history[-2:]):
            return Change(exercise_id=exercise_id, action="swap",
                          reason="No sets logged in the two most recent weeks this exercise was planned.")
        return Change(exercise_id=exercise_id, action="keep",
                      reason="There are no logged sets and fewer than two consecutive missed planned weeks.")

    weight = planned_exercise.weight_kg
    if weight is None:
        weight = sets[-1].weight_kg
    has_external_load = isfinite(weight) and weight > 0

    if any(entry.reps < planned_exercise.reps_min or entry.rpe >= 9.5 for entry in sets):
        if has_external_load:
            return Change(exercise_id=exercise_id, action="decrease", new_weight_kg=weight * 0.9,
                          reason="A set fell below the minimum reps or reached RPE 9.5. Reduce the load by 10%.")
        return Change(exercise_id=exercise_id, action="decrease",
                      reason="A set fell below the minimum reps or reached RPE 9.5. Choose an easier target.")

    if all(entry.reps >= planned_exercise.reps_max and entry.rpe <= 8 for entry in sets):
        if exercise["equipment"] == "body only":
            extra_reps = min(2, 30 - planned_exercise.reps_max)
            if extra_reps == 0:
                return Change(exercise_id=exercise_id, action="keep",
                              reason="The rep target is already at the 30-rep limit.")
            reps_min = planned_exercise.reps_min + extra_reps
            reps_max = planned_exercise.reps_max + extra_reps
            target = str(reps_min) if reps_min == reps_max else f"{reps_min}–{reps_max}"
            return Change(exercise_id=exercise_id, action="increase",
                          reason=f"All sets reached the rep target at RPE 8 or lower. Aim for {target} reps per set.")
        if not has_external_load:
            return Change(exercise_id=exercise_id, action="keep",
                          reason="A positive starting load is needed to increase weight within the weekly limit.")
        step = 5.0 if exercises.body_region(exercise) == "lower" else 2.5
        return Change(exercise_id=exercise_id, action="increase", new_weight_kg=weight + min(step, weight * 0.1),
                      reason="All sets reached the rep target at RPE 8 or lower. Increase the load by at most 10%.")

    return Change(exercise_id=exercise_id, action="keep",
                  reason="The logged sets do not meet the conditions for an increase or decrease.")
