import { STORAGE_KEY, readProgress, questionsInCategory, questionStats, pendingQuestions, shuffled, answersMatch } from "./quiz.mjs";

const byId = (id) => document.getElementById(id);
let quiz;
let current;
let submitted = false;
let selectedChoices = new Set();
let progress = {};
let queue = [];
let reviewing = false;
let storageAvailable = true;
let category = null;
let onQuizPage = false;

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
  return questionsInCategory(quiz.questions, category);
}

function updateProgress() {
  const selected = pool();
  const { seen, correct, total } = questionStats(selected, progress);
  byId("progress-count").textContent = `${seen} / ${total}`;
  byId("score").textContent = `${correct} résolues · ${total - seen} nouvelles`;
  byId("progress-bar").style.width = `${total ? 100 * seen / total : 0}%`;
  byId("review").disabled = pendingQuestions(onQuizPage ? selected : quiz.questions, progress, true).length === 0;
}

function routeFor(review, selectedCategory) {
  const type = review ? "revision" : "question";
  return `#${type}/${selectedCategory === null ? "all" : `category/${encodeURIComponent(selectedCategory)}`}`;
}

function updateHome() {
  const { total, seen, correct } = questionStats(quiz.questions, progress);
  byId("overall-score").textContent = `${correct} / ${total} réussies`;
  byId("overall-detail").textContent = `${seen} vues · ${total - seen} nouvelles`;
  byId("play-all").hidden = false;
  const categories = [...new Set(quiz.questions.map((question) => question.categorie))].sort((a, b) => a.localeCompare(b, "fr"));
  const cards = categories.map((name) => {
    const stats = questionStats(questionsInCategory(quiz.questions, name), progress);
    const link = document.createElement("a");
    link.className = "category-card";
    link.href = routeFor(false, name);
    const title = document.createElement("strong");
    title.textContent = name;
    const count = document.createElement("span");
    count.textContent = `${stats.correct} / ${stats.total} réussies`;
    const arrow = document.createElement("span");
    arrow.className = "category-arrow";
    arrow.setAttribute("aria-hidden", "true");
    arrow.textContent = "→";
    link.append(title, count, arrow);
    return link;
  });
  byId("categories").replaceChildren(...cards);
}

function showRoute() {
  if (!quiz) return;
  for (const id of ["settings-dialog", "sources-dialog"]) {
    if (byId(id).open) byId(id).close();
  }
  const parts = location.hash.slice(1).split("/");
  let selectedCategory = null;
  let quizRoute = (parts[0] === "question" || parts[0] === "revision") && parts[1] === "all" && parts.length === 2;
  if ((parts[0] === "question" || parts[0] === "revision") && parts[1] === "category" && parts.length === 3) {
    try {
      selectedCategory = decodeURIComponent(parts[2]);
      quizRoute = quiz.questions.some((question) => question.categorie === selectedCategory);
    } catch (error) {
      console.error("Adresse de catégorie invalide.", error);
    }
  }
  if (!quizRoute && location.hash && location.hash !== "#accueil") {
    warn("Ce dossier est introuvable. Choisissez un thème sur la page d'accueil.");
  }
  onQuizPage = quizRoute;
  category = quizRoute ? selectedCategory : null;
  byId("home").hidden = quizRoute;
  byId("quiz-page").hidden = !quizRoute;
  if (quizRoute) {
    byId("current-mode").textContent = category ?? "Toutes les questions";
    startSession(parts[0] === "revision");
  } else {
    updateHome();
    updateProgress();
    byId("home-title").focus();
  }
  window.scrollTo(0, 0);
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
  selectedChoices = new Set();
  byId("card").classList.remove("answered");
  byId("choices").replaceChildren();
  byId("feedback").replaceChildren();
  byId("feedback").classList.remove("correct", "incorrect");
  byId("feedback").hidden = true;
  byId("next").hidden = true;
  byId("submit").hidden = true;
  byId("submit").disabled = true;
  byId("choice-hint").hidden = true;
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
      : "Toutes les questions de ce thème ont été vues. Révisez vos erreurs ou choisissez un autre thème.";
    byId("question").focus();
    return;
  }
  byId("category").textContent = current.categorie;
  byId("question").textContent = current.question;
  const multiple = Array.isArray(current.reponse);
  byId("choice-hint").hidden = !multiple;
  byId("submit").hidden = !multiple;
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
    if (multiple) button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => {
      if (!multiple) {
        submitAnswer([choice]);
        return;
      }
      if (selectedChoices.has(choice)) selectedChoices.delete(choice);
      else selectedChoices.add(choice);
      button.setAttribute("aria-pressed", String(selectedChoices.has(choice)));
      byId("submit").disabled = selectedChoices.size === 0;
    });
    byId("choices").append(button);
  });
  byId("question").focus();
}

function submitAnswer(selected) {
  if (!current || submitted) return;
  submitted = true;
  const answers = Array.isArray(current.reponse) ? current.reponse : [current.reponse];
  const correct = answersMatch(current.reponse, selected);
  byId("card").classList.add("answered");
  for (const button of byId("choices").querySelectorAll(".choice")) {
    button.disabled = true;
    const choice = button.lastElementChild.textContent;
    if (answers.includes(choice)) button.classList.add("correct");
    else if (selected.includes(choice)) button.classList.add("incorrect");
  }
  const heading = document.createElement("strong");
  heading.textContent = correct
    ? "✅ Bien vu, lieutenant."
    : `❌ ${answers.length > 1 ? "Les bonnes réponses" : "La bonne réponse"} : ${answers.join(" ; ")}`;
  heading.tabIndex = -1;
  const detail = document.createElement("p");
  detail.textContent = current.explication;
  const episode = quiz.episodes.find((item) => item.numero === current.episode);
  const evidenceItems = [{ texte: current.preuve, source: current.source, fiche: current.fiche, titre: episode.fr }, ...(current.preuves ?? [])];
  byId("source-evidence").replaceChildren(...evidenceItems.map((evidence) => {
    const section = document.createElement("section");
    const title = document.createElement("strong");
    title.textContent = evidence.titre;
    const quote = document.createElement("blockquote");
    quote.textContent = evidence.texte;
    const links = document.createElement("p");
    const source = document.createElement("a");
    source.href = evidence.source;
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    source.textContent = "Source Wikipédia";
    const fiche = document.createElement("a");
    fiche.href = `./${evidence.fiche}`;
    fiche.textContent = "Fiche Markdown (hors ligne)";
    links.append(source, " · ", fiche);
    section.append(title, quote, links);
    return section;
  }));
  byId("episode-label").textContent = `${episode.repere} · ${episode.fr}`;
  const sources = document.createElement("button");
  sources.type = "button";
  sources.className = "text-button";
  sources.textContent = "Voir l'extrait et les sources";
  sources.setAttribute("aria-haspopup", "dialog");
  sources.addEventListener("click", () => byId("sources-dialog").showModal());
  byId("feedback").append(heading, detail, sources);
  byId("feedback").classList.add(correct ? "correct" : "incorrect");
  byId("feedback").hidden = false;
  byId("skip").hidden = true;
  byId("submit").hidden = true;
  byId("choice-hint").hidden = true;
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
byId("submit").addEventListener("click", () => {
  if (selectedChoices.size) submitAnswer([...selectedChoices]);
});
window.addEventListener("hashchange", showRoute);
byId("settings-open").addEventListener("click", () => byId("settings-dialog").showModal());
for (const id of ["settings-dialog", "sources-dialog"]) {
  byId(id).addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      byId(id).close();
    }
  });
}
byId("review").addEventListener("click", () => {
  byId("settings-dialog").close();
  const route = routeFor(true, onQuizPage ? category : null);
  if (location.hash === route) startSession(true);
  else location.hash = route;
});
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
  if (onQuizPage) {
    const route = routeFor(false, category);
    if (location.hash === route) startSession();
    else location.hash = route;
  } else updateHome();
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
    for (const id of ["reset", "skip"]) byId(id).disabled = false;
    showRoute();
    await prepareOffline();
  } catch (error) {
    byId("overall-score").textContent = "Le dossier n'a pas pu être ouvert.";
    warn(error.message, error);
  }
}
init();
