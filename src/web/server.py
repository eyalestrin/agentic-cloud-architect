import json
import os
import secrets
import threading
from contextlib import nullcontext
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from sse_starlette.sse import EventSourceResponse

from .. import llm
from ..agent import build_graph, generate_terraform
from ..sessions import new_session, valid_thread_id
from ..state import ArchitectureRequest, Evaluation
from .schemas import ClarificationResponse, ProviderResponse, WebArchitectureRequest
from .vscode_backend import VSCodeBackend, bridge_config, bridge_request

ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="Agentic Cloud Architect")
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")
graph = build_graph()
sessions: dict[str, dict] = {}


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0]
    origin = request.headers.get("origin")
    token = os.environ.get("ARCHITECT_VSCODE_TOKEN")
    if (token and not secrets.compare_digest(request.headers.get("authorization", ""), f"Bearer {token}")) or host not in {"localhost", "127.0.0.1", "testserver"} or (origin and origin not in {
        f"http://{request.headers.get('host')}", f"https://{request.headers.get('host')}"
    }):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "Local same-origin access only"}, status_code=403)
    return await call_next(request)


def get_session(thread_id: str) -> dict:
    if not valid_thread_id(thread_id):
        raise HTTPException(400, "Invalid UUID4 session ID")
    if thread_id not in sessions:
        raise HTTPException(404, "Session not found (sessions are held in memory)")
    return sessions[thread_id]


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")


@app.post("/api/sessions")
def create_session(request: WebArchitectureRequest):
    try:
        backend = None
        if bridge_config():
            backend = VSCodeBackend(request.research_model, request.review_model)
        else:
            try:
                llm.configuration()
                llm.configuration(True)
            except RuntimeError as exc:
                raise HTTPException(
                    400,
                    f"{exc} This browser uses model endpoints, not VS Code models. "
                    "Configure both endpoints in the server's environment and restart it, "
                    "or install the VS Code extension and run "
                    "'Cloud Architect: Open with VS Code Models' inside VS Code.",
                ) from exc
        thread_id, state = new_session(ArchitectureRequest.model_validate(
            request.model_dump(exclude={"research_model", "review_model"})))
    except (ValueError, OSError, RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(400, str(exc)) from exc
    sessions[thread_id] = {"initial": state, "pending": state, "gate": None, "lock": threading.Lock(),
                           "backend": backend}
    return {"thread_id": thread_id}


@app.get("/api/models")
def models():
    if not bridge_config():
        return {"source": "endpoints", "models": []}
    try:
        return {"source": "vscode", "models": bridge_request("/models")}
    except (httpx.HTTPError, ValueError, RuntimeError) as exc:
        raise HTTPException(502, f"VS Code model bridge failed: {exc}") from exc


@app.get("/api/sessions/{thread_id}/stream")
def stream(thread_id: str):
    session = get_session(thread_id)
    if not session["lock"].acquire(blocking=False):
        raise HTTPException(409, "A stream is already running")
    if session["pending"] is None:
        session["lock"].release()
        raise HTTPException(409, "Session is waiting for input or already complete")
    command = session["pending"]
    session["pending"] = None
    config = {"configurable": {"thread_id": thread_id}}

    def events():
        lock_held = True
        try:
            updates = iter(graph.stream(command, config, stream_mode="updates"))
            while True:
                try:
                    with llm.use_backend(session["backend"]) if session["backend"] else nullcontext():
                        update = next(updates)
                except StopIteration:
                    break
                if "__interrupt__" in update:
                    gate = update["__interrupt__"][0].value
                    session["gate"] = gate
                    session["lock"].release()
                    lock_held = False
                    yield {"event": gate["type"], "data": json.dumps({"thread_id": thread_id, **gate})}
                    return
                else:
                    yield {"event": "status", "data": json.dumps({"step": next(iter(update))})}
            snapshot = graph.get_state(config)
            if not snapshot.next and not session["gate"]:
                state = snapshot.values
                yield {"event": "result", "data": json.dumps({
                    "recommended_provider": state["provider"], "waf_matrix": state["evaluation"]["matrix"],
                    "totals": Evaluation.model_validate(state["evaluation"]).totals(),
                    "evaluation": state["evaluation"], "design": state["design"],
                    "costs": state["costs"], "review": state["review"],
                    "research_model": session["backend"].model_name() if session["backend"] else llm.configuration()[1],
                    "review_model": session["backend"].model_name(True) if session["backend"] else llm.configuration(True)[1],
                    "diagram_url": f"/api/artifacts/{thread_id}/architecture.png",
                })}
        except Exception as exc:
            yield {"event": "error", "data": json.dumps({"message": f"{type(exc).__name__}: {exc}"})}
        finally:
            if lock_held:
                session["lock"].release()
    return EventSourceResponse(events())


def resume(thread_id: str, expected: str, answer: dict):
    session = get_session(thread_id)
    if session["lock"].locked() or not session["gate"] or session["gate"]["type"] != expected:
        raise HTTPException(409, "Session is not waiting for this response")
    if expected == "clarification_required":
        ids = {q["id"] for q in session["gate"]["questions"]}
        if set(answer) != ids or any(not v.strip() for v in answer.values()):
            raise HTTPException(400, "Answer every question")
    else:
        if answer.get("provider") not in {"AWS", "Azure", "GCP"}:
            raise HTTPException(400, "Invalid provider")
        if answer["provider"] not in session["gate"]["recommended"] and not answer.get("reason", "").strip():
            raise HTTPException(400, "An override requires a reason")
    session["gate"] = None
    session["pending"] = Command(resume=answer)
    return {"ok": True}


@app.post("/api/sessions/{thread_id}/clarify")
def clarify(thread_id: str, response: ClarificationResponse):
    if response.thread_id != thread_id:
        raise HTTPException(400, "Session IDs do not match")
    return resume(thread_id, "clarification_required", response.answers)


@app.post("/api/sessions/{thread_id}/provider")
def provider(thread_id: str, response: ProviderResponse):
    return resume(thread_id, "provider_confirmation", response.model_dump())


@app.post("/api/sessions/{thread_id}/terraform")
def terraform(thread_id: str):
    session = get_session(thread_id)
    if not session["lock"].acquire(blocking=False):
        raise HTTPException(409, "Session is busy")
    try:
        snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
        with llm.use_backend(session["backend"]) if session["backend"] else nullcontext():
            result = generate_terraform(snapshot.values)
        return {**result, "terraform_zip_url": f"/api/artifacts/{thread_id}/terraform.zip"}
    except Exception as exc:
        raise HTTPException(500, f"Terraform generation failed: {type(exc).__name__}: {exc}") from exc
    finally:
        session["lock"].release()


@app.get("/api/artifacts/{thread_id}/{filename}")
def artifact(thread_id: str, filename: str):
    session = get_session(thread_id)
    if filename not in {"architecture.png", "terraform.zip"}:
        raise HTTPException(404, "Artifact not found")
    path = Path(session["initial"]["output_dir"]) / filename
    if not path.is_file():
        raise HTTPException(404, "Artifact not generated")
    return FileResponse(path, filename=filename)
