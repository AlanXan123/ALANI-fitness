import { Stack } from "expo-router";

// The app has two screens: the onboarding form (index) and the program (program).
export default function RootLayout() {
  return (
    <Stack>
      <Stack.Screen name="index" options={{ title: "ALANI" }} />
      <Stack.Screen name="program" options={{ title: "Your program" }} />
    </Stack>
  );
}
