import { STORAGE_KEY, readProgress, filteredQuestions, pendingQuestions, shuffled } from "./quiz.mjs";

const byId = (id) => document.getElementById(id);
let quiz;
let current;
let submitted = false;
let progress = {};
let queue = [];
let reviewing = false;
let storageAvailable = true;

function warn(message, error) {
  byId("notice").hidden = false;
  byId("notice").textContent = message;
  if (error) console.error(message, error);
}

try {
  progress = readProgress(localStorage);
} catch (error) {
  storageAvailable = false;
  warn("Progression illisible ou stockage inaccessible. Cette partie reste en mémoire ; utilisez « Effacer ma progression » pour réinitialiser.", error);
}

function pool() {
  return filteredQuestions(quiz.questions, byId("mode").value);
}

function updateProgress() {
  const selected = pool();
  const seen = selected.filter((question) => Object.hasOwn(progress, question.id)).length;
  const correct = selected.filter((question) => progress[question.id]?.correct).length;
  byId("progress-count").textContent = `${seen} / ${selected.length}`;
  byId("score").textContent = `${correct} résolues · ${selected.length - seen} nouvelles`;
  byId("progress-bar").style.width = `${selected.length ? 100 * seen / selected.length : 0}%`;
  byId("review").disabled = pendingQuestions(selected, progress, true).length === 0;
}

function saveProgress() {
  if (storageAvailable) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(progress));
    } catch (error) {
      storageAvailable = false;
      warn("Sauvegarde impossible sur cet appareil. La partie continue, mais cette progression sera perdue à la fermeture.", error);
    }
  }
  updateProgress();
}

function startSession(review = false) {
  reviewing = review;
  queue = shuffled(pendingQuestions(pool(), progress, review));
  chooseQuestion();
}

function chooseQuestion() {
  current = queue.pop();
  submitted = false;
  byId("card").classList.remove("answered");
  byId("choices").replaceChildren();
  byId("feedback").replaceChildren();
  byId("feedback").classList.remove("correct", "incorrect");
  byId("feedback").hidden = true;
  byId("next").hidden = true;
  byId("skip").hidden = !current;
  byId("image-wrap").hidden = true;
  byId("image-credit").hidden = true;
  byId("image-error").hidden = true;
  byId("episode-label").textContent = "";
  updateProgress();
  if (!current) {
    byId("category").textContent = reviewing ? "Révision terminée" : "Dossier parcouru";
    byId("question").textContent = reviewing
      ? "Fin de la révision. Vous pouvez reprendre les erreurs restantes."
      : "Toutes les questions de ce mode ont été vues. Révisez vos erreurs ou changez de dossier.";
    return;
  }
  byId("category").textContent = current.categorie;
  byId("question").textContent = current.question;
  const image = current.image ? quiz.images[current.image] : null;
  if (image) {
    byId("image-wrap").hidden = false;
    byId("image-credit").hidden = false;
    byId("question-image").alt = "Photo de plateau : identifiez le personnage désigné dans la question.";
    byId("question-image").src = `./medias/${image.file}`;
    byId("image-credit").href = image.source;
    byId("image-credit").textContent = `${image.author} · ${image.license} · Source et licence`;
  }
  shuffled(current.choix).forEach((choice, index) => {
    const button = document.createElement("button");
    button.className = "choice";
    button.type = "button";
    const letter = document.createElement("span");
    letter.className = "choice-letter";
    letter.textContent = String.fromCharCode(65 + index);
    const text = document.createElement("span");
    text.textContent = choice;
    button.append(letter, text);
    button.addEventListener("click", () => submitAnswer(button, choice));
    byId("choices").append(button);
  });
  byId("question").focus();
}

function submitAnswer(selected, answer) {
  if (!current || submitted) return;
  submitted = true;
  const correct = answer === current.reponse;
  byId("card").classList.add("answered");
  for (const button of byId("choices").querySelectorAll(".choice")) {
    button.disabled = true;
    if (button.lastElementChild.textContent === current.reponse) button.classList.add("correct");
  }
  if (!correct) selected.classList.add("incorrect");
  const heading = document.createElement("strong");
  heading.textContent = correct
    ? "✅ Bien vu, lieutenant."
    : `❌ La bonne réponse : ${current.reponse}`;
  heading.tabIndex = -1;
  const detail = document.createElement("p");
  detail.textContent = current.explication;
  const evidence = document.createElement("blockquote");
  evidence.textContent = current.preuve;
  const episode = quiz.episodes.find((item) => item.numero === current.episode);
  byId("episode-label").textContent = `${episode.repere} · ${episode.fr}`;
  const source = document.createElement("a");
  source.href = current.source;
  source.target = "_blank";
  source.rel = "noopener noreferrer";
  source.textContent = "Source Wikipédia";
  const fiche = document.createElement("a");
  fiche.href = `./${current.fiche}`;
  fiche.textContent = "Fiche Markdown (hors ligne)";
  const links = document.createElement("p");
  links.append(source, " · ", fiche);
  const sources = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Voir l'extrait et les sources";
  sources.append(summary, evidence, links);
  byId("feedback").append(heading, detail, sources);
  byId("feedback").classList.add(correct ? "correct" : "incorrect");
  byId("feedback").hidden = false;
  byId("skip").hidden = true;
  byId("next").hidden = false;
  progress[current.id] = { correct, attempts: (progress[current.id]?.attempts || 0) + 1 };
  saveProgress();
  heading.focus();
}

byId("question-image").addEventListener("error", () => {
  byId("image-error").hidden = false;
  byId("image-error").textContent = "Photo indisponible. Passez cette question sans l'enregistrer.";
  console.error("Photo indisponible :", byId("question-image").src);
});
byId("next").addEventListener("click", chooseQuestion);
byId("skip").addEventListener("click", chooseQuestion);
byId("mode").addEventListener("change", () => startSession());
byId("review").addEventListener("click", () => startSession(true));
byId("reset").addEventListener("click", () => {
  if (!quiz || !confirm("Effacer toutes les réponses déjà données sur cet appareil ?")) return;
  try {
    localStorage.removeItem(STORAGE_KEY);
    storageAvailable = true;
    byId("notice").hidden = true;
  } catch (error) {
    warn("Le stockage reste inaccessible ; seule la progression en mémoire est réinitialisée.", error);
  }
  progress = {};
  saveProgress();
  startSession();
});

async function prepareOffline() {
  if (!("serviceWorker" in navigator)) {
    byId("offline").textContent = "Mode hors ligne non pris en charge";
    return;
  }
  let reloading = false;
  const wasControlled = Boolean(navigator.serviceWorker.controller);
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (wasControlled && !reloading) {
      reloading = true;
      location.reload();
    }
  });
  try {
    const registration = await navigator.serviceWorker.register("./service-worker.js");
    function observe(worker) {
      worker.addEventListener("statechange", () => {
        if (worker.state === "redundant") {
          byId("offline").textContent = "Préchargement interrompu : rechargez en ligne";
        }
      });
    }
    if (registration.installing) observe(registration.installing);
    registration.addEventListener("updatefound", () => {
      if (registration.installing) observe(registration.installing);
    });
    await navigator.serviceWorker.ready;
    byId("offline").textContent = "Disponible hors ligne";
  } catch (error) {
    byId("offline").textContent = "Mode hors ligne indisponible";
    warn("Impossible de préparer le mode hors ligne. Le quiz reste utilisable en ligne.", error);
  }
}

async function init() {
  try {
    const response = await fetch("./data.json");
    if (!response.ok) throw new Error(`Impossible de charger le dossier (${response.status}).`);
    quiz = await response.json();
    if (quiz.schema !== 1 || !Array.isArray(quiz.questions) || !quiz.questions.length) {
      throw new Error("Version de données invalide. Rechargez le site.");
    }
    for (const id of ["mode", "reset", "skip"]) byId(id).disabled = false;
    startSession();
    await prepareOffline();
  } catch (error) {
    byId("question").textContent = "Le dossier n'a pas pu être ouvert.";
    byId("category").textContent = "Erreur";
    warn(error.message, error);
  }
}
init();
