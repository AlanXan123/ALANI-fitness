import { t, useLanguage } from "../../src/i18n";
// Log one day of the program. Each set row is prefilled from the plan; the user edits and submits.
import { useLocalSearchParams, useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

import { listWorkouts, logWorkout, type Day, type LoggedSet, type Program } from "../../src/api";
import { errorMessage, loadWeeks } from "../../src/data";
import { todayIso } from "../../src/format";
import { PrimaryButton, StatusView } from "../../src/ui";

// One row in the form. Text values, because TextInput gives strings.
type SetRow = { reps: string; weight: string; rpe: string };

// Build the starting rows from the plan: one row per planned set.
function prefill(day: Day): Record<string, SetRow[]> {
  const rows: Record<string, SetRow[]> = {};
  for (const ex of day.exercises) {
    rows[ex.exercise_id] = Array.from({ length: ex.sets }, () => ({
      reps: String(ex.reps_min),
      weight: ex.weight_kg !== null ? String(ex.weight_kg) : "0",
      rpe: String(ex.target_rpe),
    }));
  }
  return rows;
}

// Rows from the newest save for this week and day. Exercises with nothing saved keep the plan values.
async function rowsFromLastSave(
  program: Program,
  day: Day,
): Promise<{ rows: Record<string, SetRow[]>; savedDate: string | null }> {
  const rows = prefill(day);
  // The backend returns the newest workout first.
  const saved = (await listWorkouts(program.user_id)).find(
    (w) => w.program_id === program.id && w.day_index === day.day_index,
  );
  if (!saved) return { rows, savedDate: null };
  for (const ex of day.exercises) {
    const sets = saved.sets
      .filter((s) => s.exercise_id === ex.exercise_id)
      .sort((a, b) => a.set_no - b.set_no);
    if (sets.length > 0) {
      rows[ex.exercise_id] = sets.map((s) => ({
        reps: String(s.reps),
        weight: String(s.weight_kg),
        rpe: String(s.rpe),
      }));
    }
  }
  return { rows, savedDate: saved.date };
}

// Returns the checked sets, or an error message for the first bad value.
function toLoggedSets(day: Day, rows: Record<string, SetRow[]>): LoggedSet[] | string {
  const sets: LoggedSet[] = [];
  for (const ex of day.exercises) {
    (rows[ex.exercise_id] ?? []).forEach((row, index) => {
      sets.push({
        exercise_id: ex.exercise_id,
        set_no: index + 1,
        reps: Number(row.reps),
        weight_kg: Number(row.weight),
        rpe: Number(row.rpe),
      });
    });
  }
  for (const s of sets) {
    if (!Number.isInteger(s.reps) || s.reps < 0 || s.reps > 50) return t("Reps must be a whole number from 0 to 50.");
    if (!Number.isFinite(s.weight_kg) || s.weight_kg < 0 || s.weight_kg > 200) return t("Weight must be from 0 to 200 kg.");
    if (!Number.isFinite(s.rpe) || s.rpe < 1 || s.rpe > 10) return "RPE must be a number from 1 to 10.";
  }
  return sets;
}

function SetField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  useLanguage();
  return (
    <View style={styles.field}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput style={styles.input} keyboardType="decimal-pad" value={value} onChangeText={onChange} />
    </View>
  );
}

export default function LogDayScreen() {
  useLanguage();
  // The day to log, and the week (program id) it belongs to. Without a week, the newest one is used.
  const { day: dayParam, programId: programIdParam } = useLocalSearchParams<{ day: string; programId?: string }>();
  const router = useRouter();

  const [program, setProgram] = useState<Program | null>(null);
  const [rows, setRows] = useState<Record<string, SetRow[]>>({});
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedDate, setSavedDate] = useState<string | null>(null);

  const day = program?.days.find((d) => String(d.day_index) === dayParam) ?? null;

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const { weeks } = await loadWeeks();
      const current = weeks.find((w) => String(w.id) === programIdParam) ?? weeks[weeks.length - 1];
      const planned = current.days.find((d) => String(d.day_index) === dayParam);
      if (!planned) throw new Error(`${t("Day")} ${dayParam} ${t("is not in your program.")}`);
      const { rows: startRows, savedDate: lastDate } = await rowsFromLastSave(current, planned);
      setProgram(current);
      setRows(startRows);
      setSavedDate(lastDate);
    } catch (e) {
      setLoadError(errorMessage(e, t("Could not load this day.")));
    } finally {
      setLoading(false);
    }
  }, [dayParam, programIdParam]);

  useEffect(() => {
    load();
  }, [load]);

  function updateRow(exerciseId: string, index: number, field: keyof SetRow, value: string) {
    setRows((prev) => ({
      ...prev,
      [exerciseId]: prev[exerciseId].map((row, i) => (i === index ? { ...row, [field]: value } : row)),
    }));
  }

  async function onSave() {
    if (program === null || day === null) return;
    setSaveError(null);
    const sets = toLoggedSets(day, rows);
    if (typeof sets === "string") {
      setSaveError(sets);
      return;
    }
    setSaving(true);
    try {
      await logWorkout({
        user_id: program.user_id,
        program_id: program.id,
        day_index: day.day_index,
        date: todayIso(),
        sets,
      });
      router.back();
    } catch (e) {
      // The backend's 400 message says why the log does not match the program.
      setSaveError(errorMessage(e, t("Could not save the workout.")));
    } finally {
      setSaving(false);
    }
  }

  if (loading || loadError !== null || day === null) {
    return (
      <StatusView
        loading={loading}
        error={loadError ?? (day === null ? t("Day not found.") : null)}
        onRetry={load}
        loadingText={t("Loading the day...")}
      />
    );
  }

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      <Text style={styles.title}>
        Day {day.day_index}: {day.name}
      </Text>
      <Text style={styles.meta}>{t("Check the numbers and change anything that differs from what you did.")}</Text>
      <Text style={styles.meta}>
        {savedDate
          ? `${t("Showing your last save for this day")} (${savedDate}). ${t("Saving again adds a new entry to history.")}`
          : t("Nothing saved for this day yet: showing the plan.")}
      </Text>

      {day.exercises.map((ex) => (
        <View key={ex.exercise_id} style={styles.exercise}>
          <Text style={styles.exerciseName}>{ex.name}</Text>
          <Text style={styles.meta}>Plan: {ex.sets} x {ex.reps_min}-{ex.reps_max} reps, rest {ex.rest_sec}s</Text>
          {(rows[ex.exercise_id] ?? []).map((row, index) => (
            <View key={index} style={styles.setRow}>
              <Text style={styles.setNumber}>Set {index + 1}</Text>
              <SetField label={t("Reps")} value={row.reps} onChange={(v) => updateRow(ex.exercise_id, index, "reps", v)} />
              <SetField label="kg" value={row.weight} onChange={(v) => updateRow(ex.exercise_id, index, "weight", v)} />
              <SetField label={t("RPE")} value={row.rpe} onChange={(v) => updateRow(ex.exercise_id, index, "rpe", v)} />
            </View>
          ))}
        </View>
      ))}

      {saveError !== null && (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{saveError}</Text>
        </View>
      )}

      <PrimaryButton
        label={saving ? t("Saving...") : t("Save workout")}
        onPress={onSave}
        disabled={saving}
      />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 110, gap: 14 },
  title: { fontSize: 20, fontWeight: "700" },
  meta: { color: "#666", fontSize: 13 },
  exercise: { gap: 8, borderWidth: 1, borderColor: "#ddd", borderRadius: 10, padding: 12 },
  exerciseName: { fontWeight: "600", fontSize: 16 },
  setRow: { flexDirection: "row", alignItems: "flex-end", gap: 8 },
  setNumber: { width: 48, fontWeight: "500", paddingBottom: 10 },
  field: { flex: 1, gap: 2 },
  fieldLabel: { fontSize: 12, color: "#666" },
  input: { borderWidth: 1, borderColor: "#999", borderRadius: 8, padding: 8, fontSize: 16 },
  errorBox: { backgroundColor: "#fdecea", borderRadius: 8, padding: 12 },
  errorText: { color: "#8a1c1c" },
});
