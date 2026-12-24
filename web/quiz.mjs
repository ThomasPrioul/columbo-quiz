export const STORAGE_KEY = "columbo-quiz-progression-v2";
const LEGACY_STORAGE_KEY = "columbo-quiz-answered-v1";

export function readProgress(storage) {
  const raw = storage.getItem(STORAGE_KEY);
  if (raw === null) {
    const legacy = storage.getItem(LEGACY_STORAGE_KEY);
    if (legacy === null) return {};
    const ids = JSON.parse(legacy);
    if (!Array.isArray(ids) || !ids.every((id) => typeof id === "string" && /^[a-z0-9-]+$/.test(id))) {
      throw new Error("Ancienne progression illisible.");
    }
    const migrated = Object.fromEntries([...new Set(ids)].map((id) => [id, { correct: false, attempts: 1 }]));
    storage.setItem(STORAGE_KEY, JSON.stringify(migrated));
    return migrated;
  }
  const data = JSON.parse(raw);
  if (!data || Array.isArray(data) || typeof data !== "object") {
    throw new Error("Format de progression invalide.");
  }
  for (const [id, value] of Object.entries(data)) {
    if (!/^[a-z0-9-]+$/.test(id) || !value || typeof value.correct !== "boolean"
      || !Number.isInteger(value.attempts) || value.attempts < 1) {
      throw new Error("Une réponse sauvegardée est invalide.");
    }
  }
  return data;
}

export function filteredQuestions(questions, mode) {
  if (mode === "Toutes") return questions;
  if (mode === "Enquêtes") return questions.filter((question) => question.niveau === "Enquête");
  if (mode === "Photos") return questions.filter((question) => Boolean(question.image));
  return questions.filter((question) => question.categorie === mode);
}

export function questionsInCategory(questions, category) {
  return category === null ? questions : questions.filter((question) => question.categorie === category);
}

export function questionStats(questions, progress) {
  return {
    total: questions.length,
    seen: questions.filter((question) => Object.hasOwn(progress, question.id)).length,
    correct: questions.filter((question) => progress[question.id]?.correct).length,
  };
}

export function pendingQuestions(questions, progress, review = false) {
  return questions.filter((question) => review
    ? progress[question.id]?.correct === false
    : !Object.hasOwn(progress, question.id));
}

export function shuffled(items, random = Math.random) {
  const result = [...items];
  for (let index = result.length - 1; index > 0; index -= 1) {
    const swap = Math.floor(random() * (index + 1));
    [result[index], result[swap]] = [result[swap], result[index]];
  }

  return result;
}

export function answersMatch(answer, selected) {
  const answers = Array.isArray(answer) ? answer : [answer];
  return selected.length === answers.length && new Set(selected).size === answers.length
    && selected.every((choice) => answers.includes(choice));
}
