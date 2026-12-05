import json
import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langgraph.types import Command

from src import agent
from src.sessions import new_session, valid_thread_id
from src.state import ArchitectureRequest, Design, Discovery, Evaluation, Review, PILLARS


def evaluation():
    return Evaluation.model_validate({
        "matrix": [{"pillar": name, "weight": 1, "aws": 4, "azure": 3, "gcp": 2,
                    "justification": "Constraint-based assessment"} for name in PILLARS],
        "rationale": "AWS scores highest", "tradeoffs": "Review tradeoffs", "assumptions": [], "sources": [],
    })


def test_scoring_requires_all_pillars():
    score = evaluation()
    assert score.totals() == {"AWS": 4.0, "Azure": 3.0, "GCP": 2.0}
    invalid = score.model_dump()
    invalid["matrix"].pop()
    with pytest.raises(ValueError):
        Evaluation.model_validate(invalid)


def mock_integrations(monkeypatch):
    def fake_ask(skill, data, schema, secondary=False):
        if schema is Discovery:
            return Discovery(requirements="workload", residency_specified=False,
                             technology_style_specified=False, questions=[])
        if schema is Evaluation:
            return evaluation()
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
    list(graph.stream(Command(resume={"provider": "Azure", "reason": "Existing expertise"}), config, stream_mode="updates"))
    result = graph.get_state(config).values
    assert result["provider"] == "Azure"
    assert result["override_reason"] == "Existing expertise"
    stored = json.loads((tmp_path / next(tmp_path.iterdir()).name / "requirements.json").read_text())
    assert stored["clarifications"]["residency"] == "EU"
    assert (tmp_path / next(tmp_path.iterdir()).name / "result.json").exists()


def test_web_sse_pause_resume_and_provider_gate(tmp_path, monkeypatch):
    from src.web import server

    mock_integrations(monkeypatch)
    monkeypatch.setattr(server, "graph", agent.build_graph())
    client = TestClient(server.app)
    response = client.post("/api/sessions", json={"business_problem": "A resilient retail application",
                                                  "output_directory": str(tmp_path)})
    assert response.status_code == 200
    thread_id = response.json()["thread_id"]
    stream_url = f"/api/sessions/{thread_id}/stream"
    response = client.get(stream_url)
    assert "event: clarification_required" in response.text
    response = client.post(f"/api/sessions/{thread_id}/clarify",
                           json={"thread_id": thread_id, "answers": {"residency": "EU", "technology_style": "creative"}})
    assert response.status_code == 200
    assert "event: provider_confirmation" in client.get(stream_url).text
    assert client.post(f"/api/sessions/{thread_id}/provider", json={"provider": "Azure"}).status_code == 400
    assert client.post(f"/api/sessions/{thread_id}/provider", json={"provider": "AWS"}).status_code == 200
    response = client.get(stream_url)
    assert "event: result" in response.text
    assert '"research_model": "research"' in response.text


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
