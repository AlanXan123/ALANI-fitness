import { useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { askCoach } from "./api";
import { errorMessage, requireUserId } from "./data";
import { t, useLanguage } from "./i18n";
import { PrimaryButton } from "./ui";

// Simple coach chat: one question at a time, answered about the current week only.
// The chat is kept in this component only; it is not saved on the phone or the server.
type Message = { id: number; from: "you" | "coach"; text: string };

const MAX_LENGTH = 500;

export function CoachChat() {
  useLanguage();
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    if (text.length > MAX_LENGTH) {
      setError(t("Message is too long (max 500 characters)."));
      return;
    }
    setError(null);
    setBusy(true);
    setMessages((list) => [...list, { id: Date.now(), from: "you", text }]);
    setInput("");
    try {
      const userId = await requireUserId();
      const response = await askCoach(userId, text);
      setMessages((list) => [...list, { id: Date.now() + 1, from: "coach", text: response.reply }]);
    } catch (e) {
      setError(errorMessage(e, t("Could not reach the coach.")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView contentInsetAdjustmentBehavior="automatic" contentContainerStyle={styles.container}>
      <Text style={styles.note}>{t("Coach note")}</Text>

      {messages.map((m) => (
        <View key={m.id} style={m.from === "you" ? styles.mine : styles.theirs}>
          <Text style={styles.text}>{m.text}</Text>
        </View>
      ))}

      {busy && <Text style={styles.meta}>{t("The coach is thinking... (up to a minute)")}</Text>}
      {error && <Text style={styles.error}>{error}</Text>}

      <TextInput
        style={styles.input}
        value={input}
        onChangeText={setInput}
        placeholder={t("Ask about your program")}
        multiline
        maxLength={MAX_LENGTH}
        editable={!busy}
      />
      <PrimaryButton label={busy ? t("Sending...") : t("Send")} onPress={send} disabled={busy || !input.trim()} />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 10 },
  note: { color: "#666", fontSize: 13 },
  mine: { alignSelf: "flex-end", backgroundColor: "#e6f0ff", padding: 10, borderRadius: 10, maxWidth: "85%" },
  theirs: { alignSelf: "flex-start", backgroundColor: "#f2f2f2", padding: 10, borderRadius: 10, maxWidth: "85%" },
  text: { fontSize: 15, lineHeight: 21 },
  meta: { color: "#666" },
  error: { color: "#b00020" },
  input: { borderWidth: 1, borderColor: "#ccc", borderRadius: 8, padding: 10, minHeight: 60, fontSize: 15 },
});
