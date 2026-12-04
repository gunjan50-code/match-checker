"""The main pipeline: extract requirements, match them, check the quotes, score."""

from prompts import EXTRACT_SYSTEM, MATCH_SYSTEM, extract_prompt, match_prompt
from quotes import find_line, split_lines
from schemas import CheckedRequirement, MatchResult, ModelVerdict, ModelVerdictList, Requirement, RequirementList
from search import find_candidates

WEIGHTS = {"must_have": 2, "good_to_have": 1}
POINTS = {"met": 1.0, "partly_met": 0.5, "missing": 0.0}
NO_PROOF = "No real resume line was given as proof, so this is counted as missing."


def extract_requirements(llm, job_post: str) -> list[Requirement]:
    return llm.generate(EXTRACT_SYSTEM, extract_prompt(job_post), RequirementList).requirements


def verify(answer: ModelVerdict | None, requirement: Requirement, lines: list[str]) -> CheckedRequirement | None:
    """Turn a model answer into a checked one. None means it has to be retried."""
    if answer is None:
        return None
    number = None
    if answer.verdict != "missing":
        number = find_line(answer.quote, lines, answer.line_number)
        if number is None:
            return None
    return CheckedRequirement(
        text=requirement.text,
        importance=requirement.importance,
        verdict=answer.verdict,
        line_number=number,
        proof=lines[number - 1] if number else None,  # show the resume's own text, not the model's copy
        reason=answer.reason,
        first_quote_valid=None,
    )


def match_requirements(
    llm, requirements: list[Requirement], lines: list[str], candidates: dict[int, list[int]] | None = None
) -> list[CheckedRequirement]:
    waiting = dict(enumerate(requirements, 1))
    checked: dict[int, CheckedRequirement] = {}
    first_quote_valid: dict[int, bool] = {}

    for attempt in (1, 2):
        if not waiting:
            break
        prompt = match_prompt(waiting, lines, candidates, retry=attempt == 2)
        answers = {a.requirement_id: a for a in llm.generate(MATCH_SYSTEM, prompt, ModelVerdictList).verdicts}
        for req_id, requirement in list(waiting.items()):
            answer = answers.get(req_id)
            result = verify(answer, requirement, lines)
            if attempt == 1 and answer and answer.verdict != "missing":
                first_quote_valid[req_id] = result is not None
            if result:
                checked[req_id] = result
                del waiting[req_id]

    for req_id, requirement in waiting.items():
        checked[req_id] = CheckedRequirement(
            text=requirement.text, importance=requirement.importance, verdict="missing",
            line_number=None, proof=None, reason=NO_PROOF, first_quote_valid=None,
        )
    for req_id, valid in first_quote_valid.items():
        checked[req_id].first_quote_valid = valid
    return [checked[req_id] for req_id in sorted(checked)]


def score(items: list[CheckedRequirement]) -> int | None:
    """Share of the available points, 0 to 100. A must have counts double."""
    total = sum(WEIGHTS[item.importance] for item in items)
    if total == 0:
        return None
    earned = sum(WEIGHTS[item.importance] * POINTS[item.verdict] for item in items)
    return round(100 * earned / total)


def check_resume(llm, resume: str, job_post: str, use_search: bool = False) -> MatchResult:
    lines = split_lines(resume)
    if not lines:
        raise ValueError("The resume has no readable text.")
    requirements = extract_requirements(llm, job_post)
    if not requirements:
        raise ValueError("No requirements were found in the job post.")
    candidates = find_candidates(llm, requirements, lines) if use_search else None
    items = match_requirements(llm, requirements, lines, candidates)
    return MatchResult(score=score(items), resume_lines=lines, items=items, used_search=use_search)
