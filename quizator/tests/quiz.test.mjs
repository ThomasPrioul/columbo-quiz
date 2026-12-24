import assert from "node:assert/strict";
import test from "node:test";

import {
  answersMatch, labelFormatter, pendingQuestions, questionStats, questionsInCategory, readProgress, shuffled, storageKeys,
} from "../src/quizator/web/js/quiz.mjs";

function storage(initial = {}) {
  const values = new Map(Object.entries(initial));
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  };
}

test("derives storage keys from the application id, preserving existing Columbo keys", () => {
  assert.deepEqual(storageKeys("columbo"), {
    current: "columbo-quiz-progression-v2",
    legacy: "columbo-quiz-answered-v1",
  });
});

test("migrates the previous answered-ID format without discarding progress", () => {
  const store = storage({ "columbo-quiz-answered-v1": '["mobile-01","saison-02","mobile-01"]' });
  assert.deepEqual(readProgress(store, "columbo"), {
    "mobile-01": { correct: false, attempts: 1 },
    "saison-02": { correct: false, attempts: 1 },
  });
  assert.equal(JSON.parse(store.getItem(storageKeys("columbo").current))["mobile-01"].correct, false);
  assert.deepEqual(readProgress(store, "autre"), {});
});

test("rejects malformed or forged persisted progress rather than silently resetting", () => {
  const key = storageKeys("columbo").current;
  assert.throws(() => readProgress(storage({ [key]: "{" }), "columbo"), SyntaxError);
  assert.throws(
    () => readProgress(storage({ [key]: '{"mobile-01":{"correct":"yes","attempts":0}}' }), "columbo"),
    /invalide/,
  );
});

test("reviews only incorrectly answered questions", () => {
  const questions = [{ id: "mobile-01" }, { id: "vo-01" }, { id: "photo-01" }];
  const progress = { "mobile-01": { correct: false, attempts: 1 }, "vo-01": { correct: true, attempts: 1 } };
  assert.deepEqual(pendingQuestions(questions, progress, true).map((item) => item.id), ["mobile-01"]);
  assert.deepEqual(pendingQuestions(questions, progress).map((item) => item.id), ["photo-01"]);
});

test("reports correct and seen totals globally and for exact categories", () => {
  const questions = [
    { id: "one", category: "Photos de plateau" },
    { id: "two", category: "Photos de plateau" },
    { id: "three", category: "Titres" },
  ];
  const progress = { one: { correct: true, attempts: 1 }, three: { correct: false, attempts: 1 } };
  assert.deepEqual(questionStats(questionsInCategory(questions, null), progress), { total: 3, seen: 2, correct: 1 });
  assert.deepEqual(questionStats(questionsInCategory(questions, "Photos de plateau"), progress), { total: 2, seen: 1, correct: 1 });
  assert.deepEqual(questionStats(questionsInCategory(questions, "Photos"), progress), { total: 0, seen: 0, correct: 0 });
});

test("shuffles a copy with deterministic Fisher–Yates boundaries", () => {
  const values = [1, 2, 3, 4];
  assert.deepEqual(shuffled(values, () => 0), [2, 3, 4, 1]);
  assert.deepEqual(values, [1, 2, 3, 4]);
});

test("requires exactly all correct choices, regardless of selection order", () => {
  assert.equal(answersMatch(["A", "B"], ["B", "A"]), true);
  assert.equal(answersMatch(["A", "B"], ["A"]), false);
  assert.equal(answersMatch(["A", "B"], ["A", "B", "C"]), false);
  assert.equal(answersMatch(["A", "B"], ["A", "A"]), false);
  assert.equal(answersMatch("A", ["A"]), true);
  assert.equal(answersMatch("A", ["B"]), false);
});

test("formats nested labels and fails loudly on unknown keys", () => {
  const t = labelFormatter({ quiz: { score: "{correct} / {total}" } });
  assert.equal(t("quiz.score", { correct: 2, total: 5 }), "2 / 5");
  assert.equal(t("quiz.score", { correct: 2 }), "2 / {total}");
  assert.throws(() => t("quiz.absent"), /introuvable/);
  assert.throws(() => t("quiz"), /introuvable/);
});