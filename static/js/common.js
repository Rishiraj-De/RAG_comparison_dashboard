const METRICS = [
  { key: "faithfulness", label: "Faithfulness" },
  { key: "answer_relevancy", label: "Answer relevancy" },
  { key: "context_relevance", label: "Context relevance" },
  { key: "context_precision", label: "Context precision" },
  { key: "context_recall", label: "Context recall" },
  { key: "answer_similarity", label: "Answer similarity" },
];

const SYSTEMS = ["normal", "advanced"];
const SYSTEM_NAMES = { normal: "Normal RAG", advanced: "Advanced RAG" };

// Always textContent, never innerHTML: answers and chunks are untrusted text.
function el(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = text;
  return element;
}

async function api(path, options = {}) {
  const response = await fetch(path, options);

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    let message = data && data.detail;
    if (typeof message !== "string") message = `Request failed (error ${response.status}).`;
    const error = new Error(message);
    error.guardrail = data && data.guardrail;
    throw error;
  }
  return data;
}

function formatScore(value) {
  return value === null || value === undefined ? "N/A" : Number(value).toFixed(2);
}

function formatMs(ms) {
  return ms >= 1000 ? (ms / 1000).toFixed(1) + " s" : Math.round(ms) + " ms";
}

function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

function average(values) {
  const numbers = values.filter((v) => v !== null && v !== undefined);
  if (numbers.length === 0) return null;
  return numbers.reduce((sum, v) => sum + v, 0) / numbers.length;
}

function isWholeNumber(text) {
  return text.length > 0 && [...text].every((ch) => ch >= "0" && ch <= "9");
}

function renderAnswerText(box, answer) {
  box.textContent = "";

  const pieces = answer.split("**");
  pieces.forEach((piece, index) => {
    const betweenStars = index % 2 === 1;
    const hasClosingStars = index < pieces.length - 1;

    if (betweenStars && hasClosingStars) {
      const bold = el("strong");
      addTextWithCitations(bold, piece);
      box.appendChild(bold);
    } else {
      addTextWithCitations(box, (betweenStars ? "**" : "") + piece);
    }
  });
}

function addTextWithCitations(parent, text) {
  const parts = text.split("[Source ");
  parent.appendChild(document.createTextNode(parts[0]));

  for (const part of parts.slice(1)) {
    const end = part.indexOf("]");
    const number = part.slice(0, end);

    if (end > 0 && isWholeNumber(number)) {
      const tag = el("button", "cite", number);
      tag.type = "button";
      tag.dataset.source = number;
      tag.title = `Show source ${number}`;
      tag.setAttribute("aria-label", `Source ${number}`);
      parent.appendChild(tag);
      parent.appendChild(document.createTextNode(part.slice(end + 1)));
    } else {
      parent.appendChild(document.createTextNode("[Source " + part));
    }
  }
}

document.addEventListener("click", (event) => {
  const tag = event.target.closest(".cite");
  if (!tag) return;

  const answer = tag.closest("[data-system]");
  const chunk = answer && answer.querySelectorAll(".chunk")[Number(tag.dataset.source) - 1];
  if (!chunk) return;

  const details = chunk.closest("details");
  if (details) details.open = true;
  chunk.scrollIntoView({ behavior: "smooth", block: "center" });
  chunk.classList.add("flash");
  setTimeout(() => chunk.classList.remove("flash"), 1600);
});

function chunkLocation(chunk) {
  return chunk.page ? `${chunk.source}, page ${chunk.page}` : chunk.source;
}

function systemMark(system) {
  const mark = el("i", "system-mark");
  mark.dataset.system = system;
  return mark;
}

function winnerElement(winner) {
  const box = el("span", "win");
  if (winner === "normal" || winner === "advanced") {
    box.appendChild(systemMark(winner));
    box.appendChild(document.createTextNode(SYSTEM_NAMES[winner]));
  } else if (winner === "tie") {
    box.textContent = "Tie";
  } else {
    box.textContent = "—";
  }
  return box;
}

async function loadServerStatus() {
  const box = document.getElementById("server-status");
  box.textContent = "";
  try {
    const status = await api("/api/status");
    if (status.api_key_set) {
      box.appendChild(el("span", "", `LLM ${status.models.llm}`));
      box.appendChild(el("span", "", `Judge ${status.models.judge}`));
      box.className = "server-status";
    } else {
      box.textContent = "GROQ_API_KEY is missing in .env";
      box.className = "server-status bad";
    }
    return status;
  } catch {
    box.textContent = "Server offline";
    box.className = "server-status bad";
    return null;
  }
}
