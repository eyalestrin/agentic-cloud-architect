"use strict";
const $ = id => document.getElementById(id);
let threadId, importedClarifications = {};
const showError = error => { $("error").textContent = String(error); };
const api = async (url, body) => {
  const response = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (!response.ok) throw new Error((await response.json()).detail || response.statusText);
  return response.json();
};
const element = (tag, text, className = "") => {
  const el = document.createElement(tag); el.textContent = text; el.className = className; return el;
};

async function loadModels() {
  const response = await fetch("/api/models");
  if (!response.ok) throw new Error((await response.json()).detail || response.statusText);
  const data = await response.json();
  if (data.source !== "vscode") throw new Error("Open Cloud Architect inside VS Code.");
  if (data.models.length < 2) throw new Error("VS Code must make at least two models available. Check access and reopen the extension.");
  for (const id of ["research-model", "review-model"]) {
    const select = $(id);
    for (const model of data.models) {
      const option = element("option", `${model.name} (${model.key})`);
      option.value = model.key;
      select.append(option);
    }
  }
  $("review-model").selectedIndex = 1;
  $("model-selection").classList.remove("hidden");
  $("start-assessment").disabled = false;
}
if (window.architectWebview) loadModels().catch(showError);
else showError("Open Cloud Architect inside VS Code using 'Cloud Architect: Open with VS Code Models'.");

$("import").addEventListener("change", async event => {
  try {
    const data = JSON.parse(await event.target.files[0].text());
    for (const [key, value] of Object.entries(data)) {
      const field = $("intake").elements.namedItem(key);
      if (field && field.type !== "file") field.value = Array.isArray(value) ? value.join(", ") : value;
    }
    importedClarifications = data.clarifications || {};
  } catch (error) { showError(error); }
});

$("intake").addEventListener("submit", async event => {
  event.preventDefault();
  $("error").textContent = "";
  const form = new FormData(event.target);
  const data = Object.fromEntries(form);
  for (const field of ["target_regions", "compliance_frameworks"])
    data[field] = data[field].split(",").map(s => s.trim()).filter(Boolean);
  data.clarifications = importedClarifications;
  try {
    ({thread_id: threadId} = await api("/api/sessions", data));
    $("steps").replaceChildren(); $("results").classList.add("hidden"); $("gate").classList.add("hidden");
    $("progress").classList.remove("hidden");
    stream();
  } catch (error) { showError(error); }
});

function stream() {
  const source = new EventSource(`/api/sessions/${threadId}/stream`);
  source.addEventListener("status", event => {
    $("steps").append(element("li", JSON.parse(event.data).step.replaceAll("_", " ")));
  });
  source.addEventListener("clarification_required", event => {
    source.close(); renderClarifications(JSON.parse(event.data));
  });
  source.addEventListener("provider_confirmation", event => {
    source.close(); renderProvider(JSON.parse(event.data));
  });
  source.addEventListener("result", event => {
    source.close(); renderResult(JSON.parse(event.data));
  });
  source.addEventListener("error", event => {
    source.close();
    showError(event.data ? JSON.parse(event.data).message : "Stream disconnected. Check the server logs.");
  });
}

function makeGate(title) {
  const gate = $("gate"); gate.replaceChildren(element("h2", title, "font-bold text-xl"));
  gate.classList.remove("hidden"); return gate;
}

function renderClarifications(data) {
  const gate = makeGate("Clarify your requirements");
  const form = document.createElement("form"); form.className = "space-y-3";
  for (const question of data.questions) {
    const label = element("label", question.question, "block");
    const input = document.createElement("input"); input.name = question.id; input.required = true;
    input.placeholder = question.placeholder; input.className = "block w-full bg-slate-800 rounded p-2 mt-1";
    label.append(input); form.append(label);
  }
  form.append(element("button", "Submit answers and continue", "bg-cyan-600 rounded px-4 py-2"));
  form.onsubmit = async event => {
    event.preventDefault();
    try {
      await api(`/api/sessions/${threadId}/clarify`, {thread_id: threadId, answers: Object.fromEntries(new FormData(form))});
      gate.classList.add("hidden"); stream();
    } catch (error) { showError(error); }
  };
  gate.append(form);
}

function scoreTable(matrix) {
  const table = document.createElement("table"); table.className = "w-full text-left text-sm";
  const header = document.createElement("tr");
  for (const title of ["Pillar", "Weight", "AWS", "Azure", "GCP", "Justification"]) header.append(element("th", title, "p-2"));
  table.append(header);
  for (const row of matrix) {
    const tr = document.createElement("tr");
    for (const key of ["pillar", "weight", "aws", "azure", "gcp", "justification"]) tr.append(element("td", String(row[key]), "p-2 border-t border-slate-700"));
    table.append(tr);
  }
  const container = document.createElement("div"); container.className = "overflow-auto";
  container.append(table); return container;
}

function frameworkTable(assessments) {
  const table = document.createElement("table"); table.className = "w-full text-left text-sm";
  const header = document.createElement("tr");
  for (const title of ["Framework", "AWS", "Azure", "GCP"]) header.append(element("th", title, "p-2"));
  table.append(header);
  for (const assessment of assessments) {
    const row = document.createElement("tr");
    row.append(element("th", assessment.framework, "p-2"));
    for (const provider of ["aws", "azure", "gcp"]) {
      const score = assessment[provider];
      row.append(element("td", `${score.score === null ? "Insufficient evidence" : `${score.score}/5`} — ${score.justification}`, "p-2 border-t border-slate-700"));
    }
    table.append(row);
  }
  const container = document.createElement("div"); container.className = "overflow-auto";
  container.append(table); return container;
}

function readable(value) {
  if (value === null || value === undefined) return element("span", "Not available");
  if (typeof value !== "object") return element("span", String(value), "whitespace-pre-wrap break-words");
  const list = document.createElement("ul"); list.className = "ml-4 list-disc space-y-1";
  const entries = Array.isArray(value) ? value.map(item => ["", item]) : Object.entries(value);
  if (!entries.length) return element("span", "None reported");
  for (const [key, item] of entries) {
    const li = document.createElement("li");
    if (key) li.append(element("strong", `${key.replaceAll("_", " ")}: `, "capitalize"));
    li.append(readable(item)); list.append(li);
  }
  return list;
}

function disclosure(title, value) {
  const details = document.createElement("details"); details.className = "mt-3";
  details.append(element("summary", title, "font-semibold cursor-pointer"), readable(value));
  return details;
}

function comparisonContent(container, data) {
  const recommended = data.recommended.join(", ");
  container.append(element("p", `Recommendation: ${recommended}${data.recommended.length > 1 ? " (tied)" : ""}`, "font-bold text-lg"));
  container.append(element("p", `Weighted scores (out of 5): ${Object.entries(data.totals).map(([provider, score]) => `${provider}: ${score}`).join(" · ")}`));
  container.append(element("p", "Normalized pillar scores are estimates from 1 to 5; weights apply equally to all providers and determine the recommendation.", "text-sm text-slate-400"));
  container.append(scoreTable(data.evaluation.matrix));
  container.append(element("h3", "Provider grades against each well-architected framework", "font-semibold mt-3"));
  container.append(element("p", "These supplemental grades use each framework's guidance and are not added to the weighted score.", "text-sm text-slate-400"));
  container.append(frameworkTable(data.evaluation.framework_assessments));
  container.append(element("h3", "Recommendation rationale", "font-semibold mt-3"), readable(data.evaluation.rationale));
  container.append(element("h3", "Trade-offs", "font-semibold mt-3"), readable(data.evaluation.tradeoffs));
  container.append(element("h3", "Independent challenge", "font-semibold mt-3"), readable(data.comparison_review));
  container.append(disclosure("Assumptions and sources", {assumptions: data.evaluation.assumptions, sources: data.evaluation.sources, reference_status: data.reference_status}));
  container.append(disclosure("Provider evidence and limitations", data.provider_evidence));
  container.append(disclosure("Initial comparison before challenge", data.initial_evaluation));
}

function renderProvider(data) {
  const gate = makeGate("Cloud provider comparison");
  gate.append(element("p", `Research: ${data.research_model} · Independent review: ${data.review_model}`, "text-slate-400"));
  comparisonContent(gate, data);
  const form = document.createElement("form"); form.className = "space-y-3 mt-4";
  const override = document.createElement("details");
  override.append(element("summary", "Choose another provider (optional)", "cursor-pointer"));
  const label = element("label", "Provider", "block mt-2");
  const select = document.createElement("select"); select.name = "provider"; select.className = "block bg-slate-800 rounded p-2";
  for (const provider of ["AWS", "Azure", "GCP"]) {
    const option = element("option", provider); option.value = provider;
    if (provider === data.recommended[0]) option.selected = true;
    select.append(option);
  }
  const reason = document.createElement("input"); reason.name = "reason";
  reason.placeholder = "Reason required when overriding the recommended provider";
  reason.className = "block w-full bg-slate-800 rounded p-2";
  const button = element("button", "Continue with recommendation", "bg-cyan-600 rounded px-4 py-2");
  const updateChoice = () => {
    const isOverride = !data.recommended.includes(select.value);
    reason.required = isOverride;
    button.textContent = isOverride ? `Continue with ${select.value}` : "Continue with recommendation";
  };
  select.addEventListener("change", updateChoice);
  label.append(select); override.append(label, reason);
  form.append(override, button);
  form.onsubmit = async event => {
    event.preventDefault();
    try {
      await api(`/api/sessions/${threadId}/provider`, Object.fromEntries(new FormData(form)));
      gate.classList.add("hidden"); stream();
    } catch (error) { showError(error); }
  };
  gate.append(form);
}

async function artifactUrl(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error((await response.json()).detail || response.statusText);
  return URL.createObjectURL(await response.blob());
}

async function renderResult(data) {
  $("results").classList.remove("hidden");
  $("models").textContent = `Research: ${data.research_model} · Independent review: ${data.review_model}`;
  const comparison = $("comparison");
  comparison.replaceChildren(element("h3", `Selected provider: ${data.recommended_provider}`, "font-bold mb-3"));
  const maxScore = Math.max(...Object.values(data.totals));
  comparisonContent(comparison, {...data, recommended: Object.keys(data.totals).filter(provider => data.totals[provider] === maxScore)});
  const details = $("details"); details.replaceChildren();
  if (data.diagram_warnings.length) details.append(element("h4", "Diagram icon substitutions", "font-semibold text-amber-300"), readable(data.diagram_warnings));
  details.append(disclosure("Architecture design", data.design), disclosure("Pricing evidence", data.costs), disclosure("Architecture review", data.review));
  await Promise.all([
    (async () => {
      try {
        const report = element("a", "Download analysis PDF", "text-cyan-400 underline inline-block mt-3");
        report.href = await artifactUrl(data.analysis_pdf_url);
        report.download = "analysis.pdf";
        comparison.append(report);
      } catch (error) { showError(error); }
    })(),
    (async () => {
      try {
        const url = await artifactUrl(data.diagram_url);
        $("diagram").onerror = () => showError("Unable to display the architecture diagram.");
        $("diagram").src = url; $("download").href = url;
      } catch (error) { showError(error); }
    })()
  ]);
}

$("terraform").onclick = async () => {
  try {
    $("terraform").disabled = true;
    const data = await api(`/api/sessions/${threadId}/terraform`, {});
    const result = $("terraform-result"); result.replaceChildren(element("p", data.status, "text-amber-300"));
    const link = element("a", "Download Terraform ZIP", "text-cyan-400 underline");
    link.href = await artifactUrl(data.terraform_zip_url); link.download = "terraform.zip"; result.append(link);
    for (const [name, content] of Object.entries(data.files)) {
      result.append(element("h4", name, "font-semibold mt-3"), element("pre", content, "bg-slate-800 whitespace-pre-wrap break-words p-3"));
    }
  } catch (error) { showError(error); } finally { $("terraform").disabled = false; }
};
