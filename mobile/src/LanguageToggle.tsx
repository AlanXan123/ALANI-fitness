import { Pressable, StyleSheet, Text, View } from "react-native";
import { Lang, setLanguage, useLanguage } from "./i18n";
import { saveLanguage } from "./storage";

// Small RU | EN switch for the screen header. The choice is saved on the phone.
export function LanguageToggle() {
  const lang = useLanguage();
  function choose(next: Lang) {
    setLanguage(next);
    void saveLanguage(next);
  }
  return (
    <View style={styles.row}>
      {(["ru", "en"] as Lang[]).map((item) => (
        <Pressable
          key={item}
          onPress={() => choose(item)}
          accessibilityRole="button"
          accessibilityState={{ selected: lang === item }}
          style={[styles.option, lang === item && styles.selected]}
        >
          <Text style={[styles.text, lang === item && styles.selectedText]}>{item.toUpperCase()}</Text>
        </Pressable>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", borderWidth: 1, borderColor: "#2563eb", borderRadius: 8, overflow: "hidden", marginRight: 8 },
  option: { paddingHorizontal: 8, paddingVertical: 4 },
  selected: { backgroundColor: "#2563eb" },
  text: { color: "#2563eb", fontSize: 13, fontWeight: "600" },
  selectedText: { color: "#fff" },
});
