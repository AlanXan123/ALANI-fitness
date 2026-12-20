import { t, useLanguage } from "../src/i18n";
// Build the next week from the latest logged week, then show what changed and the new week.
import { useRouter } from "expo-router";
import { useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";

import { adaptProgram, type AdaptResponse } from "../src/api";
import { errorMessage, exerciseNames, loadWeeks, nameOf, requireUserId } from "../src/data";
import { ACTION_ICON, uniqueByExercise } from "../src/format";
import { PrimaryButton, StatusView } from "../src/ui";

export default function AdaptScreen() {
  useLanguage();
  const router = useRouter();
  const [names, setNames] = useState<Record<string, string>>({});
  const [result, setResult] = useState<AdaptResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Exercise names from the existing weeks, so the changes can show them.
  useEffect(() => {
    loadWeeks()
      .then(({ weeks }) => setNames(exerciseNames(weeks)))
      .catch(() => setNames({}));
  }, []);

  // Calls POST /users/{id}/programs/adapt. Runs only when the user presses the button.
  async function onAdapt() {
    setLoading(true);
    setError(null);
    try {
      const userId = await requireUserId();
      const response = await adaptProgram(userId);
      setResult(response);
      setNames((prev) => ({ ...prev, ...exerciseNames([response.program]) }));
    } catch (e) {
      setError(errorMessage(e, t("Could not adapt the program.")));
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return <StatusView loading error={null} loadingText={t("Adapting your program... (5-20 seconds)")} />;
  }

  if (result === null) {
    return (
      <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
        <Text style={styles.meta}>
          ALANI reads your logged workouts from the latest week and builds the next one. Weight changes are
          capped at 10% per week. Log a workout for the newest week first, otherwise adapting is refused.
        </Text>
        {error !== null && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{error}</Text>
          </View>
        )}
        <PrimaryButton label={error ? t("Try again") : t("Adapt next week")} onPress={onAdapt} />
        <PrimaryButton label={t("Back to program")} onPress={() => router.replace("/program")} />
      </ScrollView>
    );
  }

  const { program, changes } = result;

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      <Text style={styles.title}>Week {program.week_number}: what changed</Text>
      {changes.length === 0 ? (
        <Text style={styles.meta}>{t("No changes. Keep the same exercises and weights.")}</Text>
      ) : (
        uniqueByExercise(changes).map((c, index) => (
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
        ))
      )}

      <Text style={styles.title}>Week {program.week_number}</Text>
      {program.days.map((day) => (
        <View key={day.day_index} style={styles.day}>
          <Text style={styles.dayTitle}>
            Day {day.day_index}: {day.name} ({day.focus})
          </Text>
          {day.exercises.map((ex) => (
            <Text key={ex.exercise_id} style={styles.detail}>
              {ex.name}: {ex.sets} x {ex.reps_min}-{ex.reps_max}
              {ex.weight_kg !== null ? ` · ${ex.weight_kg} kg` : ""}
            </Text>
          ))}
        </View>
      ))}

      <PrimaryButton label={t("Back to program")} onPress={() => router.replace("/program")} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 110, gap: 12 },
  title: { fontSize: 20, fontWeight: "700", marginTop: 8 },
  meta: { color: "#666", fontSize: 14 },
  change: { borderWidth: 1, borderColor: "#ddd", borderRadius: 10, padding: 12, gap: 4, backgroundColor: "#fff" },
  changeHeader: { flexDirection: "row", alignItems: "center", gap: 8 },
  icon: { fontSize: 20, fontWeight: "700", width: 24, textAlign: "center" },
  changeTitle: { fontWeight: "600", flexShrink: 1 },
  reason: { color: "#333" },
  day: { borderWidth: 1, borderColor: "#ddd", borderRadius: 10, padding: 12, gap: 4, backgroundColor: "#fff" },
  dayTitle: { fontWeight: "700" },
  detail: { color: "#333" },
  errorBox: { backgroundColor: "#fdecea", borderRadius: 8, padding: 12 },
  errorText: { color: "#8a1c1c" },
});
