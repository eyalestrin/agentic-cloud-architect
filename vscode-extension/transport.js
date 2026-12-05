"use strict";
(() => {
  const vscode = acquireVsCodeApi();
  const pending = new Map();
  let nextId = 0;
  window.architectWebview = true;
  const send = (path, method, body, stream, handlers) => {
    const id = ++nextId;
    pending.set(id, handlers);
    vscode.postMessage({ kind: "request", id, path, method, body, stream });
    return id;
  };
  window.addEventListener("message", event => {
    const message = event.data;
    const handlers = pending.get(message.id);
    if (!handlers) return;
    if (message.kind === "stream-data") handlers.data(message.data);
    else if (message.kind === "stream-end") { pending.delete(message.id); handlers.end(); }
    else if (message.kind === "response") {
      pending.delete(message.id);
      const bytes = Uint8Array.from(atob(message.data), char => char.charCodeAt(0));
      const response = {
        ok: message.status >= 200 && message.status < 300,
        status: message.status,
        statusText: message.statusText,
        json: async () => JSON.parse(new TextDecoder().decode(bytes)),
        blob: async () => new Blob([bytes], { type: message.contentType })
      };
      handlers.response(response);
    } else if (message.kind === "failure") {
      pending.delete(message.id);
      handlers.error(new Error(message.error));
    }
  });
  window.fetch = (url, options = {}) => new Promise((resolve, reject) => {
    send(String(url), options.method || "GET", options.body, false, { response: resolve, error: reject });
  });
  window.EventSource = class {
    constructor(url) {
      this.listeners = new Map();
      this.buffer = "";
      this.id = send(url, "GET", undefined, true, {
        data: chunk => this.receive(chunk),
        end: () => this.emit("error", {}),
        response: () => this.emit("error", {}),
        error: error => this.emit("error", { data: JSON.stringify({ message: error.message }) })
      });
    }
    addEventListener(type, listener) { this.listeners.set(type, listener); }
    emit(type, event) { this.listeners.get(type)?.(event); }
    receive(chunk) {
      this.buffer = (this.buffer + chunk).replace(/\r\n/g, "\n");
      let end;
      while ((end = this.buffer.indexOf("\n\n")) !== -1) {
        const block = this.buffer.slice(0, end);
        this.buffer = this.buffer.slice(end + 2);
        let type = "message";
        const data = [];
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) type = line.slice(6).trim();
          if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
        }
        if (data.length) this.emit(type, { data: data.join("\n") });
      }
    }
    close() {
      pending.delete(this.id);
      vscode.postMessage({ kind: "cancel", id: this.id });
    }
  };
})();
