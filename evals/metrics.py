"""Count how often the checker agrees with the labels."""


def rate(top: int, bottom: int) -> float | None:
    return round(top / bottom, 3) if bottom else None


def measure(rows: list[dict]) -> dict:
    """Each row has label, verdict and first_quote_valid."""
    not_met = [r for r in rows if r["label"] != "met"]
    quoted = [r for r in rows if r["first_quote_valid"] is not None]
    return {
        "requirements": len(rows),
        "verdict_accuracy": rate(sum(r["verdict"] == r["label"] for r in rows), len(rows)),
        # Of the requirements that are not really met, how many did we call met?
        "false_met_rate": rate(sum(r["verdict"] == "met" for r in not_met), len(not_met)),
        # Measured on the first answer. After the check, every quote left is real by design.
        "first_quote_validity": rate(sum(r["first_quote_valid"] for r in quoted), len(quoted)),
    }


def search_advice(plain: dict, search: dict) -> str:
    """Search stays only if it is no worse on both numbers that matter."""
    accuracy = search["verdict_accuracy"] - plain["verdict_accuracy"]
    false_met = (search["false_met_rate"] or 0) - (plain["false_met_rate"] or 0)
    if accuracy < 0 or false_met > 0:
        return "Search was worse on accuracy or false met rate. Leave USE_SEARCH off."
    if accuracy == 0 and false_met == 0:
        return "Search made no difference. It is safe to use, but it adds an extra API call."
    return "Search helped. You can set USE_SEARCH=1."
