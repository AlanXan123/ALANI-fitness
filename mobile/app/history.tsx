import { t, useLanguage } from "../src/i18n";
// Every saved workout, newest first. Each card shows a summary; the arrow opens the sets.
import { useCallback, useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { listPrograms, listWorkouts, type LoggedSet, type Program, type WorkoutLog } from "../src/api";
import { errorMessage, exerciseNames, nameOf, requireUserId } from "../src/data";
import { StatusView } from "../src/ui";

type Entry = {
  workout: WorkoutLog;
  week: number | null;
  dayName: string | null;
};

// Sets of one exercise, in set order.
function setsByExercise(sets: LoggedSet[]): { exerciseId: string; sets: LoggedSet[] }[] {
  const groups: { exerciseId: string; sets: LoggedSet[] }[] = [];
  for (const s of [...sets].sort((a, b) => a.set_no - b.set_no)) {
    const group = groups.find((g) => g.exerciseId === s.exercise_id);
    if (group) group.sets.push(s);
    else groups.push({ exerciseId: s.exercise_id, sets: [s] });
  }
  return groups;
}

export default function HistoryScreen() {
  useLanguage();
  const [entries, setEntries] = useState<Entry[]>([]);
  const [names, setNames] = useState<Record<string, string>>({});
  const [openKeys, setOpenKeys] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const userId = await requireUserId();
      const [workouts, weeks] = await Promise.all([listWorkouts(userId), listPrograms(userId)]);
      const byId = new Map<number, Program>(weeks.map((w) => [w.id, w]));
      // Newest first, the same order as the backend (date, then id).
      const sorted = [...workouts].sort(
        (a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : (b.id ?? 0) - (a.id ?? 0)),
      );
      setEntries(
        sorted.map((workout) => {
          const week = byId.get(workout.program_id);
          const day = week?.days.find((d) => d.day_index === workout.day_index);
          return { workout, week: week?.week_number ?? null, dayName: day?.name ?? null };
        }),
      );
      setNames(exerciseNames(weeks));
    } catch (e) {
      setError(errorMessage(e, t("Could not load your history.")));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function toggle(key: string) {
    setOpenKeys((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  if (loading || error !== null) {
    return <StatusView loading={loading} error={error} onRetry={load} loadingText={t("Loading your history...")} />;
  }

  if (entries.length === 0) {
    return (
      <View style={styles.center}>
        <Text style={styles.meta}>{t("No workouts logged yet.")}</Text>
      </View>
    );
  }

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      {entries.map(({ workout, week, dayName }, index) => {
        const key = String(workout.id ?? `${workout.date}-${index}`);
        const isOpen = openKeys.has(key);
        const exerciseCount = new Set(workout.sets.map((s) => s.exercise_id)).size;
        return (
          <View key={key} style={styles.card}>
            <Pressable onPress={() => toggle(key)} style={styles.header}>
              <View style={styles.headerText}>
                <Text style={styles.date}>
                  {workout.date} · {week !== null ? `${t("Week")} ${week}` : t("Week ?")} · {t("Day")} {workout.day_index}
                  {dayName ? `: ${dayName}` : ""}
                </Text>
                <Text style={styles.meta}>
                  {exerciseCount} {t("exercises")} · {workout.sets.length} {t("sets")}
                </Text>
              </View>
              <Text style={styles.arrow}>{isOpen ? "▲" : "▼"}</Text>
            </Pressable>

            {isOpen &&
              setsByExercise(workout.sets).map((group) => (
                <View key={group.exerciseId} style={styles.exercise}>
                  <Text style={styles.exerciseName}>{nameOf(names, group.exerciseId)}</Text>
                  {group.sets.map((s) => (
                    <Text key={s.set_no} style={styles.setLine}>
                      {t("Set")} {s.set_no}: {s.reps} {t("reps")} · {s.weight_kg} kg · RPE {s.rpe}
                    </Text>
                  ))}
                </View>
              ))}
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 110, gap: 10 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 20 },
  meta: { color: "#666", fontSize: 13 },
  card: { borderWidth: 1, borderColor: "#ddd", borderRadius: 12, padding: 14, backgroundColor: "#fff" },
  header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  headerText: { flex: 1, gap: 2 },
  arrow: { fontSize: 18, color: "#1f6feb", paddingHorizontal: 6 },
  date: { fontWeight: "700", fontSize: 15 },
  exercise: { gap: 2, borderTopWidth: 1, borderTopColor: "#eee", paddingTop: 8, marginTop: 8 },
  exerciseName: { fontWeight: "600" },
  setLine: { color: "#333", fontSize: 14 },
});
