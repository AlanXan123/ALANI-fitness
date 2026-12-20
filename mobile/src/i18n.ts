import { useEffect, useState } from "react";

// User-visible text. Russian is the default. The English text is the key in the code,
// so a missing translation falls back to English instead of showing nothing.
// Model output (exercise names, reasons, day titles) is not translated here.

const RU: Record<string, string> = {
  // navigation titles
  "Your program": "Ваша программа",
  "Log workout": "Запись тренировки",
  History: "История",
  "Adapt next week": "Следующая неделя",
  Users: "Пользователи",

  // onboarding
  "ALANI is not medical advice. Consult a doctor if you have pain or a medical condition.":
    "ALANI не заменяет врача. Если есть боль или заболевание, обратитесь к врачу.",
  Name: "Имя",
  "For example: Ali": "Например: Али",
  Goal: "Цель",
  Level: "Уровень",
  "Days per week": "Дней в неделю",
  "Session length (minutes, 30-120)": "Длительность тренировки (минуты, 30–120)",
  "Equipment you have": "Какое оборудование есть",
  "Injuries or pain areas": "Травмы или зоны боли",
  "Notes (optional)": "Заметки (необязательно)",
  "Anything else we should know": "Что ещё нужно знать",
  "Session length must be a whole number of minutes from 30 to 120.":
    "Длительность должна быть целым числом минут от 30 до 120.",
  "Something went wrong. Try again.": "Что-то пошло не так. Попробуйте ещё раз.",
  "ALANI cannot build a program from these answers.": "ALANI не может составить программу по этим ответам.",
  "Building your program... (5-20 seconds)": "Составляем программу... (5–20 секунд)",
  "Build my program": "Составить программу",
  "Standard template": "Стандартный шаблон",
  "Strength": "Сила",
  "Muscle growth": "Набор мышц",
  "General fitness": "Общая физподготовка",
  "Fat loss": "Снижение жира",
  Beginner: "Новичок",
  Intermediate: "Средний",
  Advanced: "Продвинутый",
  Shoulder: "Плечо",
  Knee: "Колено",
  "Lower back": "Поясница",
  Wrist: "Запястье",
  Elbow: "Локоть",
  Hip: "Бедро",
  Ankle: "Голеностоп",

  // program screen
  "Loading your program...": "Загружаем программу...",
  "Could not load the program.": "Не удалось загрузить программу.",
  Adapted: "Адаптирована",
  "What changed": "Что изменилось",
  "since week": "с недели",
  "Choose a weight": "Выберите вес",
  "Log this day": "Записать этот день",
  "Adapt: build week": "Адаптировать: неделя",
  "from the latest week": "по последней неделе",
  "Workout history": "История тренировок",
  "Users on this phone": "Пользователи на этом телефоне",
  "Week": "Неделя",
  "of": "из",
  "Day": "День",

  // log screen
  "Reps must be a whole number from 0 to 50.": "Повторы — целое число от 0 до 50.",
  "Weight must be from 0 to 200 kg.": "Вес — от 0 до 200 кг.",
  "Could not load this day.": "Не удалось загрузить этот день.",
  "Could not save the workout.": "Не удалось сохранить тренировку.",
  "Day not found.": "День не найден.",
  "Loading the day...": "Загружаем день...",
  "Check the numbers and change anything that differs from what you did.":
    "Проверьте цифры и поправьте, что отличается от того, что вы делали.",
  "Saving again adds a new entry to history.": "Повторное сохранение добавит новую запись в историю.",
  "Nothing saved for this day yet: showing the plan.": "Для этого дня ещё ничего не сохранено: показываем план.",
  "Showing your last save for this day": "Показаны последние сохранённые данные за этот день",
  "Saving...": "Сохраняем...",
  "Save workout": "Сохранить тренировку",
  Reps: "Повторы",
  Weight: "Вес",
  RPE: "RPE",

  // history screen
  "Loading your history...": "Загружаем историю...",
  "Could not load your history.": "Не удалось загрузить историю.",
  "No workouts logged yet.": "Тренировок пока нет.",
  "Week ?": "Неделя ?",
  exercises: "упр.",
  sets: "подх.",

  // adapt screen
  "Adapting your program... (5-20 seconds)": "Адаптируем программу... (5–20 секунд)",
  "Could not adapt the program.": "Не удалось адаптировать программу.",
  "No changes. Keep the same exercises and weights.": "Изменений нет. Упражнения и веса остаются прежними.",
  "Try again": "Попробовать снова",
  "Back to program": "Назад к программе",
  "Loading users...": "Загружаем пользователей...",
  "Could not read the users on this phone.": "Не удалось прочитать пользователей на этом телефоне.",
  "No users yet.": "Пользователей пока нет.",
  Open: "Открыть",
  "Remove from phone": "Удалить с телефона",
  "New user": "Новый пользователь",
  "Tap again to forget all users": "Нажмите ещё раз, чтобы стереть всех пользователей",
  "Forget all users on this phone": "Стереть всех пользователей с телефона",

  // extra pieces used inside longer messages
  User: "Пользователь",
  Set: "Подход",
  reps: "повт.",
  "is not in your program.": "нет в вашей программе.",
  "The backend returned an error": "Сервер вернул ошибку",
  status: "код",
  "The backend did not answer within": "Сервер не ответил за",
  "seconds. Try again.": "секунд. Попробуйте ещё раз.",
  "Cannot reach the ALANI backend at": "Не удаётся подключиться к серверу ALANI по адресу",
  "Check that it is running and that": "Проверьте, что он запущен и что",
  "EXPO_PUBLIC_API_URL is reachable from this device (on a phone, use your computer's Wi-Fi address).":
    "адрес EXPO_PUBLIC_API_URL доступен с этого устройства (на телефоне используйте Wi-Fi адрес компьютера).",

  // equipment (the values sent to the backend stay English; only labels are translated)
  "body only": "Свой вес",
  dumbbell: "Гантели",
  barbell: "Штанга",
  kettlebells: "Гири",
  cable: "Блочный тренажёр",
  machine: "Тренажёры",
  bands: "Резинки",
  "e-z curl bar": "Гриф EZ",
  "medicine ball": "Медбол",
  "exercise ball": "Фитбол",
  "foam roll": "Валик",

  // coach chat
  Coach: "Тренер",
  "Ask the coach": "Спросить тренера",
  "Ask about your program": "Задайте вопрос о программе",
  Send: "Отправить",
  Close: "Закрыть",
  Back: "Назад",
  "Sending...": "Отправляем...",
  "The coach is thinking... (up to a minute)": "Тренер думает... (до минуты)",
  "Message is too long (max 500 characters).": "Сообщение слишком длинное (не более 500 символов).",
  "Could not reach the coach.": "Не удалось связаться с тренером.",
  "Coach note": "Тренер отвечает по вашей текущей неделе. Он не меняет программу и не заменяет врача.",

  // language switch
  Language: "Язык",

  // shared
  "Loading...": "Загрузка...",
  "No user on this device yet. Create one first.": "На этом телефоне ещё нет пользователя. Сначала создайте его.",
  "No program yet. Fill in the form first.": "Программы пока нет. Сначала заполните анкету.",
  "The backend did not answer within 90 seconds. Try again.":
    "Сервер не ответил за 90 секунд. Попробуйте ещё раз.",
};

export type Lang = "ru" | "en";

let current: Lang = "ru";
const listeners = new Set<() => void>();

export function getLanguage(): Lang {
  return current;
}

export function setLanguage(lang: Lang): void {
  if (lang === current) return;
  current = lang;
  listeners.forEach((listener) => listener());
}

export function t(key: string): string {
  if (current === "en") return key;
  return RU[key] ?? key;
}

// Components call this so they re-render when the language changes.
export function useLanguage(): Lang {
  const [lang, setLang] = useState<Lang>(current);
  useEffect(() => {
    const update = () => setLang(current);
    listeners.add(update);
    update();
    return () => {
      listeners.delete(update);
    };
  }, []);
  return lang;
}
