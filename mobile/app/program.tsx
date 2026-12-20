import { t, useLanguage } from "../src/i18n";
// Shows one week of the active user's program, with switching between weeks and the changes that made each week.
import { useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { getChanges, type Change, type Program } from "../src/api";
import { errorMessage, exerciseNames, loadWeeks, nameOf } from "../src/data";
import { ACTION_ICON, uniqueByExercise } from "../src/format";
import { PrimaryButton, StatusView } from "../src/ui";

// Colour of the small badge that shows how the program was made.
const BADGE: Record<Program["generated_by"], { label: string; color: string }> = {
  llm: { label: "AI generated", color: "#1f6feb" },
  llm_retry: { label: "AI generated (retry)", color: "#1f6feb" },
  fallback: { label: t("Standard template"), color: "#8a6d00" },
};

export default function ProgramScreen() {
  useLanguage();
  const router = useRouter();
  const [userId, setUserId] = useState<number | null>(null);
  const [weeks, setWeeks] = useState<Program[]>([]);
  const [selected, setSelected] = useState(0);
  const [changes, setChanges] = useState<Change[]>([]);
  const [openDay, setOpenDay] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const loaded = await loadWeeks();
      setUserId(loaded.userId);
      setWeeks(loaded.weeks);
      setSelected(loaded.weeks.length - 1); // open the newest week first
    } catch (e) {
      setError(errorMessage(e, t("Could not load the program.")));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // The changes that produced the selected week (empty for a generated week).
  useEffect(() => {
    const week = weeks[selected];
    if (userId === null || !week) return;
    setOpenDay(null);
    getChanges(userId, week.id)
      .then(setChanges)
      .catch(() => setChanges([]));
  }, [userId, weeks, selected]);

  if (loading || error !== null || weeks.length === 0) {
    return <StatusView loading={loading} error={error} onRetry={load} loadingText={t("Loading your program...")} />;
  }

  const program = weeks[selected];
  const names = exerciseNames(weeks);
  const badge = BADGE[program.generated_by];
  const previous = selected > 0 ? weeks[selected - 1] : null;

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      <View style={styles.switcher}>
        <Pressable
          disabled={selected === 0}
          onPress={() => setSelected(selected - 1)}
          style={[styles.arrow, selected === 0 && styles.arrowDisabled]}
        >
          <Text style={styles.arrowText}>‹</Text>
        </Pressable>
        <View style={styles.weekBox}>
          <Text style={styles.week}>{t("Week")} {program.week_number}</Text>
          <Text style={styles.meta}>
            {selected + 1} {t("of")} {weeks.length}
          </Text>
        </View>
        <Pressable
          disabled={selected === weeks.length - 1}
          onPress={() => setSelected(selected + 1)}
          style={[styles.arrow, selected === weeks.length - 1 && styles.arrowDisabled]}
        >
          <Text style={styles.arrowText}>›</Text>
        </Pressable>
      </View>

      <View style={styles.badgeRow}>
        <View style={[styles.badge, { backgroundColor: badge.color }]}>
          <Text style={styles.badgeText}>{badge.label}</Text>
        </View>
        {changes.length > 0 && (
          <View style={[styles.badge, { backgroundColor: "#2e7d32" }]}>
            <Text style={styles.badgeText}>{t("Adapted")}</Text>
          </View>
        )}
      </View>

      {changes.length > 0 && (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>
            {t("What changed")}{previous ? ` ${t("since week")} ${previous.week_number}` : ""}
          </Text>
          {uniqueByExercise(changes).map((c, index) => (
            <View key={`${c.exercise_id}-${index}`} style={styles.change}>
              <View style={styles.changeHeader}>
                <Text style={styles.icon}>{ACTION_ICON[c.action]}</Text>
                <Text style={styles.changeTitle}>
                  {nameOf(names, c.exercise_id)}
                  {c.action === "swap" ? ` → ${nameOf(names, c.new_exercise_id)}` : ""}
                </Text>
              </View>
              <Text style={styles.reason}>
                {c.action}
                {c.new_weight_kg !== null ? ` · ${c.new_weight_kg} kg` : ""}. {c.reason}
              </Text>
            </View>
          ))}
        </View>
      )}

      <Text style={styles.rationale}>{program.rationale}</Text>

      {program.days.map((day) => {
        const isOpen = openDay === day.day_index;
        return (
          <View key={day.day_index} style={styles.day}>
            <Pressable onPress={() => setOpenDay(isOpen ? null : day.day_index)} style={styles.dayHeader}>
              <Text style={styles.dayTitle}>
                {t("Day")} {day.day_index}: {day.name}
              </Text>
              <Text style={styles.meta}>
                {day.focus} · {day.exercises.length} {t("exercises")} {isOpen ? "▲" : "▼"}
              </Text>
            </Pressable>

            {isOpen && (
              <View style={styles.exercises}>
                {day.exercises.map((ex) => (
                  <View key={ex.exercise_id} style={styles.exercise}>
                    <Text style={styles.exerciseName}>{ex.name}</Text>
                    <Text style={styles.exerciseDetail}>
                      {ex.sets} x {ex.reps_min}-{ex.reps_max} reps · RPE {ex.target_rpe} · rest {ex.rest_sec}s
                    </Text>
                    <Text style={styles.exerciseDetail}>
                      {ex.weight_kg !== null ? `${ex.weight_kg} kg` : t("Choose a weight")}
                    </Text>
                    {ex.notes ? <Text style={styles.meta}>{ex.notes}</Text> : null}
                  </View>
                ))}
                <PrimaryButton
                  label={`${t("Log this day")} — ${t("Week")} ${program.week_number}`}
                  onPress={() => router.push(`/log/${day.day_index}?programId=${program.id}`)}
                />
              </View>
            )}
          </View>
        );
      })}

      <View style={styles.actions}>
        <PrimaryButton
          label={`${t("Adapt: build week")} ${weeks[weeks.length - 1].week_number + 1} ${t("from the latest week")}`}
          onPress={() => router.push("/adapt")}
        />
        <PrimaryButton label={t("Workout history")} onPress={() => router.push("/history")} />
        <PrimaryButton label={t("Users on this phone")} onPress={() => router.push("/users")} />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 110, gap: 12 },
  switcher: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  arrow: { width: 48, height: 48, borderRadius: 24, backgroundColor: "#1f6feb", alignItems: "center", justifyContent: "center" },
  arrowDisabled: { backgroundColor: "#bbb" },
  arrowText: { color: "#fff", fontSize: 28, fontWeight: "600", marginTop: -4 },
  weekBox: { alignItems: "center" },
  week: { fontSize: 20, fontWeight: "700" },
  badgeRow: { flexDirection: "row", gap: 8 },
  badge: { borderRadius: 12, paddingHorizontal: 10, paddingVertical: 4 },
  badgeText: { color: "#fff", fontSize: 12, fontWeight: "600" },
  section: { gap: 8, marginTop: 4 },
  sectionTitle: { fontSize: 16, fontWeight: "700" },
  change: { borderWidth: 1, borderColor: "#ddd", borderRadius: 10, padding: 12, gap: 4, backgroundColor: "#fff" },
  changeHeader: { flexDirection: "row", alignItems: "center", gap: 8 },
  icon: { fontSize: 18, fontWeight: "700", width: 22, textAlign: "center" },
  changeTitle: { fontWeight: "600", flexShrink: 1 },
  reason: { color: "#333", fontSize: 14 },
  rationale: { fontSize: 14, lineHeight: 21, color: "#333" },
  meta: { color: "#666", fontSize: 13 },
  day: { borderWidth: 1, borderColor: "#ddd", borderRadius: 10, overflow: "hidden", backgroundColor: "#fff" },
  dayHeader: { padding: 12, gap: 2 },
  dayTitle: { fontWeight: "700", fontSize: 16 },
  exercises: { padding: 12, paddingTop: 0, gap: 10 },
  exercise: { gap: 2, borderTopWidth: 1, borderTopColor: "#eee", paddingTop: 8 },
  exerciseName: { fontWeight: "600" },
  exerciseDetail: { color: "#333" },
  actions: { gap: 10, marginTop: 8 },
});
