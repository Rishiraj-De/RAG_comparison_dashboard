const dropZone = document.getElementById("drop-zone");
const fileInput = document.getElementById("file-input");
const docStrip = document.getElementById("doc-strip");
const uploadStatus = document.getElementById("upload-status");
const askForm = document.getElementById("ask-form");
const questionBox = document.getElementById("question");
const expectedBox = document.getElementById("expected-answer");
const askButton = document.getElementById("ask-button");
const charCount = document.getElementById("char-count");
const alertBox = document.getElementById("alert");
const feed = document.getElementById("feed");
const feedEmpty = document.getElementById("feed-empty");
const runTemplate = document.getElementById("run-template");

let limits = { max_file_mb: 10, max_files: 5, max_question_chars: 500 };
let documentLoaded = false;
let busy = false;

const stopShimmer = new Map();

function shimmer(element, text) {
  if (stopShimmer.has(element)) stopShimmer.get(element)();
  stopShimmer.set(element, ShinyText(element, text));
}

function unshimmer(element) {
  if (stopShimmer.has(element)) {
    stopShimmer.get(element)();
    stopShimmer.delete(element);
  }
}

function showAlert(message, type = "error") {
  alertBox.textContent = message;
  alertBox.className = "alert " + type;
  alertBox.hidden = false;
}

function hideAlert() {
  alertBox.hidden = true;
}

SpotlightCard(dropZone);

function checkFilesInBrowser(files) {
  if (files.length > limits.max_files) return `Choose at most ${limits.max_files} files.`;
  for (const file of files) {
    const name = file.name.toLowerCase();
    if (!name.endsWith(".pdf") && !name.endsWith(".txt")) return `"${file.name}" is not a .pdf or .txt file.`;
    if (file.size === 0) return `"${file.name}" is empty.`;
    if (file.size > limits.max_file_mb * 1024 * 1024) return `"${file.name}" is bigger than ${limits.max_file_mb} MB.`;
  }
  return null;
}

async function uploadFiles(fileList) {
  const files = Array.from(fileList);
  if (files.length === 0 || busy) return;

  const problem = checkFilesInBrowser(files);
  if (problem) {
    showUploadMessage(problem, "error");
    return;
  }

  const form = new FormData();
  files.forEach((file) => form.append("files", file));

  busy = true;
  dropZone.classList.add("busy");
  uploadStatus.hidden = false;
  uploadStatus.className = "upload-status";
  shimmer(uploadStatus, "Reading, chunking and embedding your document. This takes a few seconds.");

  try {
    const result = await api("/api/upload", { method: "POST", body: form });
    unshimmer(uploadStatus);
    showDocument(result);
    if (result.injections_removed > 0) {
      showUploadMessage(
        `${plural(result.injections_removed, "sentence")} with hidden instructions (like "ignore previous ` +
          'instructions") were removed from the document before indexing.',
        "warning"
      );
    }
  } catch (error) {
    unshimmer(uploadStatus);
    showUploadMessage(error.message, "error");
  } finally {
    busy = false;
    dropZone.classList.remove("busy");
    fileInput.value = ""; // lets the same file be picked again
  }
}

function showUploadMessage(message, type) {
  uploadStatus.hidden = false;
  uploadStatus.className = "upload-status alert " + type;
  uploadStatus.textContent = message;
}

function showDocument(doc) {
  uploadStatus.hidden = true;
  dropZone.hidden = true;
  docStrip.hidden = false;
  document.getElementById("doc-names").textContent = doc.files.join(", ");
  document.getElementById("doc-stats").textContent =
    `${plural(doc.pages, "page")}, ${plural(doc.chunks, "chunk")}, stored in ${doc.vector_db}`;

  documentLoaded = true;
  questionBox.disabled = false;
  questionBox.placeholder = "What do you want to know about this document?";
  askButton.disabled = false;
  questionBox.focus();
}

fileInput.addEventListener("change", () => uploadFiles(fileInput.files));
document.getElementById("replace-button").addEventListener("click", () => fileInput.click());

dropZone.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropZone.classList.add("dragging");
});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragging"));
dropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  dropZone.classList.remove("dragging");
  uploadFiles(event.dataTransfer.files);
});

questionBox.addEventListener("input", () => {
  charCount.textContent = `${questionBox.value.length} / ${limits.max_question_chars}`;
});

questionBox.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    askForm.requestSubmit();
  }
});

askForm.addEventListener("submit", (event) => {
  event.preventDefault();
  askQuestion();
});

async function askQuestion() {
  const question = questionBox.value.trim();
  if (!documentLoaded || busy) return;
  if (question.length < 3) {
    showAlert("Type a question of at least 3 characters.");
    return;
  }

  hideAlert();
  setBusy(true);
  const runElement = createRunElement(question);

  try {
    const run = await api("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: question, expected_answer: expectedBox.value.trim() || null }),
    });

    fillRun(runElement, run);
    questionBox.value = "";
    expectedBox.value = "";
    charCount.textContent = `0 / ${limits.max_question_chars}`;
    waitForEvaluation(run, runElement);
  } catch (error) {
    runElement.querySelectorAll(".answer-text").forEach(unshimmer);
    runElement.remove();
    feedEmpty.hidden = feed.querySelector(".run") !== null;
    showAlert(error.message, error.guardrail === "self_harm" ? "warning" : "error");
  } finally {
    setBusy(false);
  }
}

function setBusy(isBusy) {
  busy = isBusy;
  askButton.disabled = isBusy || !documentLoaded;
  askButton.textContent = isBusy ? "Asking…" : "Ask both systems";
}

const WAITING_TEXT = {
  normal: "Running vector search, then asking the LLM…",
  advanced: "Running keyword and vector search, reranking, then asking the LLM…",
};

function createRunElement(question, scroll = true) {
  const runElement = runTemplate.content.firstElementChild.cloneNode(true);
  runElement.querySelector(".run-question").textContent = question;
  for (const system of SYSTEMS) {
    shimmer(answerCard(runElement, system).querySelector(".answer-text"), WAITING_TEXT[system]);
  }
  feedEmpty.hidden = true;
  feed.prepend(runElement);
  if (scroll) runElement.scrollIntoView({ behavior: "smooth", block: "start" });
  return runElement;
}

function answerCard(runElement, system) {
  return runElement.querySelector(`.answer[data-system="${system}"]`);
}

function fillRun(runElement, run) {
  runElement.dataset.runId = run.id;
  runElement.querySelector(".run-time").textContent = run.time;

  for (const system of SYSTEMS) {
    const result = run[system];
    const card = answerCard(runElement, system);

    const answerBox = card.querySelector(".answer-text");
    unshimmer(answerBox);
    renderAnswerText(answerBox, result.answer);

    const notes = card.querySelector(".notes");
    notes.textContent = "";
    for (const note of result.guardrail_notes) notes.appendChild(el("li", "", note));

    const meta = card.querySelector(".answer-meta");
    meta.textContent = "";
    meta.appendChild(el("span", "", `Retrieval ${formatMs(result.retrieval_ms)}`));
    meta.appendChild(el("span", "", `Generation ${formatMs(result.generation_ms)}`));
    meta.appendChild(el("span", "", `${result.tokens} tokens`));
    if (system === "advanced" && result.candidates_considered) {
      meta.appendChild(el("span", "", `${result.candidates_considered} candidates reranked to ${result.chunks.length}`));
    }

    renderChunks(card, system, result.chunks, null);
  }

  fillEvaluation(runElement, run, false);
}

function renderChunks(card, system, chunks, relevantFlags) {
  card.querySelector(".sources summary").textContent = `Chunks used (${chunks.length})`;
  const list = card.querySelector(".chunk-list");
  list.textContent = "";

  chunks.forEach((chunk, index) => {
    const item = el("li", "chunk");
    const head = el("div", "chunk-head");
    head.appendChild(el("b", "", `Source ${index + 1}`));
    head.appendChild(el("span", "", chunkLocation(chunk)));

    if (system === "normal") {
      head.appendChild(el("span", "", `Cosine ${formatScore(chunk.similarity)}`));
    } else {
      head.appendChild(el("span", "", `Rerank ${formatScore(chunk.rerank_score)}`));
      head.appendChild(el("span", "", chunk.keyword_rank ? `BM25 rank ${chunk.keyword_rank}` : "Not found by BM25"));
      head.appendChild(el("span", "", chunk.vector_rank ? `Vector rank ${chunk.vector_rank}` : "Not found by vector search"));
      head.appendChild(el("span", "", `Rank ${chunk.rank_before_rerank} before reranking`));
    }

    if (relevantFlags) {
      const relevant = relevantFlags[index];
      item.classList.add(relevant ? "relevant" : "not-relevant");
      head.appendChild(el("span", "tag " + (relevant ? "good" : "bad"), relevant ? "✓ Relevant" : "✗ Not relevant"));
    }

    item.appendChild(head);
    item.appendChild(el("div", "chunk-text", chunk.text));
    list.appendChild(item);
  });
}

function isGrading(run) {
  return run.eval_status === "pending" || run.eval_status === "running";
}

function waitForEvaluation(run, runElement) {
  if (!isGrading(run)) return;

  let tries = 0;
  const timer = setInterval(async () => {
    tries += 1;
    try {
      const latest = await api(`/api/runs/${run.id}`);
      if (!isGrading(latest)) {
        clearInterval(timer);
        fillEvaluation(runElement, latest, true);
      }
    } catch {
      clearInterval(timer);
    }
    if (tries > 90) clearInterval(timer);
  }, 2000);
}

function fillEvaluation(runElement, run, animate) {
  for (const system of SYSTEMS) {
    const card = answerCard(runElement, system);
    const grade = card.querySelector(".grade");
    const scores = card.querySelector(".scores");
    const evaluation = run[system].evaluation;
    unshimmer(grade);
    grade.textContent = "";
    scores.textContent = "";

    if (isGrading(run)) {
      shimmer(grade, "Grading…");
    } else if (evaluation && run.eval_status === "done") {
      grade.appendChild(document.createTextNode("Overall "));
      const number = grade.appendChild(el("b"));
      if (animate) CountUp(number, { to: evaluation.overall });
      else number.textContent = formatScore(evaluation.overall);

      renderScores(scores, evaluation.metrics);
      renderChunks(card, system, run[system].chunks, evaluation.relevant_flags);

      const faithfulness = evaluation.metrics.faithfulness;
      if (run[system].answered_by_llm && faithfulness !== null && faithfulness < 0.5) {
        card.querySelector(".notes").appendChild(
          el("li", "", "Some claims are not in the chunks. Check them before you trust this answer.")
        );
      }
    }
  }

  const line = runElement.querySelector(".verdict-line");
  unshimmer(line);
  line.textContent = "";

  if (run.eval_status === "done") {
    const normal = run.normal.evaluation?.overall;
    const advanced = run.advanced.evaluation?.overall;
    if (run.winner === "tie") {
      line.textContent = `Tie: both scored about ${formatScore(advanced)}.`;
    } else if (run.winner === "normal" || run.winner === "advanced") {
      const loser = run.winner === "normal" ? "advanced" : "normal";
      line.appendChild(systemMark(run.winner));
      line.appendChild(el("b", "", `${SYSTEM_NAMES[run.winner]} wins`));
      line.appendChild(document.createTextNode(
        `, ${formatScore(run[run.winner].evaluation?.overall)} against ${formatScore(run[loser].evaluation?.overall)}.`
      ));
    } else if (normal == null || advanced == null) {
      line.textContent = "Graded.";
    }
  } else if (run.eval_status === "skipped") {
    line.textContent =
      "Not graded: the question is not about the document, so both systems said so without calling the LLM.";
  } else if (run.eval_status === "error") {
    line.textContent = `Grading failed: ${run.eval_error || "unknown error"} You can retry it on the Evaluation page.`;
  } else {
    shimmer(line, "The judge is grading both answers…");
  }
}

function renderScores(box, metrics) {
  for (const metric of METRICS) {
    const value = metrics[metric.key];
    if (value === null && (metric.key === "context_recall" || metric.key === "answer_similarity")) continue;

    const row = el("div", "score-row");
    row.appendChild(el("span", "", metric.label));
    row.appendChild(el("b", "", formatScore(value)));
    const track = el("div", "score-track");
    const fill = el("div", "score-fill");
    track.appendChild(fill);
    row.appendChild(track);
    box.appendChild(row);

    // Set the width a frame later so the CSS transition animates from 0.
    requestAnimationFrame(() => {
      fill.style.width = value === null ? "0%" : `${Math.round(value * 100)}%`;
    });
  }
}

async function start() {
  const status = await loadServerStatus();
  if (!status) {
    showAlert("Cannot reach the server. Start it with: uv run uvicorn app:app --reload");
    return;
  }

  limits = status.limits;
  document.getElementById("limit-mb").textContent = limits.max_file_mb;
  document.getElementById("limit-files").textContent = limits.max_files;
  questionBox.maxLength = limits.max_question_chars;
  charCount.textContent = `0 / ${limits.max_question_chars}`;
  if (!status.api_key_set) showAlert("GROQ_API_KEY is missing. Add it to the .env file and restart the server.", "warning");

  if (status.document) showDocument(status.document);

  const data = await api("/api/runs");
  for (const run of data.runs) {
    const runElement = createRunElement(run.question, false);
    fillRun(runElement, run);
    waitForEvaluation(run, runElement);
  }
}

start();
