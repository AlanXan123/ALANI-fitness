// Keeps the user_id between app starts, using AsyncStorage (works on phone and in the browser).
import AsyncStorage from "@react-native-async-storage/async-storage";

const USER_ID_KEY = "alani.user_id";

export async function saveUserId(userId: number): Promise<void> {
  await AsyncStorage.setItem(USER_ID_KEY, String(userId));
}

export async function loadUserId(): Promise<number | null> {
  const value = await AsyncStorage.getItem(USER_ID_KEY);
  return value === null ? null : Number(value);
}
