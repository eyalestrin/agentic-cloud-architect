import json
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import llm, references
from .state import ArchitectureRequest, Design, Discovery, Evaluation, Question, Review, TerraformFiles, WorkflowState
from .tools.diagram_tool import render_diagram
from .tools.pricing import candidates
from .tools.terraform_tool import write_terraform


def save_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def extract(state: WorkflowState) -> dict:
    request = ArchitectureRequest.model_validate(state["request"])
    discovery = llm.ask("requirements", request.model_dump(), Discovery)
    required = []
    if not request.target_regions and not discovery.residency_specified:
        required.append(Question(id="residency", question="Are there data residency or deployment-region constraints?", placeholder="Regions, or none / unknown"))
    if not request.technology_style and not discovery.technology_style_specified:
        required.append(Question(id="technology_style", question="Should the architecture be conventional or creative?", placeholder="Conventional, creative, or no preference"))
    existing = {q.id for q in required}
    for question in discovery.questions:
        if question.id not in existing and len(required) < 4:
            required.append(question)
            existing.add(question.id)
    discovery.questions = required
    return {"discovery": discovery.model_dump()}


def clarify(state: WorkflowState) -> dict:
    questions = state["discovery"]["questions"]
    if not questions:
        return {"answers": {}}
    answers = interrupt({"type": "clarification_required", "questions": questions})
    expected = {q["id"] for q in questions}
    if not isinstance(answers, dict) or set(answers) != expected or any(not isinstance(v, str) or not v.strip() for v in answers.values()):
        raise ValueError("Provide a nonempty answer for every clarification question.")
    request = dict(state["request"])
    request["clarifications"] = {**request.get("clarifications", {}), **answers}
    save_json(Path(state["output_dir"]) / "requirements.json", request)
    return {"answers": answers}


def refresh_references(_state: WorkflowState) -> dict:
    references.refresh()
    return {}


def evaluate(state: WorkflowState) -> dict:
    evaluation = llm.ask("evaluation", {
        "request": state["request"], "discovery": state["discovery"], "answers": state.get("answers", {}),
        "official_sources": references.context(),
    }, Evaluation)
    return {"evaluation": evaluation.model_dump()}


def confirm(state: WorkflowState) -> dict:
    evaluation = Evaluation.model_validate(state["evaluation"])
    totals = evaluation.totals()
    winners = [provider for provider, score in totals.items() if score == max(totals.values())]
    answer = interrupt({"type": "provider_confirmation", "evaluation": evaluation.model_dump(),
                        "totals": totals, "recommended": winners})
    provider = answer.get("provider")
    reason = str(answer.get("reason", "")).strip()
    if provider not in totals:
        raise ValueError("Select AWS, Azure, or GCP.")
    if provider not in winners and not reason:
        raise ValueError("A justification is required when overriding the recommendation.")
    return {"provider": provider, "override_reason": reason}


def design(state: WorkflowState) -> dict:
    payload = {"requirements": state["request"], "answers": state.get("answers", {}),
               "evaluation": state["evaluation"], "approved_provider": state["provider"],
               "official_sources": references.context()}
    last_error = ""
    for _ in range(3):
        try:
            architecture = llm.ask("design", {**payload, "previous_diagram_error": last_error}, Design)
            path = render_diagram(state["provider"], architecture, Path(state["output_dir"]))
            return {"design": architecture.model_dump(), "diagram": str(path)}
        except (ValueError, ImportError, AttributeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
    raise RuntimeError(f"Unable to render a valid diagram after three attempts: {last_error}")


def price(state: WorkflowState) -> dict:
    architecture = Design.model_validate(state["design"])
    return {"costs": [candidates(state["provider"], component) for component in architecture.components]}


def review(state: WorkflowState) -> dict:
    costs = state["costs"]
    assessment = llm.ask("evaluation", {
        "task": "Independently critically review the evaluation and design against the same constraints. Identify unsupported claims, pricing and residency gaps, biases and alternatives; do not blindly endorse.",
        "requirements": state["request"], "answers": state.get("answers", {}),
        "evaluation": state["evaluation"], "provider": state["provider"], "design": state["design"],
        "pricing_evidence": costs, "official_sources": references.context(),
    }, Review, secondary=True)
    result = {
        "requirements": state["request"], "answers": state.get("answers", {}),
        "evaluation": state["evaluation"], "totals": Evaluation.model_validate(state["evaluation"]).totals(),
        "provider": state["provider"], "override_reason": state.get("override_reason", ""),
        "design": state["design"], "costs": costs, "review": assessment.model_dump(),
        "research_model": llm.model_name(), "review_model": llm.model_name(True),
    }
    save_json(Path(state["output_dir"]) / "result.json", result)
    return {"costs": costs, "review": assessment.model_dump()}


def build_graph():
    graph = StateGraph(WorkflowState)
    for name, function in (("extract_requirements", extract), ("clarify_constraints", clarify),
                           ("refresh_references", refresh_references), ("evaluate_waf", evaluate),
                           ("confirm_provider", confirm), ("design_architecture", design),
                           ("price_architecture", price), ("independent_review", review)):
        graph.add_node(name, function)
    graph.add_edge(START, "extract_requirements")
    graph.add_edge("extract_requirements", "clarify_constraints")
    graph.add_edge("clarify_constraints", "refresh_references")
    graph.add_edge("refresh_references", "evaluate_waf")
    graph.add_edge("evaluate_waf", "confirm_provider")
    graph.add_edge("confirm_provider", "design_architecture")
    graph.add_edge("design_architecture", "price_architecture")
    graph.add_edge("price_architecture", "independent_review")
    graph.add_edge("independent_review", END)
    return graph.compile(checkpointer=MemorySaver())


def generate_terraform(state: dict) -> dict:
    if not state.get("review"):
        raise ValueError("Finish the architecture review before generating Terraform.")
    error = ""
    for _ in range(3):
        try:
            files = llm.ask("terraform", {"requirements": state["request"], "answers": state.get("answers", {}),
                                          "design": state["design"], "provider": state["provider"],
                                          "independent_review": state["review"], "previous_error": error}, TerraformFiles)
            return write_terraform(files, Path(state["output_dir"]))
        except (ValueError, RuntimeError) as exc:
            error = f"{type(exc).__name__}: {exc}"
    raise RuntimeError(f"Terraform generation failed after three attempts: {error}")
