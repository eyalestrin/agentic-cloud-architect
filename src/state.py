from typing import Literal, TypedDict

from pydantic import BaseModel, Field, model_validator

Provider = Literal["AWS", "Azure", "GCP"]
PILLARS = (
    "Operational Excellence", "Security", "Reliability",
    "Performance Efficiency", "Cost Optimization", "Sustainability",
)


class ArchitectureRequest(BaseModel):
    business_problem: str = Field(min_length=20, max_length=20000)
    target_regions: list[str] = Field(default_factory=list)
    compliance_frameworks: list[str] = Field(default_factory=list)
    availability_rto_rpo: str = ""
    monthly_budget_usd: str = ""
    existing_constraints: str = ""
    preferred_cloud_hint: str = "Unbiased (Evaluate AWS, Azure, GCP)"
    technology_style: str = ""
    output_directory: str = ""
    clarifications: dict[str, str] = Field(default_factory=dict)


class Question(BaseModel):
    id: str
    question: str
    placeholder: str = ""


class Discovery(BaseModel):
    requirements: str
    residency_specified: bool
    technology_style_specified: bool
    questions: list[Question] = Field(max_length=4)


class PillarScore(BaseModel):
    pillar: str
    weight: float = Field(gt=0)
    aws: int = Field(ge=1, le=5)
    azure: int = Field(ge=1, le=5)
    gcp: int = Field(ge=1, le=5)
    justification: str


class FrameworkProviderScore(BaseModel):
    score: int | None = Field(ge=1, le=5)
    justification: str


class FrameworkAssessment(BaseModel):
    framework: Provider
    aws: FrameworkProviderScore
    azure: FrameworkProviderScore
    gcp: FrameworkProviderScore


class Evaluation(BaseModel):
    matrix: list[PillarScore]
    framework_assessments: list[FrameworkAssessment]
    rationale: str
    tradeoffs: str
    assumptions: list[str]
    sources: list[str]

    @model_validator(mode="after")
    def all_pillars_once(self):
        if len(self.matrix) != len(PILLARS) or {s.pillar for s in self.matrix} != set(PILLARS):
            raise ValueError("The evaluation must include each of the six pillars exactly once")
        if (len(self.framework_assessments) != 3
                or {item.framework for item in self.framework_assessments} != {"AWS", "Azure", "GCP"}):
            raise ValueError("The evaluation must include AWS, Azure and GCP frameworks exactly once")
        return self

    def totals(self) -> dict[str, float]:
        total_weight = sum(row.weight for row in self.matrix)
        return {
            provider: round(sum(getattr(row, provider.lower()) * row.weight for row in self.matrix) / total_weight, 3)
            for provider in ("AWS", "Azure", "GCP")
        }


class Component(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,60}$")
    label: str = Field(min_length=1, max_length=150)
    icon_module: str
    icon_class: str
    service: str
    region: str
    quantity: float = Field(ge=0)
    unit: str
    pricing_search: str
    pricing_explanation: str


class Edge(BaseModel):
    source: str
    target: str
    label: str = ""


class Design(BaseModel):
    summary: str
    components: list[Component] = Field(min_length=1, max_length=30)
    edges: list[Edge] = Field(max_length=100)
    framework_assessment: str
    sources: list[str]

    @model_validator(mode="after")
    def valid_edges(self):
        ids = [component.id for component in self.components]
        if len(ids) != len(set(ids)) or any(e.source not in ids or e.target not in ids for e in self.edges):
            raise ValueError("Component IDs must be unique and edge endpoints must exist")
        return self


class Review(BaseModel):
    findings: list[str]
    alternative: str
    limitations: list[str]


class PriceRequest(BaseModel):
    service: str = Field(min_length=1, max_length=200)
    region: str = Field(min_length=1, max_length=100)
    quantity: float = Field(ge=0)
    unit: str = Field(min_length=1, max_length=100)
    pricing_search: str = Field(min_length=1, max_length=200)
    pricing_explanation: str = Field(min_length=1, max_length=500)


class ProviderOpinion(BaseModel):
    summary: str
    assumptions: list[str]
    limitations: list[str]
    sources: list[str]
    services: list[PriceRequest] = Field(max_length=5)


class TerraformFiles(BaseModel):
    main_tf: str
    variables_tf: str
    outputs_tf: str
    versions_tf: str


class WorkflowState(TypedDict, total=False):
    request: dict
    output_dir: str
    discovery: dict
    answers: dict
    evaluation: dict
    initial_evaluation: dict
    provider: Provider
    override_reason: str
    design: dict
    costs: list
    review: dict
    diagram: str
    diagram_warnings: list[str]
    terraform_result: dict
    analysis_pdf: str
    official_sources: dict
    reference_status: str
    aws_services: dict
    azure_services: dict
    gcp_services: dict
    aws_regions: dict
    azure_regions: dict
    gcp_regions: dict
    aws_opinion: dict
    azure_opinion: dict
    gcp_opinion: dict
    aws_prices: list
    azure_prices: list
    gcp_prices: list
    comparison_review: dict
    diagram_error: str
    diagram_attempts: int
