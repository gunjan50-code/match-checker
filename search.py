"""Pick the resume lines closest in meaning to each requirement."""

import numpy as np

from schemas import Requirement

TOP_K = 5


def rank_lines(requirement_vectors: np.ndarray, line_vectors: np.ndarray, top_k: int) -> list[list[int]]:
    """Cosine similarity, best first. Returns 1-based line numbers for each requirement."""
    a = requirement_vectors / np.linalg.norm(requirement_vectors, axis=1, keepdims=True)
    b = line_vectors / np.linalg.norm(line_vectors, axis=1, keepdims=True)
    order = np.argsort(-(a @ b.T), axis=1, kind="stable")[:, :top_k]
    return (order + 1).tolist()


def find_candidates(
    llm, requirements: list[Requirement], lines: list[str], top_k: int = TOP_K
) -> dict[int, list[int]]:
    # These prefixes are the format Google's docs give for search with gemini-embedding-2.
    queries = [f"task: search result | query: {r.text}" for r in requirements]
    documents = [f"title: none | text: {line}" for line in lines]
    vectors = np.array(llm.embed(queries + documents))
    ranked = rank_lines(vectors[: len(queries)], vectors[len(queries) :], top_k)
    return dict(enumerate(ranked, 1))
