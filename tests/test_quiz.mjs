import assert from "node:assert/strict";
import test from "node:test";

import {
  STORAGE_KEY, answersMatch, filteredQuestions, pendingQuestions, questionStats, questionsInCategory, readProgress, shuffled,
} from "../web/quiz.mjs";

function storage(initial = {}) {
  const values = new Map(Object.entries(initial));
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  };
}

test("migrates the previous answered-ID format without discarding progress", () => {
  const store = storage({ "columbo-quiz-answered-v1": '["mobile-01","saison-02","mobile-01"]' });
  assert.deepEqual(readProgress(store), {
    "mobile-01": { correct: false, attempts: 1 },
    "saison-02": { correct: false, attempts: 1 },
  });
  assert.equal(JSON.parse(store.getItem(STORAGE_KEY))["mobile-01"].correct, false);
});

test("rejects malformed or forged persisted progress rather than silently resetting", () => {
  assert.throws(() => readProgress(storage({ [STORAGE_KEY]: "{" })), SyntaxError);
  assert.throws(
    () => readProgress(storage({ [STORAGE_KEY]: '{"mobile-01":{"correct":"yes","attempts":0}}' })),
    /invalide/,
  );
});

test("filters modes and reviews only incorrectly answered questions", () => {
  const questions = [
    { id: "mobile-01", niveau: "Enquête", categorie: "Motifs" },
    { id: "vo-01", niveau: "Repérage", categorie: "Titres" },
    { id: "photo-01", niveau: "Enquête", categorie: "Photos de plateau", image: "scene.jpg" },
  ];
  assert.deepEqual(filteredQuestions(questions, "Enquêtes").map((item) => item.id), ["mobile-01", "photo-01"]);
  assert.deepEqual(filteredQuestions(questions, "Photos").map((item) => item.id), ["photo-01"]);
  assert.deepEqual(pendingQuestions(questions, {
    "mobile-01": { correct: false, attempts: 1 },
    "vo-01": { correct: true, attempts: 1 },
  }, true).map((item) => item.id), ["mobile-01"]);
});

test("reports correct and seen totals globally and for exact categories", () => {
  const questions = [
    { id: "one", categorie: "Photos de plateau" },
    { id: "two", categorie: "Photos de plateau" },
    { id: "three", categorie: "Titres" },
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
