import { Stack } from "expo-router";

// Screens: onboarding form (index), program, day logging (log/[day]), history, and adapt.
export default function RootLayout() {
  return (
    <Stack>
      <Stack.Screen name="index" options={{ title: "ALANI" }} />
      <Stack.Screen name="program" options={{ title: "Your program" }} />
      <Stack.Screen name="log/[day]" options={{ title: "Log workout" }} />
      <Stack.Screen name="history" options={{ title: "History" }} />
      <Stack.Screen name="adapt" options={{ title: "Adapt next week" }} />
      <Stack.Screen name="users" options={{ title: "Users" }} />
    </Stack>
  );
}
