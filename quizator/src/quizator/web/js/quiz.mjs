export function storageKeys(appId) {
  return { current: `${appId}-quiz-progression-v2`, legacy: `${appId}-quiz-answered-v1` };
}

export function readProgress(storage, appId) {
  const keys = storageKeys(appId);
  const raw = storage.getItem(keys.current);
  if (raw === null) {
    const legacy = storage.getItem(keys.legacy);
    if (legacy === null) return {};
    const ids = JSON.parse(legacy);
    if (!Array.isArray(ids) || !ids.every((id) => typeof id === "string" && /^[a-z0-9-]+$/.test(id))) {
      throw new Error("Ancienne progression illisible.");
    }
    const migrated = Object.fromEntries([...new Set(ids)].map((id) => [id, { correct: false, attempts: 1 }]));
    storage.setItem(keys.current, JSON.stringify(migrated));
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

export function questionsInCategory(questions, category) {
  return category === null ? questions : questions.filter((question) => question.category === category);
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

export function labelFormatter(labels) {
  return (key, values = {}) => {
    const text = key.split(".").reduce((node, part) => node?.[part], labels);
    if (typeof text !== "string") throw new Error(`Label introuvable : ${key}`);
    return text.replace(/\{(\w+)\}/g, (placeholder, name) => (Object.hasOwn(values, name) ? String(values[name]) : placeholder));
  };
}
