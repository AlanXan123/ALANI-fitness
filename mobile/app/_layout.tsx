import { useEffect } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Stack, router } from "expo-router";
import { CoachFab } from "../src/CoachFab";
import { LanguageToggle } from "../src/LanguageToggle";
import { setLanguage, t, useLanguage } from "../src/i18n";
import { loadLanguage } from "../src/storage";

// Header on the left: back arrow (when there is a screen to go back to) and the RU / EN switch.
function HeaderLeft({ canGoBack }: { canGoBack?: boolean }) {
  return (
    <View style={styles.headerLeft}>
      {canGoBack ? (
        <Pressable onPress={() => router.back()} accessibilityRole="button" accessibilityLabel={t("Back")} hitSlop={8}>
          <Text style={styles.back}>‹</Text>
        </Pressable>
      ) : null}
      <LanguageToggle />
    </View>
  );
}

// Screens: onboarding form (index), program, day logging (log/[day]), history, adapt, coach, users.
export default function RootLayout() {
  useLanguage();
  useEffect(() => {
    // Apply the language saved on this phone (Russian if none was saved).
    void loadLanguage().then(setLanguage);
  }, []);
  return (
    <View style={{ flex: 1 }}>
      <Stack screenOptions={{ headerLeft: (props) => <HeaderLeft canGoBack={props.canGoBack} /> }}>
        <Stack.Screen name="index" options={{ title: "ALANI" }} />
        <Stack.Screen name="program" options={{ title: t("Your program") }} />
        <Stack.Screen name="log/[day]" options={{ title: t("Log workout") }} />
        <Stack.Screen name="history" options={{ title: t("History") }} />
        <Stack.Screen name="adapt" options={{ title: t("Adapt next week") }} />
        <Stack.Screen name="coach" options={{ title: t("Coach") }} />
        <Stack.Screen name="users" options={{ title: t("Users") }} />
      </Stack>
      <CoachFab />
    </View>
  );
}

const styles = StyleSheet.create({
  headerLeft: { flexDirection: "row", alignItems: "center", gap: 6 },
  back: { fontSize: 34, color: "#2563eb", lineHeight: 34, paddingRight: 4 },
});
