import json
from pathlib import Path

from checker import check_resume
from evals.metrics import measure, search_advice
from fakes import FakeLLM, requirements, verdicts
from quotes import split_lines
from search import find_candidates


def test_search_puts_the_closest_line_first():
    llm = FakeLLM([], {"Python": [1.0, 0.1]})
    reqs = requirements(("Python", "must_have")).requirements
    assert find_candidates(llm, reqs, ["Cooking", "Python scripts", "Running"], top_k=2) == {1: [2, 1]}


def test_check_with_search_sends_only_candidate_lines():
    lines = [f"Hobby {n}" for n in range(1, 8)] + ["Python scripts"]
    llm = FakeLLM(
        [requirements(("Python", "must_have")), verdicts((1, "met", 8, "Python scripts"))], {"Python": [1.0, 0.1]}
    )
    result = check_resume(llm, "\n".join(lines), "job", use_search=True)
    assert result.used_search and result.items[0].line_number == 8
    assert "8: Python scripts" in llm.prompts[1] and "7: Hobby 7" not in llm.prompts[1]


def test_metrics_on_a_hand_worked_example():
    rows = [
        {"label": "met", "verdict": "met", "first_quote_valid": True},
        {"label": "missing", "verdict": "met", "first_quote_valid": True},
        {"label": "partly_met", "verdict": "missing", "first_quote_valid": False},
        {"label": "missing", "verdict": "missing", "first_quote_valid": None},
    ]
    assert measure(rows) == {
        "requirements": 4, "verdict_accuracy": 0.5, "false_met_rate": 0.333, "first_quote_validity": 0.667,
    }


def test_search_is_not_recommended_when_false_met_rises():
    plain = {"verdict_accuracy": 0.8, "false_met_rate": 0.1}
    assert "Leave" in search_advice(plain, {"verdict_accuracy": 0.9, "false_met_rate": 0.2})
    assert "helped" in search_advice(plain, {"verdict_accuracy": 0.9, "false_met_rate": 0.1})


def test_eval_labels_are_well_formed():
    data = json.loads((Path(__file__).parent.parent / "evals" / "pairs.json").read_text(encoding="utf-8"))
    for pair in data["pairs"]:
        assert split_lines("\n".join(pair["resume"])) == pair["resume"]
        for item in pair["requirements"]:
            assert item["verdict"] in ("met", "partly_met", "missing")
            assert item["importance"] in ("must_have", "good_to_have")
