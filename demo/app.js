"use strict";
const $ = id => document.getElementById(id);
const text = (id, value) => { $(id).textContent = value; };
const elem = (tag, value, className) => {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
};
const percent = value => value == null ? "N/A" : (100 * value).toFixed(2).replace(/\.00$/, "").replace(/(\.\d)0$/, "$1") + "%";
const decimal = value => value == null ? "N/A" : value.toFixed(4);
const milliseconds = value => value == null ? "N/A" : value.toFixed(2) + " ms";
let data;

function source(span, button) {
  const page = data.pages[span.document]?.[span.page - 1];
  const characters = Array.from(page ?? "");
  const marked = characters.slice(span.start_offset, span.end_offset).join("");
  const quote = span.quote ?? span.text;
  if (!page || marked !== quote) {
    text("source-preview", "The recorded passage could not be verified against this page.");
    return;
  }
  document.querySelectorAll("#citations button,#evidence button").forEach(node => node.setAttribute("aria-pressed", "false"));
  if (button) button.setAttribute("aria-pressed", "true");
  text("source-name", span.document + ".txt");
  text("page-number", "Page " + span.page);
  text("offsets", "Verified source interval: characters " + span.start_offset + "–" + span.end_offset + " (end exclusive)");
  const mark = elem("mark", marked);
  $("source-preview").replaceChildren(
    document.createTextNode(characters.slice(0, span.start_offset).join("")),
    mark,
    document.createTextNode(characters.slice(span.end_offset).join(""))
  );
  $("source-preview").scrollTop = Math.max(0, mark.offsetTop - $("source-preview").offsetTop - 16);
}

function render() {
  const question = data.questions.find(q => q.id === $("question").value);
  const config = data.configs[Number(document.querySelector('input[name="config"]:checked').value)];
  const result = data.results[question.id][config];
  text("question-text", question.question);
  text("answer", result.answer);
  const state = result.abstained ? "Abstained" : "Response returned";
  text("answer-status", state);
  $("abstention").hidden = !result.abstained;
  text("abstention", result.abstained ? "Recorded reason: " + (result.reason ?? "insufficient evidence").replaceAll("_", " ") : "");
  text("expected", question.expected_answer ?? "Unanswerable — no annotated source supports this question.");
  text("match", question.answerable ? (result.grounded ? "Grounded key match: yes" : "Grounded key match: no") : (result.abstained ? "Correctly abstained" : "Did not abstain"));
  text("retrieval-time", milliseconds(result.retrieval_ms));
  text("chat-time", milliseconds(result.chat_ms));
  text("source-name", "No source selected");
  text("page-number", "Select evidence");
  text("source-preview", "Choose a citation or retrieved passage to inspect the exact source text.");
  text("offsets", "");
  const citations = $("citations");
  citations.replaceChildren();
  for (const cite of result.citations) {
    const button = elem("button", "[" + cite.number + "] " + cite.document + " · p." + cite.page, "citation");
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => source(cite, button));
    citations.append(button);
  }
  text("retrieved-count", result.retrieved.length + " passages");
  const evidence = $("evidence");
  evidence.replaceChildren();
  for (const [index, span] of result.retrieved.entries()) {
    const button = elem("button", undefined, "passage");
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    const title = elem("strong", "#" + (index + 1) + " · " + span.document + " · p." + span.page);
    const excerpt = elem("span", span.text, "excerpt");
    const scores = [];
    if (span.similarity != null) scores.push("Cosine " + decimal(span.similarity));
    if (span.keyword_score != null) scores.push("FTS " + decimal(span.keyword_score));
    if (span.rrf_score != null) scores.push("RRF " + decimal(span.rrf_score));
    if (span.rerank_score != null) scores.push("Rerank " + decimal(span.rerank_score));
    button.append(title, excerpt, elem("span", scores.join(" · "), "details"));
    button.addEventListener("click", () => source(span, button));
    evidence.append(button);
  }
  if (result.citations.length) source(result.citations[0], citations.firstElementChild);
  else if (result.retrieved.length) source(result.retrieved[0], evidence.firstElementChild);
}

function renderMetrics() {
  const [baseline, hybrid] = data.configs.map(config => data.metrics[config]);
  text("hero-mrr", decimal(hybrid.mrr_at_5));
  text("question-count", data.questions.length);
  text("config-count", data.dev_configurations);
  text("pair-count", data.dev_count * data.dev_configurations + data.questions.length * data.configs.length);
  const cards = [
    ["MRR@5", (100 * (hybrid.mrr_at_5 / baseline.mrr_at_5 - 1)).toFixed(0) + "% relative", decimal(baseline.mrr_at_5) + " → " + decimal(hybrid.mrr_at_5)],
    ["Recall@5", percent(hybrid.recall_at_5), "Unchanged from baseline"],
    ["Retrieval p50", milliseconds(hybrid.retrieval_p50_ms), "Baseline: " + milliseconds(baseline.retrieval_p50_ms) + " (lower is better)"],
  ];
  for (const [label, value, description] of cards) {
    const card = elem("div", undefined, "metric-card");
    card.append(elem("span", label), elem("strong", value), elem("p", description));
    $("metrics").append(card);
  }
  const fields = [
    ["Hit@5", "hit_at_5", percent], ["Recall@5", "recall_at_5", percent],
    ["Precision@5", "precision_at_5", percent], ["MRR@5", "mrr_at_5", decimal],
    ["Answer key match", "answer_key_match", percent], ["Grounded key match", "grounded_key_match", percent],
    ["Citation gold precision", "citation_gold_precision", percent], ["Citation gold recall", "citation_gold_recall", percent],
    ["Citation provenance", "citation_provenance", percent], ["Negative abstention", "negative_abstention", percent],
    ["False abstention (answerable)", "positive_false_abstention", percent],
    ["Retrieval P50", "retrieval_p50_ms", milliseconds], ["Retrieval P95", "retrieval_p95_ms", milliseconds],
    ["Chat P50", "chat_p50_ms", milliseconds], ["Chat P95", "chat_p95_ms", milliseconds],
  ];
  for (const [name, key, format] of fields) {
    const row = elem("tr");
    const heading = elem("th", name);
    heading.scope = "row";
    row.append(heading, elem("td", format(baseline[key])), elem("td", format(hybrid[key])));
    $("metric-rows").append(row);
  }
  $("provenance").textContent = "Benchmark commit " + data.commit.slice(0, 7);
  $("provenance").href = "https://github.com/pranavsngh36/documind-ai/commit/" + data.commit;
}

async function init() {
  try {
    const response = await fetch("data.json", {credentials: "omit"});
    if (!response.ok) throw new Error("data unavailable");
    data = await response.json();
    if (data.questions.length !== 20 || data.configs.length !== 2) throw new Error("invalid recording");
    for (const q of data.questions) {
      const option = elem("option", q.question);
      option.value = q.id;
      $("question").append(option);
    }
    $("question").addEventListener("change", render);
    document.querySelectorAll('input[name="config"]').forEach(control => control.addEventListener("change", render));
    renderMetrics();
    render();
    $("load-status").hidden = true;
    $("interactive").hidden = false;
  } catch {
    text("load-status", "Verified benchmark data could not be loaded. See the source repository for the recorded report.");
  }
}
void init();
