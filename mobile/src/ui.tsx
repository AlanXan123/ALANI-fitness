import { t, useLanguage } from "./i18n";
// Shared loading, error and button pieces, so every screen looks the same.
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";

// Shows a spinner while loading, an error message with a Retry button, or nothing.
export function StatusView({ loading, error, onRetry, loadingText }: {
  loading: boolean;
  error: string | null;
  onRetry?: () => void;
  loadingText?: string;
}) {
  useLanguage();
  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator />
        {loadingText ? <Text style={styles.meta}>{loadingText}</Text> : null}
      </View>
    );
  }
  if (error !== null) {
    return (
      <View style={styles.center}>
        <Text style={styles.errorText}>{error}</Text>
        {onRetry ? <PrimaryButton label={t("Try again")} onPress={onRetry} /> : null}
      </View>
    );
  }
  return null;
}

export function PrimaryButton({ label, onPress, disabled }: {
  label: string; onPress: () => void; disabled?: boolean;
}) {
  useLanguage();
  return (
    <Pressable onPress={onPress} disabled={disabled} style={[styles.button, disabled && styles.disabled]}>
      <Text style={styles.buttonText}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 20, gap: 16 },
  meta: { color: "#666", fontSize: 13 },
  errorText: { color: "#8a1c1c", textAlign: "center", fontSize: 15 },
  button: { backgroundColor: "#1f6feb", borderRadius: 10, paddingHorizontal: 18, paddingVertical: 12, alignItems: "center" },
  disabled: { opacity: 0.6 },
  buttonText: { color: "#fff", fontWeight: "600", fontSize: 15 },
});
