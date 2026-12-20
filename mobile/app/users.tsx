import { t, useLanguage } from "../src/i18n";
// Users kept on this phone. Switch between them, add a new one, or forget them on this phone.
import { useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";

import { errorMessage } from "../src/data";
import {
  clearLocalData,
  loadActiveUserId,
  loadUsers,
  removeUser,
  setActiveUserId,
  type LocalUser,
} from "../src/storage";
import { PrimaryButton, StatusView } from "../src/ui";

export default function UsersScreen() {
  useLanguage();
  const router = useRouter();
  const [users, setUsers] = useState<LocalUser[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setUsers(await loadUsers());
      setActiveId(await loadActiveUserId());
    } catch (e) {
      setError(errorMessage(e, t("Could not read the users on this phone.")));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function onOpen(id: number) {
    await setActiveUserId(id);
    router.replace("/program");
  }

  async function onRemove(id: number) {
    await removeUser(id);
    await load();
  }

  async function onClear() {
    if (!confirmClear) {
      setConfirmClear(true);
      return;
    }
    await clearLocalData();
    setConfirmClear(false);
    router.replace("/");
  }

  if (loading || error !== null) {
    return <StatusView loading={loading} error={error} onRetry={load} loadingText={t("Loading users...")} />;
  }

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      <Text style={styles.title}>{t("Users on this phone")}</Text>
      <Text style={styles.meta}>
        Each user has its own program and logs on the backend. Removing a user here only forgets it on this phone.
      </Text>

      {users.length === 0 && <Text style={styles.meta}>{t("No users yet.")}</Text>}

      {users.map((u) => {
        const active = u.id === activeId;
        return (
          <View key={u.id} style={[styles.card, active && styles.cardActive]}>
            <Text style={styles.name}>
              {u.name} {active ? "· active" : ""}
            </Text>
            <Text style={styles.meta}>User id {u.id}</Text>
            <View style={styles.row}>
              {!active && <PrimaryButton label={t("Open")} onPress={() => onOpen(u.id)} />}
              <PrimaryButton label={t("Remove from phone")} onPress={() => onRemove(u.id)} />
            </View>
          </View>
        );
      })}

      <PrimaryButton label={t("New user")} onPress={() => router.push("/")} />

      <View style={styles.dangerBox}>
        <Text style={styles.dangerText}>
          Forget every user on this phone. Data on the backend stays.
        </Text>
        <PrimaryButton
          label={confirmClear ? t("Tap again to forget all users") : t("Forget all users on this phone")}
          onPress={onClear}
        />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 20, paddingBottom: 110, gap: 12 },
  title: { fontSize: 20, fontWeight: "700" },
  meta: { color: "#666", fontSize: 13 },
  card: { borderWidth: 1, borderColor: "#ddd", borderRadius: 12, padding: 14, gap: 6, backgroundColor: "#fff" },
  cardActive: { borderColor: "#1f6feb", borderWidth: 2 },
  name: { fontSize: 16, fontWeight: "700" },
  row: { flexDirection: "row", gap: 8, flexWrap: "wrap", marginTop: 6 },
  dangerBox: { gap: 8, marginTop: 16, borderTopWidth: 1, borderTopColor: "#ddd", paddingTop: 16 },
  dangerText: { color: "#8a1c1c", fontSize: 13 },
});
