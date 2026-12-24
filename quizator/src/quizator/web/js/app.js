import { storageKeys, readProgress, questionsInCategory, questionStats, pendingQuestions, shuffled, answersMatch, labelFormatter } from "./quiz.mjs";
import { phraseGenerator } from "./phrases.mjs";

const byId = (id) => document.getElementById(id);
const config = JSON.parse(byId("quizator-config").textContent);
const t = labelFormatter(config.labels);
const feedbackPhrases = {
  correct: phraseGenerator(config.labels.feedback.correct),
  incorrect: phraseGenerator(config.labels.feedback.incorrect),
  incorrectMultiple: phraseGenerator(config.labels.feedback.incorrect_multiple),
};
const STORAGE_KEY = storageKeys(config.id).current;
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
  progress = readProgress(localStorage, config.id);
} catch (error) {
  storageAvailable = false;
  warn(t("errors.storage_unreadable"), error);
}

function pool() {
  return questionsInCategory(quiz.questions, category);
}

function updateProgress() {
  const selected = pool();
  const { seen, correct, total } = questionStats(selected, progress);
  byId("progress-count").textContent = `${seen} / ${total}`;
  byId("score").textContent = t("quiz.score", { correct, new: total - seen });
  byId("progress-bar").style.width = `${total ? 100 * seen / total : 0}%`;
  byId("review").disabled = pendingQuestions(onQuizPage ? selected : quiz.questions, progress, true).length === 0;
}

function routeFor(review, selectedCategory) {
  const type = review ? "revision" : "question";
  return `#${type}/${selectedCategory === null ? "all" : `category/${encodeURIComponent(selectedCategory)}`}`;
}

function updateHome() {
  const { total, seen, correct } = questionStats(quiz.questions, progress);
  byId("overall-score").textContent = t("home.overall_score", { correct, total });
  byId("overall-detail").textContent = t("home.overall_detail", { seen, new: total - seen });
  byId("play-all").hidden = false;
  const categories = [...new Set(quiz.questions.map((question) => question.category))].sort((a, b) => a.localeCompare(b, config.lang));
  const cards = categories.map((name) => {
    const stats = questionStats(questionsInCategory(quiz.questions, name), progress);
    const link = document.createElement("a");
    link.className = "category-card";
    link.href = routeFor(false, name);
    const title = document.createElement("strong");
    title.textContent = name;
    const count = document.createElement("span");
    count.textContent = t("home.category_score", stats);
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
      quizRoute = quiz.questions.some((question) => question.category === selectedCategory);
    } catch (error) {
      console.error("Adresse de catégorie invalide.", error);
    }
  }
  if (!quizRoute && location.hash && location.hash !== "#accueil") {
    warn(t("errors.route_not_found"));
  }
  onQuizPage = quizRoute;
  category = quizRoute ? selectedCategory : null;
  byId("home").hidden = quizRoute;
  byId("quiz-page").hidden = !quizRoute;
  if (quizRoute) {
    byId("current-mode").textContent = category ?? t("quiz.all_questions");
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
      warn(t("errors.storage_save"), error);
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
  byId("context-label").textContent = "";
  updateProgress();
  if (!current) {
    byId("category").textContent = t(reviewing ? "quiz.review_done_title" : "quiz.category_done_title");
    byId("question").textContent = t(reviewing ? "quiz.review_done" : "quiz.category_done");
    byId("question").focus();
    return;
  }
  byId("category").textContent = current.category;
  byId("question").textContent = current.question;
  const multiple = Array.isArray(current.answer);
  byId("choice-hint").hidden = !multiple;
  byId("submit").hidden = !multiple;
  const image = current.image ? quiz.images[current.image] : null;
  if (image) {
    byId("image-wrap").hidden = false;
    byId("image-credit").hidden = false;
    byId("question-image").alt = t("quiz.image_alt");
    byId("question-image").src = `./medias/${image.file}`;
    byId("image-credit").href = image.source;
    byId("image-credit").textContent = t("quiz.image_credit", image);
  }
  shuffled(current.choices).forEach((choice, index) => {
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

function feedbackHeading(correct, answers) {
  if (correct) return t("feedback.correct_prefix") + feedbackPhrases.correct();
  const phrase = answers.length > 1 ? feedbackPhrases.incorrectMultiple : feedbackPhrases.incorrect;
  return t("feedback.incorrect_prefix") + phrase({ answers: answers.join(t("feedback.answers_separator")) });
}

function sourceSection(source) {
  const section = document.createElement("section");
  const title = document.createElement("strong");
  title.textContent = source.title;
  const quote = document.createElement("blockquote");
  quote.textContent = source.excerpt;
  const links = [];
  if (source.url) {
    const link = document.createElement("a");
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = t("sources.link");
    links.push(link);
  }
  if (source.document) {
    const localLink = document.createElement("a");
    localLink.href = `./${source.document}`;
    localLink.textContent = t("sources.document");
    links.push(localLink);
  }
  const paragraph = document.createElement("p");
  links.forEach((link, index) => paragraph.append(...(index ? [" · ", link] : [link])));
  section.append(title, quote, paragraph);
  return section;
}

function submitAnswer(selected) {
  if (!current || submitted) return;
  submitted = true;
  const answers = Array.isArray(current.answer) ? current.answer : [current.answer];
  const correct = answersMatch(current.answer, selected);
  byId("card").classList.add("answered");
  for (const button of byId("choices").querySelectorAll(".choice")) {
    button.disabled = true;
    const choice = button.lastElementChild.textContent;
    if (answers.includes(choice)) button.classList.add("correct");
    else if (selected.includes(choice)) button.classList.add("incorrect");
  }
  const heading = document.createElement("strong");
  heading.textContent = feedbackHeading(correct, answers);
  heading.tabIndex = -1;
  const detail = document.createElement("p");
  detail.textContent = current.explanation;
  byId("context-label").textContent = current.context ?? "";
  const sources = current.sources ?? [];
  byId("source-evidence").replaceChildren(...sources.map(sourceSection));
  byId("feedback").append(heading, detail);
  if (sources.length) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "text-button";
    button.textContent = t("feedback.show_sources");
    button.setAttribute("aria-haspopup", "dialog");
    button.addEventListener("click", () => byId("sources-dialog").showModal());
    byId("feedback").append(button);
  }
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
  byId("image-error").textContent = t("quiz.image_error");
  console.error("Image indisponible :", byId("question-image").src);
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
  if (!quiz || !confirm(t("settings.reset_confirm"))) return;
  try {
    localStorage.removeItem(STORAGE_KEY);
    storageAvailable = true;
    byId("notice").hidden = true;
  } catch (error) {
    warn(t("errors.storage_reset"), error);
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
    byId("offline").textContent = t("offline.unsupported");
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
          byId("offline").textContent = t("offline.interrupted");
        }
      });
    }
    if (registration.installing) observe(registration.installing);
    registration.addEventListener("updatefound", () => {
      if (registration.installing) observe(registration.installing);
    });
    await navigator.serviceWorker.ready;
    byId("offline").textContent = t("offline.ready");
  } catch (error) {
    byId("offline").textContent = t("offline.unavailable");
    warn(t("errors.offline"), error);
  }
}

async function init() {
  try {
    const response = await fetch("./data.json");
    if (!response.ok) throw new Error(t("errors.data_status", { status: response.status }));
    quiz = await response.json();
    if (quiz.schema !== 2 || !Array.isArray(quiz.questions) || !quiz.questions.length) {
      throw new Error(t("errors.data_schema"));
    }
    for (const id of ["reset", "skip"]) byId(id).disabled = false;
    showRoute();
    await prepareOffline();
  } catch (error) {
    byId("overall-score").textContent = t("home.load_failed");
    warn(error.message, error);
  }
}
init();
