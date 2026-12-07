import json
from collections.abc import Callable
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import llm, references
from .state import ArchitectureRequest, Design, Discovery, Evaluation, Provider, ProviderOpinion, Question, Review, TerraformFiles, WorkflowState
from .tools.diagram_tool import available_icons, render_diagram, resolve_icon_fallbacks
from .tools import evidence
from .tools.pricing import candidates
from .tools.report_tool import write_analysis_pdf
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
    try:
        references.refresh()
        return {"official_sources": references.context(), "reference_status": "Official indexes refreshed."}
    except (RuntimeError, OSError) as exc:
        return {"official_sources": {}, "reference_status": f"Reference refresh failed: {type(exc).__name__}: {exc}. No stale indexes used."}


def collect_services(provider: Provider) -> Callable[[WorkflowState], dict]:
    def run(state: WorkflowState) -> dict:
        opinion = ProviderOpinion.model_validate(state[f"{provider.lower()}_opinion"])
        return {f"{provider.lower()}_services": evidence.services(provider, opinion.services)}
    return run


def collect_regions(provider: Provider) -> Callable[[WorkflowState], dict]:
    def run(state: WorkflowState) -> dict:
        opinion = ProviderOpinion.model_validate(state[f"{provider.lower()}_opinion"])
        return {f"{provider.lower()}_regions": evidence.regions(provider, opinion.services)}
    return run


def specialist(provider: Provider) -> Callable[[WorkflowState], dict]:
    def run(state: WorkflowState) -> dict:
        key = provider.lower()
        opinion = llm.ask("specialist", {
            "provider": provider, "request": state["request"], "discovery": state["discovery"],
            "answers": state.get("answers", {}), "official_sources": state["official_sources"],
            "reference_status": state["reference_status"],
        }, ProviderOpinion)
        return {f"{key}_opinion": opinion.model_dump()}
    return run


def collect_prices(provider: Provider) -> Callable[[WorkflowState], dict]:
    def run(state: WorkflowState) -> dict:
        key = provider.lower()
        opinion = ProviderOpinion.model_validate(state[f"{key}_opinion"])
        prices = [candidates(provider, item) for item in opinion.services]
        if not prices:
            prices = [{"status": "No preliminary pricing queries were proposed; pricing evidence unavailable.",
                       "candidates": []}]
        return {f"{key}_prices": prices}
    return run


def provider_evidence(state: WorkflowState) -> dict:
    return {provider: {
        "services": state[f"{provider.lower()}_services"],
        "regions": state[f"{provider.lower()}_regions"],
        "opinion": state[f"{provider.lower()}_opinion"],
        "pricing": state[f"{provider.lower()}_prices"],
    } for provider in ("AWS", "Azure", "GCP")}


def evaluate(state: WorkflowState) -> dict:
    evaluation = llm.ask("evaluation", {
        "request": state["request"], "discovery": state["discovery"], "answers": state.get("answers", {}),
        "official_sources": state["official_sources"], "reference_status": state["reference_status"],
        "provider_evidence": provider_evidence(state),
    }, Evaluation)
    return {"evaluation": evaluation.model_dump()}


def review_comparison(state: WorkflowState) -> dict:
    assessment = llm.ask("evaluation", {
        "task": "Independently challenge the provider comparison, preliminary service choices, pricing and evidence before provider approval. Flag unsupported claims, bias and missing evidence.",
        "requirements": state["request"], "answers": state.get("answers", {}),
        "evaluation": state["evaluation"], "provider_evidence": provider_evidence(state),
        "official_sources": state["official_sources"], "reference_status": state["reference_status"],
    }, Review, secondary=True)
    return {"comparison_review": assessment.model_dump()}


def revise_comparison(state: WorkflowState) -> dict:
    initial = Evaluation.model_validate(state["evaluation"])
    revised = llm.ask("evaluation", {
        "task": "Reassess the normalized pillar comparison and each framework/provider assessment in light of the independent critique. Address each material finding in the rationale, justifications, assumptions or tradeoffs; explain disagreements and uncertainty. Preserve the original pillar weights exactly. Return the complete revised evaluation.",
        "request": state["request"], "discovery": state["discovery"], "answers": state.get("answers", {}),
        "initial_evaluation": initial.model_dump(), "comparison_review": state["comparison_review"],
        "provider_evidence": provider_evidence(state), "official_sources": state["official_sources"],
        "reference_status": state["reference_status"],
    }, Evaluation)
    if {row.pillar: row.weight for row in revised.matrix} != {row.pillar: row.weight for row in initial.matrix}:
        raise ValueError("The revised comparison changed the original pillar weights.")
    return {"initial_evaluation": initial.model_dump(), "evaluation": revised.model_dump()}


def confirm(state: WorkflowState) -> dict:
    evaluation = Evaluation.model_validate(state["evaluation"])
    totals = evaluation.totals()
    winners = [provider for provider, score in totals.items() if score == max(totals.values())]
    answer = interrupt({"type": "provider_confirmation", "evaluation": evaluation.model_dump(),
                        "initial_evaluation": state["initial_evaluation"],
                        "comparison_review": state["comparison_review"],
                        "provider_evidence": provider_evidence(state), "reference_status": state["reference_status"],
                        "research_model": llm.model_name(), "review_model": llm.model_name(True),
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
               "official_sources": state["official_sources"], "reference_status": state["reference_status"],
               "provider_evidence": provider_evidence(state)[state["provider"]],
               "comparison_review": state["comparison_review"],
               "available_diagram_icons": available_icons(state["provider"])}
    architecture = llm.ask("design", {**payload, "previous_diagram_error": state.get("diagram_error", "")}, Design)
    architecture, warnings = resolve_icon_fallbacks(state["provider"], architecture)
    return {"design": architecture.model_dump(), "diagram_warnings": warnings}


def diagram(state: WorkflowState) -> dict:
    try:
        path = render_diagram(state["provider"], Design.model_validate(state["design"]), Path(state["output_dir"]))
        return {"diagram": str(path), "diagram_error": ""}
    except (ValueError, ImportError, AttributeError) as exc:
        attempts = state.get("diagram_attempts", 0) + 1
        error = f"{type(exc).__name__}: {exc}"
        if attempts >= 3:
            raise RuntimeError(f"Unable to render a valid diagram after three attempts: {error}") from exc
        return {"diagram_error": error, "diagram_attempts": attempts}


def price(state: WorkflowState) -> dict:
    architecture = Design.model_validate(state["design"])
    return {"costs": [candidates(state["provider"], component) for component in architecture.components]}


def review(state: WorkflowState) -> dict:
    costs = state["costs"]
    assessment = llm.ask("evaluation", {
        "task": "Independently critically review the evaluation and design against the same constraints. Identify unsupported claims, pricing and residency gaps, biases and alternatives; do not blindly endorse.",
        "requirements": state["request"], "answers": state.get("answers", {}),
        "evaluation": state["evaluation"], "provider": state["provider"], "design": state["design"],
        "diagram_warnings": state.get("diagram_warnings", []),
        "pricing_evidence": costs, "official_sources": state["official_sources"],
        "reference_status": state["reference_status"], "provider_evidence": provider_evidence(state),
        "comparison_review": state["comparison_review"],
        "initial_evaluation": state["initial_evaluation"],
    }, Review, secondary=True)
    result = {
        "requirements": state["request"], "answers": state.get("answers", {}),
        "evaluation": state["evaluation"], "totals": Evaluation.model_validate(state["evaluation"]).totals(),
        "provider": state["provider"], "override_reason": state.get("override_reason", ""),
        "design": state["design"], "diagram_warnings": state.get("diagram_warnings", []),
        "costs": costs, "review": assessment.model_dump(),
        "provider_evidence": provider_evidence(state), "reference_status": state["reference_status"],
        "comparison_review": state["comparison_review"],
        "initial_evaluation": state["initial_evaluation"],
        "research_model": llm.model_name(), "review_model": llm.model_name(True),
    }
    report_path = write_analysis_pdf(result, Path(state["output_dir"]) / "analysis.pdf",
                                     Path(state["output_dir"]) / "architecture.png")
    save_json(Path(state["output_dir"]) / "result.json", result)
    return {"costs": costs, "review": assessment.model_dump(), "analysis_pdf": str(report_path)}


def build_graph():
    graph = StateGraph(WorkflowState)
    tasks = [("extract_requirements", extract), ("clarify_constraints", clarify),
             ("refresh_references", refresh_references)]
    providers: tuple[Provider, ...] = ("AWS", "Azure", "GCP")
    for provider in providers:
        tasks.extend([(f"{provider.lower()}_specialist", specialist(provider)),
                      (f"{provider.lower()}_services", collect_services(provider)),
                      (f"{provider.lower()}_regions", collect_regions(provider)),
                      (f"{provider.lower()}_pricing", collect_prices(provider))])
    tasks.extend([("evaluate_waf", evaluate), ("review_comparison", review_comparison),
                  ("revise_comparison", revise_comparison),
                  ("confirm_provider", confirm), ("design_architecture", design), ("render_diagram", diagram),
                  ("price_architecture", price), ("independent_review", review)])
    for name, function in tasks:
        graph.add_node(name, function)
    graph.add_edge(START, tasks[0][0])
    for (previous, _), (following, _) in zip(tasks, tasks[1:]):
        if previous != "render_diagram":
            graph.add_edge(previous, following)
    graph.add_conditional_edges("render_diagram",
                                lambda state: "design_architecture" if state.get("diagram_error") else "price_architecture",
                                ["design_architecture", "price_architecture"])
    graph.add_edge(tasks[-1][0], END)
    return graph.compile(checkpointer=MemorySaver()).with_config({"recursion_limit": 50})


def generate_terraform(state: dict) -> dict:
    if not state.get("review"):
        raise ValueError("Finish the architecture review before generating Terraform.")
    error = ""
    for _ in range(3):
        try:
            files = llm.ask("terraform", {"task": f"Act as the {state['provider']} Terraform specialist. Generate a draft only for the approved provider.",
                                          "requirements": state["request"], "answers": state.get("answers", {}),
                                          "design": state["design"], "provider": state["provider"],
                                          "independent_review": state["review"], "previous_error": error}, TerraformFiles)
            return write_terraform(files, Path(state["output_dir"]))
        except (ValueError, RuntimeError) as exc:
            error = f"{type(exc).__name__}: {exc}"
    raise RuntimeError(f"Terraform generation failed after three attempts: {error}")
