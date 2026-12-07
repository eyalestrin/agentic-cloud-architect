"use strict";
const vscode = require("vscode");
const http = require("http");
const crypto = require("crypto");
const fs = require("fs/promises");
const path = require("path");
const { spawn } = require("child_process");

function modelKey(model) {
  return `${model.vendor}/${model.id}`;
}

function jsonResponse(res, status, value) {
  res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store" });
  res.end(JSON.stringify(value));
}

function getPythonLaunch(python, platform = process.platform) {
  if (platform === "win32" && ["python", "python.exe", "python3", "python3.exe"].includes(python.toLowerCase())) {
    return { executable: "py", args: ["-3"] };
  }
  return { executable: python, args: [] };
}

async function createBridge(models, token) {
  const server = http.createServer(async (req, res) => {
    if (req.method !== "POST" || req.headers.authorization !== `Bearer ${token}` || req.headers.origin) {
      jsonResponse(res, 403, { error: "Forbidden" }); return;
    }
    try {
      let size = 0;
      const chunks = [];
      for await (const chunk of req) {
        size += chunk.length;
        if (size > 4 * 1024 * 1024) throw new Error("Model request is too large.");
        chunks.push(chunk);
      }
      const input = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
      if (req.url === "/models") {
        jsonResponse(res, 200, models.map(model => ({ key: modelKey(model), name: model.name })));
        return;
      }
      if (req.url !== "/completion") { jsonResponse(res, 404, { error: "Not found" }); return; }
      const matching = models.filter(model => modelKey(model) === input.model);
      if (matching.length !== 1 || typeof input.instructions !== "string" || typeof input.data !== "object") {
        throw new Error("Invalid model request or model no longer available.");
      }
      const messages = [
        vscode.LanguageModelChatMessage.User(input.instructions),
        vscode.LanguageModelChatMessage.User(JSON.stringify(input.data))
      ];
      const cancel = new vscode.CancellationTokenSource();
      res.on("close", () => { if (!res.writableEnded) cancel.cancel(); });
      try {
        const response = await matching[0].sendRequest(messages, {}, cancel.token);
        let content = "";
        for await (const fragment of response.text) {
          content += fragment;
          if (content.length > 4 * 1024 * 1024) throw new Error("Model response is too large.");
        }
        if (!content || !content.trim()) {
          throw new Error("Model returned empty response. This may indicate the model crashed, timed out, or the request was cancelled. Try again.");
        }
        jsonResponse(res, 200, { content });
      } finally {
        cancel.dispose();
      }
    } catch (error) {
      jsonResponse(res, 500, { error: error instanceof Error ? error.message : String(error) });
    }
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  return server;
}

async function startPython(root, bridge, token) {
  const python = vscode.workspace.getConfiguration("cloudArchitect").get("python", "python3");
  const launch = getPythonLaunch(python);
  const child = spawn(launch.executable, [...launch.args, path.join(root, "architect.py"), "vscode-web"], {
    cwd: root,
    env: { ...process.env, ARCHITECT_VSCODE_BRIDGE_URL: `http://127.0.0.1:${bridge.address().port}`, ARCHITECT_VSCODE_TOKEN: token },
    stdio: ["ignore", "pipe", "pipe"]
  });
  let diagnostics = "";
  child.stderr.on("data", chunk => { diagnostics = (diagnostics + chunk.toString()).slice(-8000); });
  try {
    const port = await new Promise((resolve, reject) => {
      let output = "";
      const fail = error => { clearTimeout(timeout); reject(error); };
      const timeout = setTimeout(() => fail(new Error("Python server startup timed out.")), 30000);
      child.once("error", error => fail(new Error(
        `Unable to launch Python (${launch.executable}): ${error.message}. Install Python 3.11+ or set Cloud Architect: Python to the interpreter used for 'architect.py install'.`
      )));
      child.once("exit", code => fail(new Error(`Python server exited (${code}): ${diagnostics}`)));
      child.stdout.on("data", chunk => {
        output += chunk.toString();
        const match = output.match(/ARCHITECT_PORT=(\d+)\r?\n/);
        if (match) { clearTimeout(timeout); resolve(Number(match[1])); }
      });
    });
    const deadline = Date.now() + 30000;
    while (true) {
      try {
        const response = await fetch(`http://127.0.0.1:${port}/api/models`, {
          headers: { Authorization: `Bearer ${token}` }
        });
        if (!response.ok) throw new Error(`Server readiness check failed: HTTP ${response.status}`);
        break;
      } catch (error) {
        if (child.exitCode !== null || Date.now() >= deadline) {
          throw new Error(`Python server did not become ready: ${diagnostics || error}`);
        }
        await new Promise(resolve => setTimeout(resolve, 100));
      }
    }
    return { child, port };
  } catch (error) {
    child.kill();
    throw error;
  }
}

async function open(context) {
  const folders = vscode.workspace.workspaceFolders || [];
  const candidates = [];
  for (const folder of folders) {
    try {
      await fs.access(path.join(folder.uri.fsPath, "architect.py"));
      candidates.push(folder);
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
  if (!candidates.length) throw new Error("Open the Agentic Cloud Architect project folder in VS Code first.");
  const folder = candidates.length === 1 ? candidates[0] : await vscode.window.showWorkspaceFolderPick();
  if (!folder || !candidates.some(candidate => candidate.uri.toString() === folder.uri.toString())) {
    throw new Error("Select the project folder containing architect.py.");
  }
  const root = folder.uri.fsPath;
  const models = await vscode.lm.selectChatModels({});
  if (new Set(models.map(modelKey)).size < 2) throw new Error("VS Code did not provide two distinct models. Check model access and consent.");
  if (new Set(models.map(modelKey)).size !== models.length) throw new Error("VS Code returned duplicate model identifiers.");
  const token = crypto.randomBytes(32).toString("hex");
  const bridge = await createBridge(models, token);
  let child;
  try {
    const started = await startPython(root, bridge, token);
    child = started.child;
    const panel = vscode.window.createWebviewPanel("cloudArchitect", "Cloud Architect", vscode.ViewColumn.One, {
      enableScripts: true, localResourceRoots: [vscode.Uri.file(path.join(root, "web")), context.extensionUri]
    });
    const controllers = new Map();
    let closing = false;
    const stop = () => {
      closing = true;
      for (const controller of controllers.values()) controller.abort();
      child.kill();
      bridge.close();
    };
    panel.onDidDispose(stop);
    child.once("exit", () => {
      if (!closing) vscode.window.showErrorMessage("Cloud Architect server stopped. Reopen the view.");
    });
    const send = message => panel.webview.postMessage(message);
    panel.webview.onDidReceiveMessage(async message => {
      if (message.kind === "cancel") { controllers.get(message.id)?.abort(); return; }
      if (message.kind !== "request" || typeof message.id !== "number") return;
      if (typeof message.path !== "string" || !/^\/api\/(?:models|sessions(?:\/[0-9a-f-]+(?:\/(?:stream|clarify|provider|terraform))?)?|artifacts\/[0-9a-f-]+\/(?:architecture\.png|analysis\.pdf|terraform\.zip))$/.test(message.path) ||
          !["GET", "POST"].includes(message.method)) {
        send({ kind: "failure", id: message.id, error: "Unsupported Cloud Architect request." });
        return;
      }
      const controller = new AbortController();
      controllers.set(message.id, controller);
      try {
        const response = await fetch(`http://127.0.0.1:${started.port}${message.path}`, {
          method: message.method, signal: controller.signal,
          headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
          body: message.method === "POST" ? message.body : undefined
        });
        if (message.stream && response.ok) {
          send({ kind: "stream-start", id: message.id });
          const decoder = new TextDecoder();
          for await (const chunk of response.body) send({ kind: "stream-data", id: message.id, data: decoder.decode(chunk, { stream: true }) });
          send({ kind: "stream-end", id: message.id });
        } else {
          const data = Buffer.from(await response.arrayBuffer()).toString("base64");
          send({ kind: "response", id: message.id, status: response.status, statusText: response.statusText,
                 contentType: response.headers.get("content-type") || "", data });
        }
      } catch (error) {
        if (!controller.signal.aborted) send({ kind: "failure", id: message.id, error: String(error) });
      } finally {
        controllers.delete(message.id);
      }
    });
    const webview = panel.webview;
    const transport = webview.asWebviewUri(vscode.Uri.joinPath(context.extensionUri, "transport.js"));
    const stylesheet = webview.asWebviewUri(vscode.Uri.joinPath(context.extensionUri, "webview.css"));
    const script = webview.asWebviewUri(vscode.Uri.file(path.join(root, "web", "app.js")));
    const html = await fs.readFile(path.join(root, "web", "index.html"), "utf8");
    panel.webview.html = html
      .replace("<head>", `<head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src ${webview.cspSource}; style-src ${webview.cspSource}; img-src ${webview.cspSource} blob: data:; connect-src 'none';">`)
      .replace('<script src="https://cdn.tailwindcss.com"></script>', `<link rel="stylesheet" href="${stylesheet}">`)
      .replace('<script src="/static/app.js"></script>', `<script src="${transport}"></script><script src="${script}"></script>`);
  } catch (error) {
    if (child) child.kill();
    bridge.close();
    throw error;
  }
}

function activate(context) {
  context.subscriptions.push(vscode.commands.registerCommand("cloudArchitect.open", async () => {
    try { await open(context); }
    catch (error) { vscode.window.showErrorMessage(`Cloud Architect: ${error instanceof Error ? error.message : String(error)}`); }
  }));
}

exports.activate = activate;
exports.createBridge = createBridge;
exports.getPythonLaunch = getPythonLaunch;
exports.startPython = startPython;
exports.open = open;
