"""The shapes of the data that moves through the app."""

from typing import Literal

from pydantic import BaseModel, Field

Importance = Literal["must_have", "good_to_have"]
Verdict = Literal["met", "partly_met", "missing"]


class Requirement(BaseModel):
    text: str = Field(description="One requirement, in a short phrase close to the job post's wording")
    importance: Importance


class RequirementList(BaseModel):
    requirements: list[Requirement]


class ModelVerdict(BaseModel):
    """What the model claims. Nothing here is trusted until the quote is checked."""

    requirement_id: int
    verdict: Verdict
    line_number: int = Field(description="Number of the resume line used as proof, or 0 if missing")
    quote: str = Field(description="That whole resume line copied exactly, without its number, or empty if missing")
    reason: str = Field(description="One short sentence explaining the verdict")


class ModelVerdictList(BaseModel):
    verdicts: list[ModelVerdict]


class CheckedRequirement(BaseModel):
    """What the user sees, after the quote check."""

    text: str
    importance: Importance
    verdict: Verdict
    line_number: int | None
    proof: str | None
    reason: str
    first_quote_valid: bool | None  # None when the first answer gave no quote to check


class MatchResult(BaseModel):
    score: int | None
    resume_lines: list[str]
    items: list[CheckedRequirement]
    used_search: bool
