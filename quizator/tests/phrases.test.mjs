import assert from "node:assert/strict";
import test from "node:test";

import { expandPhrase, phraseGenerator } from "../src/quizator/web/js/phrases.mjs";

function sequence(...values) {
  let index = 0;
  return () => values[index++ % values.length];
}

test("picks one alternative per bracket group", () => {
  assert.equal(expandPhrase("[Bien vu|Exact|Parfait], lieutenant.", {}, () => 0), "Bien vu, lieutenant.");
  assert.equal(expandPhrase("[Bien vu|Exact|Parfait], lieutenant.", {}, () => 0.99), "Parfait, lieutenant.");
  assert.equal(expandPhrase("[A|B] et [C|D]", {}, sequence(0.9, 0)), "B et C");
});

test("supports nested alternatives and empty options", () => {
  assert.equal(expandPhrase("[Bravo[ !|.]|Exact]", {}, () => 0), "Bravo !");
  assert.equal(expandPhrase("Bien vu[, lieutenant|].", {}, () => 0.99), "Bien vu.");
});

test("substitutes values after the draw so they are never parsed as templates", () => {
  assert.equal(expandPhrase("Réponse : {answers}", { answers: "[A|B]" }, () => 0), "Réponse : [A|B]");
  assert.equal(expandPhrase("{absent}", {}, () => 0), "{absent}");
});

test("avoids repeating the previous phrase when alternatives exist", () => {
  const next = phraseGenerator(["[Un|Deux]"], sequence(0, 0, 0, 0.9));
  assert.equal(next(), "Un");
  assert.equal(next(), "Deux");
  assert.equal(phraseGenerator(["Seule"], () => 0)(), "Seule");
});