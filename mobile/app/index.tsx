import { t, useLanguage } from "../src/i18n";
// Onboarding: the user answers a short form, then ALANI builds a weekly program.
import { useRouter } from "expo-router";
import { useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

import { createUser, generateProgram, isRefusal, type Goal, type Injury, type Level, type Profile } from "../src/api";
import { DAYS_OPTIONS, EQUIPMENT_OPTIONS, GOALS, INJURY_OPTIONS, LEVELS } from "../src/options";
import { addUser } from "../src/storage";

const DISCLAIMER = "ALANI is not medical advice. Consult a doctor if you have pain or a medical condition.";

// Add the item if it is missing, remove it if it is there.
function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
}

function Chip({ label, selected, onPress, disabled }: {
  label: string; selected: boolean; onPress?: () => void; disabled?: boolean;
}) {
  useLanguage();
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      style={[styles.chip, selected && styles.chipSelected, disabled && styles.chipDisabled]}
    >
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function OnboardingScreen() {
  useLanguage();
  const router = useRouter();

  const [goal, setGoal] = useState<Goal>("general_fitness");
  const [level, setLevel] = useState<Level>("beginner");
  const [days, setDays] = useState(3);
  const [minutesText, setMinutesText] = useState("60");
  const [equipment, setEquipment] = useState<string[]>(["body only"]);
  const [injuries, setInjuries] = useState<Injury[]>([]);
  const [notes, setNotes] = useState("");
  const [name, setName] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refusalReason, setRefusalReason] = useState<string | null>(null);

  async function onSubmit() {
    setError(null);
    setRefusalReason(null);

    const minutes = Number(minutesText);
    if (!Number.isInteger(minutes) || minutes < 30 || minutes > 120) {
      setError(t("Session length must be a whole number of minutes from 30 to 120."));
      return;
    }

    const profile: Profile = {
      goal,
      level,
      days_per_week: days,
      session_minutes: minutes,
      equipment: Array.from(new Set(["body only", ...equipment])),
      injuries,
      notes: notes.trim(),
    };

    setBusy(true);
    try {
      // 1. Create the user and remember the id on this device.
      const { user_id } = await createUser(profile);
      await addUser({ id: user_id, name: name.trim() || `${t("User")} ${user_id}` });
      // 2. Ask the backend to build the program (this can take 5-20 seconds).
      const result = await generateProgram(user_id);
      if (isRefusal(result)) {
        // Safety refusal: show the reason, do not show a program.
        setRefusalReason(result.reason);
        return;
      }
      router.push("/program");
    } catch (e) {
      setError(e instanceof Error ? e.message : t("Something went wrong. Try again."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
      <View style={styles.disclaimer}>
        <Text style={styles.disclaimerText}>{t(DISCLAIMER)}</Text>
      </View>

      <Text style={styles.label}>{t("Name")}</Text>
      <TextInput style={styles.input} value={name} onChangeText={setName} placeholder={t("For example: Ali")} />

      <Text style={styles.label}>{t("Goal")}</Text>
      <View style={styles.row}>
        {GOALS.map((g) => (
          <Chip key={g.value} label={t(g.label)} selected={goal === g.value} onPress={() => setGoal(g.value)} />
        ))}
      </View>

      <Text style={styles.label}>{t("Level")}</Text>
      <View style={styles.row}>
        {LEVELS.map((l) => (
          <Chip key={l.value} label={t(l.label)} selected={level === l.value} onPress={() => setLevel(l.value)} />
        ))}
      </View>

      <Text style={styles.label}>{t("Days per week")}</Text>
      <View style={styles.row}>
        {DAYS_OPTIONS.map((d) => (
          <Chip key={d} label={String(d)} selected={days === d} onPress={() => setDays(d)} />
        ))}
      </View>

      <Text style={styles.label}>{t("Session length (minutes, 30-120)")}</Text>
      <TextInput
        style={styles.input}
        keyboardType="number-pad"
        value={minutesText}
        onChangeText={setMinutesText}
      />

      <Text style={styles.label}>{t("Equipment you have")}</Text>
      <View style={styles.row}>
        {EQUIPMENT_OPTIONS.map((item) => (
          <Chip
            key={item}
            label={t(item)}
            selected={equipment.includes(item) || item === "body only"}
            disabled={item === "body only"}
            onPress={() => setEquipment(toggle(equipment, item))}
          />
        ))}
      </View>

      <Text style={styles.label}>{t("Injuries or pain areas")}</Text>
      <View style={styles.row}>
        {INJURY_OPTIONS.map((i) => (
          <Chip
            key={i.value}
            label={t(i.label)}
            selected={injuries.includes(i.value)}
            onPress={() => setInjuries(toggle(injuries, i.value))}
          />
        ))}
      </View>

      <Text style={styles.label}>{t("Notes (optional)")}</Text>
      <TextInput
        style={[styles.input, styles.multiline]}
        multiline
        value={notes}
        onChangeText={setNotes}
        placeholder={t("Anything else we should know")}
      />

      {error !== null && (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      )}

      {refusalReason !== null && (
        <View style={styles.refusalBox}>
          <Text style={styles.refusalTitle}>{t("ALANI cannot build a program from these answers.")}</Text>
          <Text style={styles.refusalText}>{refusalReason}</Text>
        </View>
      )}

      <Pressable onPress={onSubmit} disabled={busy} style={[styles.submit, busy && styles.submitBusy]}>
        {busy ? (
          <View style={styles.busyRow}>
            <ActivityIndicator color="#fff" />
            <Text style={styles.submitText}>{t("Building your program... (5-20 seconds)")}</Text>
          </View>
        ) : (
          <Text style={styles.submitText}>{t("Build my program")}</Text>
        )}
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 110, gap: 6 },
  disclaimer: { backgroundColor: "#fff4e5", borderRadius: 8, padding: 12, marginBottom: 8 },
  disclaimerText: { color: "#7a4a00", fontSize: 14 },
  label: { fontWeight: "600", marginTop: 14, marginBottom: 6, fontSize: 15 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { borderWidth: 1, borderColor: "#999", borderRadius: 16, paddingHorizontal: 12, paddingVertical: 6 },
  chipSelected: { backgroundColor: "#1f6feb", borderColor: "#1f6feb" },
  chipDisabled: { opacity: 0.8 },
  chipText: { color: "#222" },
  chipTextSelected: { color: "#fff" },
  input: { borderWidth: 1, borderColor: "#999", borderRadius: 8, padding: 10, fontSize: 16 },
  multiline: { minHeight: 80, textAlignVertical: "top" },
  errorBox: { backgroundColor: "#fdecea", borderRadius: 8, padding: 12, marginTop: 12 },
  errorText: { color: "#8a1c1c" },
  refusalBox: { backgroundColor: "#fdecea", borderRadius: 8, padding: 12, marginTop: 12, gap: 4 },
  refusalTitle: { color: "#8a1c1c", fontWeight: "600" },
  refusalText: { color: "#8a1c1c" },
  submit: { backgroundColor: "#1f6feb", borderRadius: 10, padding: 14, marginTop: 20, alignItems: "center" },
  submitBusy: { opacity: 0.7 },
  submitText: { color: "#fff", fontWeight: "600", fontSize: 16 },
  busyRow: { flexDirection: "row", alignItems: "center", gap: 10 },
});
