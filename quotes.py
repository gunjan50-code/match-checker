"""Check that a quote from the model is really a line in the resume."""

import re
import unicodedata


def normalise(text: str) -> str:
    """Ignore case, spacing and punctuation. Keep + # % so C, C++ and C# stay different."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c if c.isalnum() or c in "+#%" or unicodedata.category(c).startswith("M") else " " for c in text)
    return " ".join(text.split())


def split_lines(resume: str) -> list[str]:
    lines = [re.sub(r"\s+", " ", line).strip() for line in resume.splitlines()]
    return [line for line in lines if normalise(line)]


def find_line(quote: str, lines: list[str], suggested: int = 0) -> int | None:
    """Return the 1-based number of the line that equals the quote, or None.

    The whole line has to match. A fragment is refused because "experience with Docker"
    could be cut out of "no experience with Docker".
    """
    wanted = normalise(quote)
    if not wanted:
        return None
    matches = [number for number, line in enumerate(lines, 1) if normalise(line) == wanted]
    if suggested in matches:
        return suggested
    return matches[0] if matches else None
