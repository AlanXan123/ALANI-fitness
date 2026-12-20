import { t } from "./i18n";
// Keeps the users of this phone and which one is active. Saved with AsyncStorage (phone and browser).
// Only ids and names are stored here. Programs, logs and history always come from the backend.
import AsyncStorage from "@react-native-async-storage/async-storage";

export type LocalUser = { id: number; name: string };

const USERS_KEY = "alani.users";
const ACTIVE_KEY = "alani.active_user";
// Key used by the first version of the app (one user only).
const LEGACY_KEY = "alani.user_id";
const LANG_KEY = "alani.lang";

export async function loadUsers(): Promise<LocalUser[]> {
  const raw = await AsyncStorage.getItem(USERS_KEY);
  if (raw !== null) return JSON.parse(raw) as LocalUser[];

  // Migrate the single user from the first version, if there is one.
  const legacy = await AsyncStorage.getItem(LEGACY_KEY);
  if (legacy === null) return [];
  const users: LocalUser[] = [{ id: Number(legacy), name: `${t("User")} ${legacy}` }];
  await AsyncStorage.setItem(USERS_KEY, JSON.stringify(users));
  await AsyncStorage.setItem(ACTIVE_KEY, legacy);
  await AsyncStorage.removeItem(LEGACY_KEY);
  return users;
}

// Adds a user (or renames it if the id is already here) and makes it the active one.
export async function addUser(user: LocalUser): Promise<void> {
  const users = (await loadUsers()).filter((u) => u.id !== user.id);
  await AsyncStorage.setItem(USERS_KEY, JSON.stringify([...users, user]));
  await setActiveUserId(user.id);
}

export async function removeUser(id: number): Promise<void> {
  const users = (await loadUsers()).filter((u) => u.id !== id);
  await AsyncStorage.setItem(USERS_KEY, JSON.stringify(users));
  if ((await loadActiveUserId()) === id) {
    await setActiveUserId(users.length > 0 ? users[0].id : null);
  }
}

export async function loadActiveUserId(): Promise<number | null> {
  const value = await AsyncStorage.getItem(ACTIVE_KEY);
  return value === null ? null : Number(value);
}

export async function setActiveUserId(id: number | null): Promise<void> {
  if (id === null) {
    await AsyncStorage.removeItem(ACTIVE_KEY);
  } else {
    await AsyncStorage.setItem(ACTIVE_KEY, String(id));
  }
}

// Forgets every user on this phone. The data on the backend is not deleted.
export async function clearLocalData(): Promise<void> {
  await AsyncStorage.multiRemove([USERS_KEY, ACTIVE_KEY, LEGACY_KEY]);
}

export async function loadLanguage(): Promise<"ru" | "en"> {
  const raw = await AsyncStorage.getItem(LANG_KEY);
  return raw === "en" ? "en" : "ru";
}

export async function saveLanguage(lang: "ru" | "en"): Promise<void> {
  await AsyncStorage.setItem(LANG_KEY, lang);
}
