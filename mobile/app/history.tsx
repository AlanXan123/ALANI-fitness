// Past workouts, newest first.
import { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";

import { listWorkouts, type WorkoutLog } from "../src/api";
import { errorMessage, requireUserId } from "../src/data";
import { StatusView } from "../src/ui";

export default function HistoryScreen() {
  const [workouts, setWorkouts] = useState<WorkoutLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const userId = await requireUserId();
      const list = await listWorkouts(userId);
      // The backend sends newest first; sort again here so the order never depends on it.
      setWorkouts([...list].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : (b.id ?? 0) - (a.id ?? 0))));
    } catch (e) {
      setError(errorMessage(e, "Could not load your history."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading || error !== null) {
    return <StatusView loading={loading} error={error} onRetry={load} loadingText="Loading your history..." />;
  }

  if (workouts.length === 0) {
    return (
      <View style={styles.center}>
        <Text style={styles.meta}>No workouts logged yet.</Text>
      </View>
    );
  }

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      {workouts.map((w, index) => {
        const exercises = new Set(w.sets.map((s) => s.exercise_id)).size;
        return (
          <View key={w.id ?? `${w.date}-${index}`} style={styles.card}>
            <Text style={styles.date}>{w.date}</Text>
            <Text style={styles.detail}>
              Day {w.day_index} · {exercises} exercises · {w.sets.length} sets
            </Text>
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 40, gap: 10 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 20 },
  meta: { color: "#666", fontSize: 15 },
  card: { borderWidth: 1, borderColor: "#ddd", borderRadius: 10, padding: 12, gap: 2 },
  date: { fontWeight: "700", fontSize: 16 },
  detail: { color: "#333" },
});
