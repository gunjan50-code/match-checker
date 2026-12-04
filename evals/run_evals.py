"""Run the checker on the labelled pairs with the real Gemini model.

    python evals/run_evals.py            compare without and with embedding search
    python evals/run_evals.py --no-search   only the version without search (fewer calls)
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from checker import match_requirements
from evals.metrics import measure, search_advice
from llm import EMBEDDING_MODEL, MODEL, GeminiClient, LLMError, MissingKeyError
from quotes import split_lines
from schemas import Requirement
from search import find_candidates


TRIES = 4


def run_pair(llm, pair: dict, use_search: bool) -> list[dict]:
    lines = split_lines("\n".join(pair["resume"]))
    requirements = [Requirement(text=r["text"], importance=r["importance"]) for r in pair["requirements"]]
    candidates = find_candidates(llm, requirements, lines) if use_search else None
    items = match_requirements(llm, requirements, lines, candidates)
    return [
        {"pair": pair["name"], "requirement": item.text, "label": labelled["verdict"], "verdict": item.verdict,
         "first_quote_valid": item.first_quote_valid, "proof": item.proof, "reason": item.reason}
        for labelled, item in zip(pair["requirements"], items)
    ]


def run_pair_with_retries(llm, pair: dict, use_search: bool) -> list[dict]:
    """Retry only when a call fails. A finished answer is never asked for again."""
    for attempt in range(1, TRIES + 1):
        try:
            return run_pair(llm, pair, use_search)
        except LLMError as exc:
            if attempt == TRIES:
                sys.exit(f"Stopped, no results saved: {exc}. If it is a rate limit, try again later.")
            print(f"  {exc}. Waiting 30 seconds, then trying again.", flush=True)
            time.sleep(30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-search", action="store_true")
    parser.add_argument("--pause", type=float, default=5, help="seconds between pairs, to respect free limits")
    args = parser.parse_args()

    data = json.loads((HERE / "pairs.json").read_text(encoding="utf-8"))
    try:
        llm = GeminiClient()
    except MissingKeyError as exc:
        sys.exit(f"{exc}. These numbers only mean something with the real model, so nothing was run.")

    rows, summary = {}, {}
    for mode in ["plain"] if args.no_search else ["plain", "search"]:
        rows[mode] = []
        for pair in data["pairs"]:
            started = time.time()
            rows[mode] += run_pair_with_retries(llm, pair, mode == "search")
            print(f"{mode}: {pair['name']} ({time.time() - started:.0f} seconds)", flush=True)
            time.sleep(args.pause)
        summary[mode] = measure(rows[mode])

    report = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "model": MODEL,
        "embedding_model": None if args.no_search else EMBEDDING_MODEL,
        "labels_status": data["labels_status"],
        "summary": summary,
        "rows": rows,
    }
    folder = HERE / "results"
    folder.mkdir(exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    for mode, numbers in summary.items():
        print(f"\n{mode}")
        for name, value in numbers.items():
            print(f"  {name}: {value}")
        for row in rows[mode]:
            if row["verdict"] != row["label"]:
                print(f"  wrong: {row['pair']} / {row['requirement']}: label {row['label']}, got {row['verdict']}")
    if "search" in summary:
        print("\n" + search_advice(summary["plain"], summary["search"]))
    if data["labels_status"] != "reviewed":
        print("\nWARNING: the labels are still drafts. Review evals/pairs.json before you quote these numbers.")
    print(f"\nSaved to {path}")


if __name__ == "__main__":
    main()
