// Shows the user's current program. Each day opens to list its exercises.
import { useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import type { Program } from "../src/api";
import { errorMessage, loadCurrentProgram } from "../src/data";
import { PrimaryButton, StatusView } from "../src/ui";

// Colour of the small badge that shows how the program was made.
const BADGE: Record<Program["generated_by"], { label: string; color: string }> = {
  llm: { label: "AI generated", color: "#1f6feb" },
  llm_retry: { label: "AI generated (retry)", color: "#1f6feb" },
  fallback: { label: "Standard template", color: "#8a6d00" },
};

export default function ProgramScreen() {
  const router = useRouter();
  const [program, setProgram] = useState<Program | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [openDay, setOpenDay] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setProgram(await loadCurrentProgram());
    } catch (e) {
      setError(errorMessage(e, "Could not load the program."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading || error !== null || program === null) {
    return <StatusView loading={loading} error={error} onRetry={load} loadingText="Loading your program..." />;
  }

  const badge = BADGE[program.generated_by];

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      <View style={styles.header}>
        <Text style={styles.week}>Week {program.week_number}</Text>
        <View style={[styles.badge, { backgroundColor: badge.color }]}>
          <Text style={styles.badgeText}>{badge.label}</Text>
        </View>
      </View>
      <Text style={styles.rationale}>{program.rationale}</Text>

      {program.days.map((day) => {
        const isOpen = openDay === day.day_index;
        return (
          <View key={day.day_index} style={styles.day}>
            <Pressable onPress={() => setOpenDay(isOpen ? null : day.day_index)} style={styles.dayHeader}>
              <Text style={styles.dayTitle}>
                Day {day.day_index}: {day.name}
              </Text>
              <Text style={styles.meta}>
                {day.focus} · {day.exercises.length} exercises {isOpen ? "▲" : "▼"}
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
                      {ex.weight_kg !== null ? `${ex.weight_kg} kg` : "Choose a weight"}
                    </Text>
                    {ex.notes ? <Text style={styles.meta}>{ex.notes}</Text> : null}
                  </View>
                ))}
                <PrimaryButton
                  label="Log this day"
                  onPress={() => router.push(`/log/${day.day_index}`)}
                />
              </View>
            )}
          </View>
        );
      })}

      <View style={styles.actions}>
        <PrimaryButton label="Adapt next week" onPress={() => router.push("/adapt")} />
        <PrimaryButton label="Workout history" onPress={() => router.push("/history")} />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 40, gap: 12 },
  header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  week: { fontSize: 20, fontWeight: "700" },
  badge: { borderRadius: 12, paddingHorizontal: 10, paddingVertical: 4 },
  badgeText: { color: "#fff", fontSize: 12, fontWeight: "600" },
  rationale: { fontSize: 15, lineHeight: 22 },
  meta: { color: "#666", fontSize: 13 },
  day: { borderWidth: 1, borderColor: "#ddd", borderRadius: 10, overflow: "hidden" },
  dayHeader: { padding: 12, gap: 2 },
  dayTitle: { fontWeight: "700", fontSize: 16 },
  exercises: { padding: 12, paddingTop: 0, gap: 10 },
  exercise: { gap: 2, borderTopWidth: 1, borderTopColor: "#eee", paddingTop: 8 },
  exerciseName: { fontWeight: "600" },
  exerciseDetail: { color: "#333" },
  actions: { gap: 10, marginTop: 8 },
});
