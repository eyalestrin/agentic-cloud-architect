import json
import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest
import httpx
from fastapi.testclient import TestClient
from langgraph.types import Command

from src import agent
from src.sessions import new_session, valid_thread_id
from src.state import ArchitectureRequest, Design, Discovery, Evaluation, ProviderOpinion, Review, PILLARS


@pytest.mark.parametrize("wrapper", [
    lambda text: text,
    lambda text: f"```json\n{text}\n```",
    lambda text: f" \n```JSON\r\n{text}\r\n```\n ",
    lambda text: f"```\n{text}\n```",
])
def test_model_response_accepts_json_and_single_fenced_json(wrapper):
    from src.llm import validate_response

    opinion = ProviderOpinion(summary="Preliminary", assumptions=[], limitations=[], sources=[], services=[])
    assert validate_response(wrapper(opinion.model_dump_json()), ProviderOpinion) == opinion


@pytest.mark.parametrize("content", [
    '```json\n{"summary": "incomplete"}\n```',
    '```json\nnot JSON\n```',
    '```json\n{}\n',
    'Here is JSON:\n```json\n{}\n```',
    '```json\n{}\n```\n```json\n{}\n```',
])
def test_model_response_rejects_invalid_json_and_schema(content):
    from pydantic import ValidationError
    from src.llm import validate_response

    with pytest.raises(ValidationError):
        validate_response(content, ProviderOpinion)


def test_endpoint_accepts_fenced_provider_opinion(monkeypatch):
    from src import llm

    opinion = ProviderOpinion(summary="Preliminary", assumptions=[], limitations=[], sources=[], services=[])
    real_client = httpx.Client
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"choices": [{"message": {
            "content": f"```json\n{opinion.model_dump_json()}\n```"}}]})

    monkeypatch.setattr(llm, "configuration", lambda secondary=False: ("https://example.com", "model", "key"))
    monkeypatch.setattr(llm.httpx, "Client",
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    assert llm.ask("specialist", {}, ProviderOpinion) == opinion
    assert len(requests) == 1


def test_reference_refresh_retries_connection_resets(tmp_path, monkeypatch):
    from src import references

    calls = []
    delays = []
    real_client = httpx.Client

    def handler(request):
        calls.append(request)
        if len(calls) < 3:
            raise httpx.ConnectError("[Errno 104] Connection reset by peer", request=request)
        return httpx.Response(200, text="<title>Official</title><h1>Overview</h1>")

    monkeypatch.setattr(references, "SOURCES", {"test": "https://example.com/"})
    monkeypatch.setattr(references.httpx, "Client",
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    monkeypatch.setattr(references.time, "sleep", delays.append)
    paths = references.refresh(tmp_path)
    assert len(calls) == 3
    assert delays == [1, 2]
    assert paths == [tmp_path / "test.md"]
    assert "# Official" in paths[0].read_text()


@pytest.mark.parametrize("status", [None, 403])
def test_reference_refresh_reports_source_and_does_not_use_stale_data(tmp_path, monkeypatch, status):
    from src import references

    calls = []
    real_client = httpx.Client

    def handler(request):
        calls.append(request)
        if status:
            return httpx.Response(status)
        raise httpx.ConnectError("[Errno 104] Connection reset by peer", request=request)

    monkeypatch.setattr(references, "SOURCES", {"test": "https://example.com/"})
    monkeypatch.setattr(references.httpx, "Client",
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    monkeypatch.setattr(references.time, "sleep", lambda delay: None)
    stale = tmp_path / "test.md"
    stale.write_text("stale")
    with pytest.raises(RuntimeError) as error:
        references.refresh(tmp_path)
    assert "test" in str(error.value)
    assert "https://example.com/" in str(error.value)
    assert ("HTTP 403" if status else "ConnectError") in str(error.value)
    assert len(calls) == (1 if status else 3)
    assert stale.read_text() == "stale"


def evaluation():
    return Evaluation.model_validate({
        "matrix": [{"pillar": name, "weight": 1, "aws": 4, "azure": 3, "gcp": 2,
                    "justification": "Constraint-based assessment"} for name in PILLARS],
        "framework_assessments": [
            {"framework": framework, **{provider: {"score": score, "justification": "Requirement evidence"}
                                        for provider, score in (("aws", 4), ("azure", 3), ("gcp", 2))}}
            for framework in ("AWS", "Azure", "GCP")
        ],
        "rationale": "AWS scores highest", "tradeoffs": "Review tradeoffs", "assumptions": [], "sources": [],
    })


def test_scoring_requires_all_pillars():
    score = evaluation()
    assert score.totals() == {"AWS": 4.0, "Azure": 3.0, "GCP": 2.0}
    invalid = score.model_dump()
    invalid["matrix"].pop()
    with pytest.raises(ValueError):
        Evaluation.model_validate(invalid)
    invalid = score.model_dump()
    invalid["framework_assessments"].pop()
    with pytest.raises(ValueError, match="frameworks exactly once"):
        Evaluation.model_validate(invalid)


def test_comparison_revision_uses_challenge_and_preserves_weights(monkeypatch):
    initial = evaluation()
    state = {
        "evaluation": initial.model_dump(), "comparison_review": {"findings": ["GCP meets the constraint better"]},
        "request": {}, "discovery": {}, "official_sources": {}, "reference_status": "unavailable",
        **{f"{p}_{key}": {} for p in ("aws", "azure", "gcp") for key in ("services", "regions", "opinion", "prices")},
    }

    def revise(skill, data, schema, secondary=False):
        assert data["comparison_review"] == state["comparison_review"]
        revised = initial.model_copy(deep=True)
        for row in revised.matrix:
            row.gcp = 5
        revised.rationale = "The challenge changed the assessment."
        return revised

    monkeypatch.setattr(agent.llm, "ask", revise)
    result = agent.revise_comparison(state)
    assert Evaluation.model_validate(result["evaluation"]).totals()["GCP"] == 5
    assert result["initial_evaluation"] == initial.model_dump()

    def change_weights(*args, **kwargs):
        revised = revise(*args, **kwargs)
        revised.matrix[0].weight = 2
        return revised

    monkeypatch.setattr(agent.llm, "ask", change_weights)
    with pytest.raises(ValueError, match="changed the original pillar weights"):
        agent.revise_comparison(state)


def mock_integrations(monkeypatch):
    def fake_ask(skill, data, schema, secondary=False):
        if schema is Discovery:
            return Discovery(requirements="workload", residency_specified=False,
                             technology_style_specified=False, questions=[])
        if schema is Evaluation:
            return evaluation()
        if schema is ProviderOpinion:
            return ProviderOpinion(summary="Preliminary", assumptions=[], limitations=[], sources=[], services=[])
        if schema is Design:
            return Design.model_validate({
                "summary": "Architecture", "framework_assessment": "Assessment", "sources": [],
                "components": [{"id": "app", "label": "App", "icon_module": "diagrams.aws.compute",
                                "icon_class": "EC2", "service": "EC2", "region": "us-east-1",
                                "quantity": 1, "unit": "Hrs", "pricing_search": "AmazonEC2",
                                "pricing_explanation": "hours"}], "edges": [],
            })
        if schema is Review:
            assert secondary
            return Review(findings=["Review assumptions"], alternative="Alternative", limitations=[])
        raise AssertionError(schema)

    monkeypatch.setattr(agent.llm, "ask", fake_ask)
    monkeypatch.setattr(agent.llm, "configuration", lambda secondary=False: ("local", "review" if secondary else "research", "key"))
    monkeypatch.setattr(agent.references, "refresh", lambda: None)
    monkeypatch.setattr(agent.references, "context", lambda: {})
    monkeypatch.setattr(agent.evidence, "services", lambda provider, queries: {"items": [], "error": None})
    monkeypatch.setattr(agent.evidence, "regions", lambda provider, queries: {"items": [], "error": None})
    monkeypatch.setattr(agent, "render_diagram", lambda provider, design, output: output / "architecture.png")
    monkeypatch.setattr(agent, "candidates", lambda provider, component: {"status": "unavailable"})


def test_workflow_pauses_and_persists_requirements(tmp_path, monkeypatch):
    mock_integrations(monkeypatch)
    thread_id, state = new_session(ArchitectureRequest(business_problem="Run a resilient retail application", output_directory=str(tmp_path)))
    assert valid_thread_id(thread_id)
    assert not valid_thread_id("../" + thread_id)
    graph = agent.build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    events = list(graph.stream(state, config, stream_mode="updates"))
    gate = events[-1]["__interrupt__"][0].value
    assert {q["id"] for q in gate["questions"]} == {"residency", "technology_style"}
    events = list(graph.stream(Command(resume={"residency": "EU", "technology_style": "creative"}), config, stream_mode="updates"))
    gate = events[-1]["__interrupt__"][0].value
    assert gate["recommended"] == ["AWS"]
    assert gate["comparison_review"]["findings"]
    assert set(gate["provider_evidence"]) == {"AWS", "Azure", "GCP"}
    list(graph.stream(Command(resume={"provider": "Azure", "reason": "Existing expertise"}), config, stream_mode="updates"))
    result = graph.get_state(config).values
    assert result["provider"] == "Azure"
    assert result["override_reason"] == "Existing expertise"
    stored = json.loads((tmp_path / next(tmp_path.iterdir()).name / "requirements.json").read_text())
    assert stored["clarifications"]["residency"] == "EU"
    stored_result = json.loads((tmp_path / next(tmp_path.iterdir()).name / "result.json").read_text())
    assert stored_result["initial_evaluation"] == gate["initial_evaluation"]
    assert (tmp_path / next(tmp_path.iterdir()).name / "analysis.pdf").read_bytes().startswith(b"%PDF-")


def test_provider_recommendation_reflects_independent_challenge(tmp_path, monkeypatch):
    mock_integrations(monkeypatch)
    original_ask = agent.llm.ask

    def ask(skill, data, schema, secondary=False):
        if schema is Evaluation and "initial_evaluation" in data:
            assert data["comparison_review"]["findings"]
            revised = evaluation()
            for row in revised.matrix:
                row.gcp = 5
            return revised
        return original_ask(skill, data, schema, secondary=secondary)

    monkeypatch.setattr(agent.llm, "ask", ask)
    thread_id, state = new_session(ArchitectureRequest(business_problem="Run a resilient retail application", output_directory=str(tmp_path)))
    graph = agent.build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    list(graph.stream(state, config, stream_mode="updates"))
    events = list(graph.stream(Command(resume={"residency": "EU", "technology_style": "conventional"}), config, stream_mode="updates"))
    gate = events[-1]["__interrupt__"][0].value
    assert gate["recommended"] == ["GCP"]
    assert Evaluation.model_validate(gate["initial_evaluation"]).totals()["AWS"] == 4
    assert gate["totals"]["GCP"] == 5


def test_missing_evidence_and_provider_pricing_reach_both_reviews(tmp_path, monkeypatch):
    mock_integrations(monkeypatch)
    original_ask = agent.llm.ask
    calls = []

    def fake_ask(skill, data, schema, secondary=False):
        calls.append((schema, data, secondary))
        if schema is ProviderOpinion:
            return ProviderOpinion.model_validate({
                "summary": data["provider"], "assumptions": [], "limitations": [], "sources": [],
                "services": [{"service": "compute", "region": "region", "quantity": 1, "unit": "hours",
                              "pricing_search": data["provider"], "pricing_explanation": "assumption"}],
            })
        return original_ask(skill, data, schema, secondary=secondary)

    def fail_refresh():
        raise RuntimeError("Reference source unavailable")

    priced = []
    monkeypatch.setattr(agent.llm, "ask", fake_ask)
    monkeypatch.setattr(agent.references, "refresh", fail_refresh)
    monkeypatch.setattr(agent.evidence, "services", lambda provider, queries: {
        "items": [], "error": f"{provider} service data unavailable", "partial": True})
    monkeypatch.setattr(agent, "candidates", lambda provider, item: priced.append(provider) or {"status": "unavailable"})
    thread_id, state = new_session(ArchitectureRequest(business_problem="Run a resilient retail application", output_directory=str(tmp_path)))
    graph = agent.build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    list(graph.stream(state, config, stream_mode="updates"))
    events = list(graph.stream(Command(resume={"residency": "EU", "technology_style": "conventional"}), config, stream_mode="updates"))
    gate = events[-1]["__interrupt__"][0].value
    assert priced == ["AWS", "Azure", "GCP"]
    assert "Reference source unavailable" in gate["reference_status"]
    assert gate["provider_evidence"]["AWS"]["services"]["error"]
    assert gate["research_model"] == "research" and gate["review_model"] == "review"
    comparison = next(data for schema, data, secondary in calls if schema is Review and secondary)
    assert comparison["official_sources"] == {}
    assert comparison["provider_evidence"]["GCP"]["pricing"][0]["status"] == "unavailable"
    list(graph.stream(Command(resume={"provider": "AWS"}), config, stream_mode="updates"))
    reviews = [data for schema, data, secondary in calls if schema is Review and secondary]
    assert len(reviews) == 2 and reviews[1]["comparison_review"] == gate["comparison_review"]
    assert graph.get_state(config).values["review"]["findings"]


def test_diagram_retries_preserve_provider_approval(tmp_path, monkeypatch):
    mock_integrations(monkeypatch)
    attempts = []
    def render(provider, design, output):
        attempts.append(provider)
        if len(attempts) < 3:
            raise ValueError("invalid icon")
        return output / "architecture.png"
    monkeypatch.setattr(agent, "render_diagram", render)
    thread_id, state = new_session(ArchitectureRequest(business_problem="Run a resilient retail application", output_directory=str(tmp_path)))
    graph = agent.build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    list(graph.stream(state, config, stream_mode="updates"))
    list(graph.stream(Command(resume={"residency": "EU", "technology_style": "conventional"}), config, stream_mode="updates"))
    list(graph.stream(Command(resume={"provider": "AWS"}), config, stream_mode="updates"))
    assert attempts == ["AWS", "AWS", "AWS"]
    assert graph.get_state(config).values["review"]["findings"]


def test_web_sse_pause_resume_and_provider_gate(tmp_path, monkeypatch):
    from src.web import server

    class FakeBackend:
        def __init__(self, research, review):
            self.research, self.review = research, review

        def model_name(self, secondary=False):
            return self.review if secondary else self.research

    mock_integrations(monkeypatch)
    monkeypatch.setattr(server, "bridge_config", lambda: ("bridge", "token"))
    monkeypatch.setattr(server, "VSCodeBackend", FakeBackend)
    monkeypatch.setattr(server, "graph", agent.build_graph())
    client = TestClient(server.app, headers={"Authorization": "Bearer token"})
    response = client.post("/api/sessions", json={"business_problem": "A resilient retail application",
                                                  "output_directory": str(tmp_path),
                                                  "research_model": "research", "review_model": "review"})
    assert response.status_code == 200
    thread_id = response.json()["thread_id"]
    stream_url = f"/api/sessions/{thread_id}/stream"
    response = client.get(stream_url)
    assert "event: clarification_required" in response.text
    response = client.post(f"/api/sessions/{thread_id}/clarify",
                           json={"thread_id": thread_id, "answers": {"residency": "EU", "technology_style": "creative"}})
    assert response.status_code == 200
    gate = client.get(stream_url).text
    assert "event: provider_confirmation" in gate
    assert '"comparison_review"' in gate and '"provider_evidence"' in gate
    assert client.post(f"/api/sessions/{thread_id}/provider", json={"provider": "Azure"}).status_code == 400
    assert client.post(f"/api/sessions/{thread_id}/provider", json={"provider": "AWS"}).status_code == 200
    response = client.get(stream_url)
    assert "event: result" in response.text
    assert '"research_model": "research"' in response.text


def test_web_api_rejects_endpoint_mode_without_vscode_bridge(tmp_path, monkeypatch):
    from src.web import server

    monkeypatch.delenv("ARCHITECT_VSCODE_BRIDGE_URL", raising=False)
    monkeypatch.delenv("ARCHITECT_VSCODE_TOKEN", raising=False)
    monkeypatch.setenv("LLM_MODEL", "research")
    monkeypatch.setenv("LLM_API_KEY", "not-a-real-key")
    monkeypatch.setenv("REVIEW_LLM_MODEL", "review")
    monkeypatch.setenv("REVIEW_LLM_API_KEY", "not-a-real-key")
    response = TestClient(server.app).post("/api/sessions", json={
        "business_problem": "A resilient retail application", "output_directory": str(tmp_path),
    })
    assert response.status_code == 503
    assert "VS Code" in response.json()["detail"]
    assert not list(tmp_path.iterdir())


def test_web_vscode_models_follow_session_through_gates(tmp_path, monkeypatch):
    from src.web import server
    from src import llm

    mock_integrations(monkeypatch)
    original_ask = llm.ask
    observed = []

    class FakeBackend:
        def __init__(self, research, review):
            self.research, self.review = research, review

        def model_name(self, secondary=False):
            return self.review if secondary else self.research

    def ask(skill, data, schema, secondary=False):
        backend = llm._backend.get()
        observed.append(backend.model_name(secondary))
        return original_ask(skill, data, schema, secondary=secondary)

    monkeypatch.setattr(llm, "ask", ask)
    monkeypatch.setattr(server, "bridge_config", lambda: ("bridge", "token"))
    monkeypatch.setattr(server, "VSCodeBackend", FakeBackend)
    monkeypatch.setattr(server, "graph", agent.build_graph())
    monkeypatch.setattr(server, "generate_terraform",
                        lambda state: {"status": llm._backend.get().model_name(), "files": {}})
    client = TestClient(server.app, headers={"Authorization": "Bearer token"})
    response = client.post("/api/sessions", json={"business_problem": "A resilient retail application",
        "output_directory": str(tmp_path), "research_model": "vendor/research", "review_model": "vendor/review"})
    assert response.status_code == 200
    thread_id = response.json()["thread_id"]
    stream_url = f"/api/sessions/{thread_id}/stream"
    assert "event: clarification_required" in client.get(stream_url).text
    assert client.post(f"/api/sessions/{thread_id}/clarify", json={"thread_id": thread_id,
        "answers": {"residency": "EU", "technology_style": "creative"}}).status_code == 200
    assert "event: provider_confirmation" in client.get(stream_url).text
    assert client.post(f"/api/sessions/{thread_id}/provider", json={"provider": "AWS"}).status_code == 200
    result = client.get(stream_url).text
    assert "event: result" in result
    assert '"research_model": "vendor/research"' in result
    assert '"review_model": "vendor/review"' in result
    assert observed == ["vendor/research"] * 5 + ["vendor/review", "vendor/research", "vendor/research", "vendor/review"]
    assert client.post(f"/api/sessions/{thread_id}/terraform").json()["status"] == "vendor/research"
    assert llm._backend.get() is None


def test_vscode_model_selection_and_validation(monkeypatch):
    from src.web import vscode_backend

    monkeypatch.setattr(vscode_backend, "bridge_request", lambda path, payload=None: [
        {"key": "vendor/one"}, {"key": "vendor/two"}])
    with pytest.raises(ValueError, match="different"):
        vscode_backend.VSCodeBackend("vendor/one", "vendor/one")
    with pytest.raises(ValueError, match="no longer available"):
        vscode_backend.VSCodeBackend("vendor/one", "missing")
    backend = vscode_backend.VSCodeBackend("vendor/one", "vendor/two")
    assert backend.model_name(True) == "vendor/two"
    captured = []
    def completion(path, payload=None):
        captured.append(payload)
        return {"content": '{"requirements":"workload","residency_specified":true,'
                           '"technology_style_specified":true,"questions":[]}'}
    monkeypatch.setattr(vscode_backend, "bridge_request", completion)
    assert backend.ask("requirements", {"business_problem": "test"}, Discovery).requirements == "workload"
    assert captured[0]["model"] == "vendor/one"
    opinion = ProviderOpinion(summary="Preliminary", assumptions=[], limitations=[], sources=[], services=[])
    monkeypatch.setattr(vscode_backend, "bridge_request", lambda path, payload=None: {
        "content": f"```json\n{opinion.model_dump_json()}\n```"})
    assert backend.ask("specialist", {}, ProviderOpinion) == opinion
    monkeypatch.setattr(vscode_backend, "bridge_request", lambda path, payload=None: {"content": "{}"})
    monkeypatch.setattr(vscode_backend.time, "sleep", lambda delay: None)
    with pytest.raises(ValueError):
        backend.ask("requirements", {}, Discovery, secondary=True)


def test_vscode_bridge_rejects_non_loopback_url(monkeypatch):
    from src.web.vscode_backend import bridge_config

    monkeypatch.setenv("ARCHITECT_VSCODE_TOKEN", "token")
    monkeypatch.setenv("ARCHITECT_VSCODE_BRIDGE_URL", "http://127.0.0.1:1234@elsewhere/")
    with pytest.raises(RuntimeError, match="Invalid"):
        bridge_config()


def test_vscode_web_server_requires_bridge_token(monkeypatch):
    from src.web import server

    monkeypatch.setenv("ARCHITECT_VSCODE_TOKEN", "test-token")
    monkeypatch.setenv("ARCHITECT_VSCODE_BRIDGE_URL", "http://127.0.0.1:1234")
    monkeypatch.setattr(server, "bridge_request", lambda path: [])
    client = TestClient(server.app)
    assert client.get("/api/models").status_code == 403
    assert client.get("/api/models", headers={"Authorization": "Bearer test-token"}).status_code == 200
    assert client.get("/api/models", headers={"Authorization": "Bearer test-token",
                                              "Origin": "http://example.test"}).status_code == 403
    assert client.get("/", headers={"Authorization": "Bearer test-token"}).status_code == 404


def test_vscode_web_server_reports_invalid_bridge_configuration(monkeypatch):
    from src.web import server

    monkeypatch.setenv("ARCHITECT_VSCODE_TOKEN", "test-token")
    monkeypatch.delenv("ARCHITECT_VSCODE_BRIDGE_URL", raising=False)
    response = TestClient(server.app).get("/api/models")
    assert response.status_code == 503
    assert "configuration is invalid" in response.json()["detail"]


def test_default_output_and_utf8_requirements(tmp_path, monkeypatch):
    home = tmp_path / "user home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    request = ArchitectureRequest(business_problem="Serve customers in São Paulo reliably")
    _, state = new_session(request)
    output = Path(state["output_dir"])
    assert output.parent == (home / "agentic-cloud-architect").resolve()
    assert json.loads((output / "requirements.json").read_text(encoding="utf-8"))["business_problem"] == request.business_problem


def test_cli_help_with_current_python(tmp_path):
    launcher = Path(__file__).resolve().parents[1] / "architect.py"
    result = subprocess.run([sys.executable, str(launcher), "--help"], cwd=tmp_path,
                            capture_output=True, text=True, check=True)
    assert "fetch-services" in result.stdout
    assert "fetch-prices" in result.stdout


def test_mcp_workflow_gates(tmp_path, monkeypatch):
    from src import mcp_server

    mock_integrations(monkeypatch)
    bridge = mcp_server.ArchitectureSessions()
    monkeypatch.setattr(mcp_server, "sessions", bridge)
    monkeypatch.setattr(mcp_server, "generate_terraform", lambda state: {"status": "HCL parsed", "files": {}})
    request = ArchitectureRequest(business_problem="A resilient retail application", output_directory=str(tmp_path))
    with pytest.raises(ValueError, match="consent"):
        mcp_server.start_architecture(request, False)
    first = mcp_server.start_architecture(request, True)
    assert first["type"] == "clarification_required"
    session_id = first["session_id"]
    with pytest.raises(ValueError, match="every clarification"):
        mcp_server.answer_clarifications(session_id, {"residency": "EU"})
    gate = mcp_server.answer_clarifications(session_id, {"residency": "EU", "technology_style": "creative"})
    assert gate["type"] == "provider_confirmation"
    with pytest.raises(ValueError, match="confirmation"):
        mcp_server.confirm_provider(session_id, "AWS", False)
    with pytest.raises(ValueError, match="reason"):
        mcp_server.confirm_provider(session_id, "Azure", True)
    with pytest.raises(ValueError, match="Complete"):
        mcp_server.create_terraform(session_id, True)
    result = mcp_server.confirm_provider(session_id, "AWS", True)
    assert result["type"] == "result"
    assert result["research_model"] == "research"
    with pytest.raises(ValueError, match="consent"):
        mcp_server.create_terraform(session_id, False)
    assert mcp_server.create_terraform(session_id, True)["status"] == "HCL parsed"
    with pytest.raises(ValueError, match="Unknown session"):
        mcp_server.answer_clarifications("../bad", {})


def test_mcp_stdio_connection(tmp_path):
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    async def verify():
        launcher = Path(__file__).resolve().parents[1] / "architect.py"
        params = StdioServerParameters(command=sys.executable, args=[str(launcher), "mcp"],
                                       cwd=tmp_path, env=os.environ.copy())
        async with Client(params) as client:
            tools = await client.list_tools()
            assert {"architect_status", "start_architecture", "answer_clarifications",
                    "confirm_provider", "create_terraform"} <= {tool.name for tool in tools.tools}
            result = await client.call_tool("architect_status", {})
            assert not result.is_error
            assert result.structured_content == {"status": "ready", "server": "agentic-cloud-architect"}

    asyncio.run(verify())


def test_mcp_tool_calls_follow_real_protocol(tmp_path, monkeypatch):
    from mcp import Client
    from src import mcp_server

    mock_integrations(monkeypatch)
    monkeypatch.setattr(mcp_server, "sessions", mcp_server.ArchitectureSessions())

    async def verify():
        async with Client(mcp_server.mcp) as client:
            response = await client.call_tool("start_architecture", {
                "request": {"business_problem": "A resilient retail application", "output_directory": str(tmp_path)},
                "user_confirmed_data_sharing": True,
            })
            assert not response.is_error
            data = response.structured_content
            assert data["type"] == "clarification_required"
            session_id = data["session_id"]
            response = await client.call_tool("answer_clarifications", {
                "session_id": session_id, "answers": {"residency": "EU", "technology_style": "creative"},
            })
            assert response.structured_content["type"] == "provider_confirmation"
            response = await client.call_tool("confirm_provider", {
                "session_id": session_id, "provider": "AWS", "user_confirmed": False,
            })
            assert response.is_error
            response = await client.call_tool("confirm_provider", {
                "session_id": session_id, "provider": "AWS", "user_confirmed": True,
            })
            assert response.structured_content["type"] == "result"
            response = await client.call_tool("create_terraform", {"session_id": session_id, "user_confirmed": False})
            assert response.is_error

    asyncio.run(verify())


@pytest.mark.parametrize("same_model", [False, True])
@pytest.mark.parametrize("protocol_mode", ["auto", "legacy"])
def test_mcp_host_sampling_uses_reported_models(tmp_path, same_model, protocol_mode):
    from mcp import Client, types
    from mcp.client.stdio import StdioServerParameters

    calls = []
    root = Path(__file__).resolve().parents[1]
    script = """
import architect
architect.activate()
from src import agent, mcp_server
agent.references.refresh = lambda: None
agent.references.context = lambda: {}
agent.evidence.services = lambda provider, queries: {"items": [], "error": None}
agent.evidence.regions = lambda provider, queries: {"items": [], "error": None}
agent.render_diagram = lambda provider, design, output: output / "architecture.png"
pricing_calls = []
def candidates(provider, component):
    pricing_calls.append(component)
    return {"status": "unavailable", "call": len(pricing_calls)}
agent.candidates = candidates
agent.write_terraform = lambda files, output: {"status": "HCL parsed", "files": {}}
mcp_server.main()
"""
    env = os.environ.copy()
    for name in ("LLM_MODEL", "LLM_API_KEY", "REVIEW_LLM_MODEL", "REVIEW_LLM_API_KEY"):
        env.pop(name, None)

    async def sample(context, params):
        hint = params.model_preferences.hints[0].name
        calls.append(hint)
        if '"title": "Discovery"' in params.system_prompt:
            data = Discovery(requirements="workload", residency_specified=False,
                             technology_style_specified=False, questions=[]).model_dump()
        elif '"title": "Evaluation"' in params.system_prompt:
            data = evaluation().model_dump()
        elif '"title": "ProviderOpinion"' in params.system_prompt:
            data = ProviderOpinion(summary="Preliminary", assumptions=[], limitations=[], sources=[], services=[]).model_dump()
        elif '"title": "Design"' in params.system_prompt:
            data = {
                "summary": "Architecture", "framework_assessment": "Assessment", "sources": [],
                "components": [{"id": "app", "label": "App", "icon_module": "diagrams.aws.compute",
                                "icon_class": "EC2", "service": "EC2", "region": "us-east-1",
                                "quantity": 1, "unit": "Hrs", "pricing_search": "AmazonEC2",
                                "pricing_explanation": "hours"}], "edges": [],
            }
        elif '"title": "Review"' in params.system_prompt:
            data = Review(findings=["Review assumptions"], alternative="Alternative", limitations=[]).model_dump()
        elif '"title": "TerraformFiles"' in params.system_prompt:
            data = {"main_tf": "", "variables_tf": "", "outputs_tf": "", "versions_tf": ""}
        else:
            raise AssertionError("Unexpected schema")
        model = "research-actual" if hint == "research-preference" or same_model else "review-actual"
        text = json.dumps(data)
        if '"title": "ProviderOpinion"' in params.system_prompt:
            text = f"```json\n{text}\n```"
        return types.CreateMessageResult(role="assistant", model=model, stop_reason="endTurn",
                                         content=types.TextContent(type="text", text=text))

    async def verify():
        params = StdioServerParameters(command=sys.executable, args=["-c", script], cwd=root, env=env)
        async with Client(params, sampling_callback=sample, mode=protocol_mode) as client:
            response = await client.call_tool("start_architecture", {
                "request": {"business_problem": "A resilient retail application", "output_directory": str(tmp_path)},
                "user_confirmed_data_sharing": True, "model_source": "host",
                "research_model_hint": "research-preference", "review_model_hint": "review-preference",
            })
            assert not response.is_error, response
            assert response.structured_content["research_model"] == "research-actual"
            session_id = response.structured_content["session_id"]
            response = await client.call_tool("answer_clarifications", {
                "session_id": session_id, "answers": {"residency": "EU", "technology_style": "creative"},
            })
            if same_model:
                assert response.is_error
                assert "research model for review" in response.content[0].text
                assert not list(tmp_path.glob("*/result.json"))
                assert calls == ["research-preference"] * 5 + ["review-preference"]
                return
            assert not response.is_error, response
            response = await client.call_tool("confirm_provider", {
                "session_id": session_id, "provider": "AWS", "user_confirmed": True,
            })
            assert not response.is_error, response
            assert response.structured_content["research_model"] == "research-actual"
            assert response.structured_content["review_model"] == "review-actual"
            result_file = next(tmp_path.glob("*/result.json"))
            stored = json.loads(result_file.read_text(encoding="utf-8"))
            assert stored["research_model"] == "research-actual"
            assert stored["review_model"] == "review-actual"
            assert stored["costs"][0]["call"] == 1
            assert calls == ["research-preference"] * 5 + ["review-preference", "research-preference", "research-preference", "review-preference"]
            response = await client.call_tool("create_terraform", {
                "session_id": session_id, "user_confirmed": True,
            })
            assert not response.is_error, response
            assert response.structured_content["status"] == "HCL parsed"
            assert calls[-1] == "research-preference"

    asyncio.run(verify())


def test_mcp_host_sampling_requires_client_capability(tmp_path, monkeypatch):
    from mcp import Client
    from src import mcp_server

    monkeypatch.setattr(mcp_server, "sessions", mcp_server.ArchitectureSessions())

    async def verify():
        async with Client(mcp_server.mcp) as client:
            response = await client.call_tool("start_architecture", {
                "request": {"business_problem": "A resilient retail application", "output_directory": str(tmp_path)},
                "user_confirmed_data_sharing": True, "model_source": "host",
                "research_model_hint": "research", "review_model_hint": "review",
            })
            assert response.is_error
            assert "does not advertise sampling" in response.content[0].text
            assert not list(tmp_path.iterdir())

    asyncio.run(verify())


@pytest.mark.parametrize(("model", "text", "error"), [
    ("", "{}", "did not report the model"),
    ("research", "not JSON", "invalid Discovery JSON"),
])
def test_mcp_host_sampling_rejects_invalid_responses(tmp_path, monkeypatch, model, text, error):
    from mcp import Client, types
    from src import mcp_server

    monkeypatch.setattr(mcp_server, "sessions", mcp_server.ArchitectureSessions())

    async def sample(context, params):
        return types.CreateMessageResult(role="assistant", model=model,
                                         content=types.TextContent(type="text", text=text))

    async def verify():
        async with Client(mcp_server.mcp, sampling_callback=sample) as client:
            response = await client.call_tool("start_architecture", {
                "request": {"business_problem": "A resilient retail application", "output_directory": str(tmp_path)},
                "user_confirmed_data_sharing": True, "model_source": "host",
                "research_model_hint": "research", "review_model_hint": "review",
            })
            assert response.is_error
            assert error in response.content[0].text
            assert not list(tmp_path.glob("*/result.json"))

    asyncio.run(verify())


def test_mcp_sampling_continuation_rejects_changed_tool_arguments(tmp_path, monkeypatch):
    from mcp import Client, types
    from mcp.shared.exceptions import MCPError
    from src import mcp_server

    monkeypatch.setattr(mcp_server, "sessions", mcp_server.ArchitectureSessions())

    async def sample(context, params):
        raise AssertionError("This test handles the sampling response manually")

    async def verify():
        async with Client(mcp_server.mcp, sampling_callback=sample) as client:
            arguments = {
                "request": {"business_problem": "A resilient retail application", "output_directory": str(tmp_path)},
                "user_confirmed_data_sharing": True, "model_source": "host",
                "research_model_hint": "research", "review_model_hint": "review",
            }
            pending = await client.session.call_tool("start_architecture", arguments, allow_input_required=True)
            assert isinstance(pending, types.InputRequiredResult)
            result = types.CreateMessageResult(role="assistant", model="research",
                content=types.TextContent(type="text", text=json.dumps({
                    "requirements": "workload", "residency_specified": False,
                    "technology_style_specified": False, "questions": [],
                })))
            with pytest.raises(MCPError, match="Invalid or expired requestState"):
                await client.session.call_tool("start_architecture",
                    {**arguments, "review_model_hint": "changed"}, request_state=pending.request_state,
                    input_responses={"model": result}, allow_input_required=True)
            response = await client.session.call_tool("start_architecture", arguments, request_state=pending.request_state,
                input_responses={"model": result}, allow_input_required=True)
            assert not response.is_error
            assert response.structured_content["type"] == "clarification_required"

    asyncio.run(verify())
