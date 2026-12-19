import { t } from "../src/i18n";
import { Stack } from "expo-router";

// Screens: onboarding form (index), program, day logging (log/[day]), history, and adapt.
export default function RootLayout() {
  return (
    <Stack>
      <Stack.Screen name="index" options={{ title: "ALANI" }} />
      <Stack.Screen name="program" options={{ title: t("Your program") }} />
      <Stack.Screen name="log/[day]" options={{ title: t("Log workout") }} />
      <Stack.Screen name="history" options={{ title: t("History") }} />
      <Stack.Screen name="adapt" options={{ title: t("Adapt next week") }} />
      <Stack.Screen name="users" options={{ title: t("Users") }} />
    </Stack>
  );
}
