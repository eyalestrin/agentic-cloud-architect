"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const Module = require("node:module");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");

const vscodeMock = {
  LanguageModelChatMessage: { User: content => ({ content }) },
  CancellationTokenSource: class { constructor() { this.token = {}; } cancel() {} dispose() {} },
  workspace: { getConfiguration: () => ({ get: () => "python3" }) }
};
const originalLoad = Module._load;
Module._load = function (name, ...args) {
  if (name === "vscode") return vscodeMock;
  return originalLoad.call(this, name, ...args);
};
const { createBridge, getPythonLaunch, startPython, open } = require("./extension");
Module._load = originalLoad;

test("Python launch uses the Windows launcher by default and respects interpreter overrides", () => {
  assert.deepEqual(getPythonLaunch("python3", "win32"), { executable: "py", args: ["-3"] });
  assert.deepEqual(getPythonLaunch("python", "win32"), { executable: "py", args: ["-3"] });
  assert.deepEqual(getPythonLaunch("Python.EXE", "win32"), { executable: "py", args: ["-3"] });
  assert.deepEqual(getPythonLaunch("python3.exe", "win32"), { executable: "py", args: ["-3"] });
  assert.deepEqual(getPythonLaunch("python3", "linux"), { executable: "python3", args: [] });
  assert.deepEqual(getPythonLaunch("C:\\Python312\\python.exe", "win32"),
    { executable: "C:\\Python312\\python.exe", args: [] });
});

test("open command is contributed and activates the extension", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, "package.json"), "utf8"));
  assert.ok(manifest.activationEvents.includes("onCommand:cloudArchitect.open"));
  assert.ok(manifest.contributes.commands.some(command =>
    command.command === "cloudArchitect.open" &&
    command.title === "Cloud Architect: Open with VS Code Models"));
});

test("model bridge authenticates, selects the requested model and reports errors", async () => {
  const calls = [];
  const model = {
    vendor: "vendor", id: "research", name: "Research",
    async sendRequest(messages) {
      calls.push(messages);
      return { text: (async function* () { yield '{"ok":'; yield "true}"; })() };
    }
  };
  const server = await createBridge([model], "secret");
  const url = `http://127.0.0.1:${server.address().port}`;
  const post = (route, body, headers = {}) => fetch(url + route, {
    method: "POST", headers: { authorization: "Bearer secret", ...headers }, body: JSON.stringify(body)
  });
  try {
    assert.equal((await post("/models", {}, { authorization: "Bearer wrong" })).status, 403);
    assert.equal((await post("/models", {}, { origin: "http://localhost" })).status, 403);
    assert.deepEqual(await (await post("/models", {})).json(), [{ key: "vendor/research", name: "Research" }]);
    const response = await post("/completion", { model: "vendor/research", instructions: "schema", data: { x: 1 } });
    assert.deepEqual(await response.json(), { content: '{"ok":true}' });
    assert.deepEqual(calls[0], [{ content: "schema" }, { content: '{"x":1}' }]);
    assert.equal((await post("/completion", { model: "missing", instructions: "", data: {} })).status, 500);
  } finally {
    await new Promise(resolve => server.close(resolve));
  }
});

test("webview proxy serves model and artifact requests and rejects unsupported paths", async () => {
  const root = path.resolve(__dirname, "..");
  const output = fs.mkdtempSync(path.join(os.tmpdir(), "architect-proxy-test-"));
  const uri = location => ({ fsPath: location, toString: () => location });
  let onMessage, onDispose;
  const replies = [];
  const panel = {
    webview: {
      cspSource: "vscode-resource:",
      asWebviewUri: resource => `vscode-resource:${resource.fsPath}`,
      onDidReceiveMessage: handler => { onMessage = handler; },
      postMessage: reply => { replies.push(reply); return Promise.resolve(true); }
    },
    onDidDispose: handler => { onDispose = handler; }
  };
  vscodeMock.Uri = {
    file: uri,
    joinPath: (base, ...parts) => uri(path.join(base.fsPath, ...parts))
  };
  vscodeMock.ViewColumn = { One: 1 };
  vscodeMock.workspace.workspaceFolders = [{ uri: uri(root) }];
  vscodeMock.window = { createWebviewPanel: () => panel, showErrorMessage: () => {} };
  vscodeMock.lm = { selectChatModels: async () => [
    { vendor: "v", id: "one", name: "One" }, { vendor: "v", id: "two", name: "Two" }
  ] };
  await open({ extensionUri: uri(__dirname) });
  try {
    assert.match(panel.webview.html, /transport\.js/);
    await onMessage({ kind: "request", id: 1, method: "GET", path: "/api/models" });
    const reply = replies.find(item => item.id === 1);
    assert.equal(reply.status, 200);
    const body = JSON.parse(Buffer.from(reply.data, "base64").toString("utf8"));
    assert.deepEqual(body.models.map(model => model.key), ["v/one", "v/two"]);
    await onMessage({ kind: "request", id: 2, method: "GET", path: "/other" });
    assert.equal(replies.find(item => item.id === 2).kind, "failure");
    await onMessage({ kind: "request", id: 3, method: "POST", path: "/api/sessions",
      body: JSON.stringify({ business_problem: "A resilient retail application", output_directory: output,
        research_model: "v/one", review_model: "v/two" }) });
    const sessionReply = replies.find(item => item.id === 3);
    assert.equal(sessionReply.status, 200);
    const { thread_id } = JSON.parse(Buffer.from(sessionReply.data, "base64").toString("utf8"));
    const run = fs.readdirSync(output).find(name => name.endsWith(thread_id));
    for (const [id, name, bytes, type] of [
      [4, "analysis.pdf", Buffer.from("%PDF-test"), "application/pdf"],
      [5, "architecture.png", Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), "image/png"]
    ]) {
      fs.writeFileSync(path.join(output, run, name), bytes);
      await onMessage({ kind: "request", id, method: "GET", path: `/api/artifacts/${thread_id}/${name}` });
      const artifact = replies.find(item => item.id === id);
      assert.equal(artifact.status, 200);
      assert.equal(artifact.contentType, type);
      assert.deepEqual(Buffer.from(artifact.data, "base64"), bytes);
    }
  } finally {
    onDispose();
    fs.rmSync(output, { recursive: true, force: true });
  }
});

test("Python web workflow uses the VS Code bridge without endpoint credentials", async () => {
  const model = id => ({
    vendor: "vendor", id, name: id,
    async sendRequest() {
      return { text: (async function* () {
        yield JSON.stringify({ requirements: "Workload", residency_specified: false,
          technology_style_specified: false, questions: [] });
      })() };
    }
  });
  const server = await createBridge([model("research"), model("review")], "secret");
  const output = fs.mkdtempSync(path.join(os.tmpdir(), "architect-vscode-test-"));
  const names = ["LLM_MODEL", "LLM_API_KEY", "REVIEW_LLM_MODEL", "REVIEW_LLM_API_KEY"];
  const saved = new Map(names.map(name => [name, process.env[name]]));
  for (const name of names) delete process.env[name];
  let child;
  try {
    const started = await startPython(path.resolve(__dirname, ".."), server, "secret");
    child = started.child;
    const url = `http://127.0.0.1:${started.port}`;
    const headers = { authorization: "Bearer secret", "content-type": "application/json" };
    const models = await (await fetch(url + "/api/models", { headers })).json();
    assert.equal(models.source, "vscode");
    assert.equal(models.models.length, 2);
    const response = await fetch(url + "/api/sessions", { method: "POST", headers,
      body: JSON.stringify({ business_problem: "A resilient retail application", output_directory: output,
        research_model: "vendor/research", review_model: "vendor/review" }) });
    assert.equal(response.status, 200, await response.clone().text());
    const { thread_id } = await response.json();
    const stream = await fetch(`${url}/api/sessions/${thread_id}/stream`, { headers });
    assert.match(await stream.text(), /event: clarification_required/);
  } finally {
    if (child) {
      const exited = new Promise(resolve => child.once("exit", resolve));
      child.kill();
      await exited;
    }
    await new Promise(resolve => server.close(resolve));
    fs.rmSync(output, { recursive: true, force: true });
    for (const [name, value] of saved) {
      if (value === undefined) delete process.env[name];
      else process.env[name] = value;
    }
  }
});

test("webview transport reconstructs split SSE lines and closes streams", () => {
  const sent = [];
  let handler;
  const window = { addEventListener: (_, listener) => { handler = listener; } };
  const context = {
    window, acquireVsCodeApi: () => ({ postMessage: message => sent.push(message) }),
    Uint8Array, TextDecoder, Blob, atob, JSON, Map, Promise, Error
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "transport.js"), "utf8"), context);
  const source = new window.EventSource("/api/sessions/abc/stream");
  const events = [];
  source.addEventListener("status", event => events.push(event.data));
  handler({ data: { id: sent[0].id, kind: "stream-data", data: "event: status\r" } });
  handler({ data: { id: sent[0].id, kind: "stream-data", data: "\ndata: hello\r\n\r\n" } });
  assert.deepEqual(events, ["hello"]);
  source.close();
  assert.equal(sent.at(-1).kind, "cancel");
});

test("assessment requires a VS Code webview with two available models", async () => {
  const script = fs.readFileSync(path.join(__dirname, "..", "web", "app.js"), "utf8");
  for (const [source, isWebview, models, canStart] of [
    ["vscode", true, [{ key: "v/one", name: "One" }, { key: "v/two", name: "Two" }], true],
    ["vscode", true, [], false],
    ["endpoints", true, [], false],
    ["vscode", false, [], false]
  ]) {
    const elements = new Map();
    const element = () => {
      const classes = new Set();
      return {
        classList: { add: name => classes.add(name), remove: name => classes.delete(name),
                     contains: name => classes.has(name) },
        addEventListener() {}, append() {}, textContent: "", disabled: true
      };
    };
    const document = {
      getElementById(id) {
        if (!elements.has(id)) elements.set(id, element());
        return elements.get(id);
      },
      createElement: element
    };
    const context = {
      document, window: { architectWebview: isWebview },
      fetch: async () => ({ ok: true, json: async () => ({
        source, models
      }) })
    };
    vm.runInNewContext(script, context);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(document.getElementById("start-assessment").disabled, !canStart);
    if (!canStart) assert.notEqual(document.getElementById("error").textContent, "");
  }
});

test("diagram loads independently of a delayed analysis PDF", async () => {
  const elements = new Map();
  const element = () => ({
    classList: { add() {}, remove() {} },
    addEventListener() {}, append() {}, replaceChildren() {}
  });
  const document = {
    getElementById(id) { if (!elements.has(id)) elements.set(id, element()); return elements.get(id); },
    createElement: element
  };
  let resolvePdf;
  const pdf = new Promise(resolve => { resolvePdf = resolve; });
  const context = {
    document, window: {},
    fetch: url => url === "/analysis.pdf" ? pdf : Promise.resolve({
      ok: true, blob: async () => new Blob(["png"], { type: "image/png" })
    }),
    URL: { createObjectURL: blob => `blob:${blob.type}` }
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "web", "app.js"), "utf8"), context);
  const result = context.renderResult({
    research_model: "research", review_model: "review", recommended_provider: "AWS",
    totals: { AWS: 5 }, evaluation: { matrix: [], framework_assessments: [] },
    diagram_warnings: [], design: {}, costs: {}, review: {},
    comparison_review: {}, initial_evaluation: {}, provider_evidence: {},
    diagram_url: "/architecture.png", analysis_pdf_url: "/analysis.pdf"
  });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(elements.get("diagram").src, "blob:image/png");
  assert.equal(elements.get("download").href, "blob:image/png");
  elements.get("diagram").onerror();
  assert.match(elements.get("error").textContent, /Unable to display/);
  resolvePdf({ ok: true, blob: async () => new Blob(["pdf"], { type: "application/pdf" }) });
  await result;
});

test("comparison displays scores and defaults to the challenged recommendation with optional override", async () => {
  const elements = new Map(), posts = [];
  function makeElement(tag = "div") {
    return {
      tag, children: [], classList: { add() {}, remove() {} },
      addEventListener(name, handler) { this[`on${name}`] = handler; },
      append(...children) { this.children.push(...children); },
      replaceChildren(...children) { this.children = children; },
      get value() { return this.tag === "select" ? this.children.find(child => child.selected)?.value : this._value || ""; },
      set value(value) { this._value = value; }
    };
  }
  const document = {
    getElementById(id) { if (!elements.has(id)) elements.set(id, makeElement()); return elements.get(id); },
    createElement: makeElement
  };
  const descendants = node => [node, ...node.children.flatMap(descendants)];
  const context = {
    document, window: {},
    FormData: class {
      constructor(form) { return descendants(form).filter(item => item.name).map(item => [item.name, item.value]); }
    },
    fetch: async (url, options) => { posts.push(JSON.parse(options.body)); return { ok: true, json: async () => ({}) }; },
    EventSource: class { addEventListener() {} }
  };
  const script = fs.readFileSync(path.join(__dirname, "..", "web", "app.js"), "utf8");
  vm.runInNewContext(script, context);
  context.renderProvider({
    research_model: "research", review_model: "review", recommended: ["GCP"],
    totals: { AWS: 3, Azure: 4, GCP: 5 },
    evaluation: { matrix: [{ pillar: "Security", weight: 1, aws: 3, azure: 4, gcp: 5, justification: "Evidence" }],
      framework_assessments: [{framework: "Azure", aws: {score: null, justification: "Missing evidence"},
        azure: {score: 4, justification: "Azure assessment"}, gcp: {score: 5, justification: "GCP assessment"}}],
      rationale: "GCP leads", tradeoffs: "Tradeoffs", assumptions: [], sources: [] },
    initial_evaluation: {}, comparison_review: { findings: ["Challenge"], alternative: "Alternative", limitations: [] },
    provider_evidence: {}, reference_status: "Unavailable"
  });
  const all = descendants(elements.get("gate"));
  assert.ok(all.some(item => item.tag === "table"));
  assert.ok(all.some(item => item.textContent === "GCP leads"));
  assert.ok(all.some(item => item.textContent === "Challenge"));
  assert.ok(all.some(item => item.textContent === "Insufficient evidence — Missing evidence"));
  assert.ok(!all.some(item => item.tag === "pre"));
  const form = all.find(item => item.tag === "form");
  const select = all.find(item => item.tag === "select");
  const reason = all.find(item => item.name === "reason");
  const button = all.find(item => item.tag === "button");
  assert.equal(select.value, "GCP");
  assert.equal(button.textContent, "Continue with recommendation");
  await form.onsubmit({ preventDefault() {} });
  assert.equal(posts[0].provider, "GCP");
  select.children.forEach(option => { option.selected = option.value === "AWS"; });
  select.onchange();
  assert.equal(reason.required, true);
  assert.equal(button.textContent, "Continue with AWS");
});
