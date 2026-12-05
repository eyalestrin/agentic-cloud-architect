from pydantic import BaseModel

from ..state import ArchitectureRequest

__all__ = ["ArchitectureRequest", "ClarificationResponse", "ProviderResponse"]


class ClarificationResponse(BaseModel):
    thread_id: str
    answers: dict[str, str]


class ProviderResponse(BaseModel):
    provider: str
    reason: str = ""


class WebArchitectureRequest(ArchitectureRequest):
    research_model: str = ""
    review_model: str = ""
