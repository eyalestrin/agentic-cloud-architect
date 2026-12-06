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

function renderProvider(data) {
  const gate = makeGate("Review comparison and confirm provider");
  gate.append(element("pre", JSON.stringify({research_model: data.research_model, review_model: data.review_model, totals: data.totals, recommended: data.recommended, evaluation: data.evaluation, comparison_review: data.comparison_review, reference_status: data.reference_status, provider_evidence: data.provider_evidence}, null, 2), "whitespace-pre-wrap break-words text-sm"));
  const form = document.createElement("form"); form.className = "space-y-3 mt-4";
  const select = document.createElement("select"); select.name = "provider"; select.className = "block bg-slate-800 rounded p-2";
  for (const provider of ["AWS", "Azure", "GCP"]) {
    const option = element("option", provider); option.value = provider;
    if (provider === data.recommended[0]) option.selected = true;
    select.append(option);
  }
  const reason = document.createElement("input"); reason.name = "reason";
  reason.placeholder = "Reason required when overriding the recommended provider";
  reason.className = "block w-full bg-slate-800 rounded p-2";
  form.append(select, reason, element("button", "Confirm provider", "bg-cyan-600 rounded px-4 py-2"));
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
  const table = document.createElement("table"); table.className = "w-full text-left";
  const header = document.createElement("tr");
  for (const title of ["Pillar", "Weight", "AWS", "Azure", "GCP", "Justification"]) header.append(element("th", title, "p-2"));
  table.append(header);
  for (const row of data.waf_matrix) {
    const tr = document.createElement("tr");
    for (const key of ["pillar", "weight", "aws", "azure", "gcp", "justification"]) tr.append(element("td", String(row[key]), "p-2 border-t border-slate-700"));
    table.append(tr);
  }
  $("comparison").replaceChildren(element("h3", `Selected: ${data.recommended_provider} | Weighted scores: ${JSON.stringify(data.totals)}`, "font-bold mb-3"), table);
  $("details").textContent = JSON.stringify({evaluation: data.evaluation, comparison_review: data.comparison_review, reference_status: data.reference_status, provider_evidence: data.provider_evidence, design: data.design, pricing: data.costs, review: data.review}, null, 2);
  try {
    const url = await artifactUrl(data.diagram_url);
    $("diagram").src = url; $("download").href = url;
  } catch (error) { showError(error); }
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
