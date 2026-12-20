import { useState } from "react";
import { Modal, Pressable, StyleSheet, Text, View } from "react-native";
import { CoachChat } from "./CoachChat";
import { t, useLanguage } from "./i18n";

// Round "?" button in the bottom-right corner. It opens the coach chat as a sheet over any screen.
export function CoachFab() {
  useLanguage();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Pressable
        onPress={() => setOpen(true)}
        accessibilityRole="button"
        accessibilityLabel={t("Ask the coach")}
        style={({ pressed }) => [styles.fab, pressed && styles.fabPressed]}
      >
        <Text style={styles.fabText}>?</Text>
      </Pressable>

      <Modal visible={open} animationType="slide" transparent onRequestClose={() => setOpen(false)}>
        <View style={styles.backdrop}>
          <Pressable style={styles.backdropTap} onPress={() => setOpen(false)} />
          <View style={styles.sheet}>
            <View style={styles.header}>
              <Text style={styles.title}>{t("Coach")}</Text>
              <Pressable onPress={() => setOpen(false)} accessibilityRole="button" accessibilityLabel={t("Close")}>
                <Text style={styles.close}>✕</Text>
              </Pressable>
            </View>
            <View style={styles.body}>
              <CoachChat />
            </View>
          </View>
        </View>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  fab: {
    position: "absolute",
    right: 16,
    bottom: 24,
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: "#2563eb",
    alignItems: "center",
    justifyContent: "center",
    elevation: 4,
    shadowColor: "#000",
    shadowOpacity: 0.2,
    shadowRadius: 4,
    shadowOffset: { width: 0, height: 2 },
  },
  fabPressed: { opacity: 0.8 },
  fabText: { color: "#fff", fontSize: 26, fontWeight: "600" },
  backdrop: { flex: 1, backgroundColor: "rgba(0,0,0,0.3)", justifyContent: "flex-end" },
  backdropTap: { flex: 1 },
  sheet: { height: "75%", backgroundColor: "#fff", borderTopLeftRadius: 16, borderTopRightRadius: 16 },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: "#eee",
  },
  title: { fontSize: 17, fontWeight: "600" },
  close: { fontSize: 20, color: "#555", paddingHorizontal: 6 },
  body: { flex: 1 },
});
