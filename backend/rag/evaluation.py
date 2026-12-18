"""Small offline metrics for evaluating source-level RAG retrieval quality.

These metrics evaluate whether retrieval returns documents from expected sources.
They do not measure answer correctness, faithfulness, or factual accuracy.
"""

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from langchain_core.documents import Document


def evaluate_retrieval(
    retrieved_by_query: Mapping[str, Sequence[Document]],
    relevant_sources_by_query: Mapping[str, Collection[str]],
    *,
    k: int = 3,
) -> dict[str, Any]:
    """Calculate macro Precision@k, Recall@k and MRR over a labelled query set.

    Relevance is defined at the source-file level using Document.metadata["source"].
    Precision@k uses k as its denominator (even when fewer than k documents are
    returned); recall counts distinct relevant sources retrieved in the top k.
    """
    if k < 1:
        raise ValueError("k must be a positive integer.")

    retrieved_queries = set(retrieved_by_query)
    labelled_queries = set(relevant_sources_by_query)
    if not retrieved_queries or not labelled_queries:
        raise ValueError("At least one labelled query is required.")
    if retrieved_queries != labelled_queries:
        missing_results = sorted(labelled_queries - retrieved_queries)
        missing_labels = sorted(retrieved_queries - labelled_queries)
        raise ValueError(
            "Query keys must match between retrieved results and relevance labels. "
            f"Missing results: {missing_results}; missing labels: {missing_labels}."
        )

    per_query: dict[str, dict[str, float]] = {}
    for query, relevant_sources in relevant_sources_by_query.items():
        relevant = {source for source in relevant_sources if source}
        if not relevant:
            raise ValueError(f"Query '{query}' must have at least one relevant source.")

        top_documents = list(retrieved_by_query[query])[:k]
        ranked_sources = [doc.metadata.get("source") for doc in top_documents]
        relevant_hits = [source for source in ranked_sources if source in relevant]

        precision_at_k = len(relevant_hits) / k
        recall_at_k = len(set(relevant_hits)) / len(relevant)
        reciprocal_rank = next(
            (1.0 / rank for rank, source in enumerate(ranked_sources, start=1)
             if source in relevant),
            0.0,
        )
        per_query[query] = {
            "precision_at_k": precision_at_k,
            "recall_at_k": recall_at_k,
            "reciprocal_rank": reciprocal_rank,
        }

    query_count = len(per_query)
    return {
        "k": k,
        "query_count": query_count,
        "precision_at_k": sum(x["precision_at_k"] for x in per_query.values()) / query_count,
        "recall_at_k": sum(x["recall_at_k"] for x in per_query.values()) / query_count,
        "mean_reciprocal_rank": sum(x["reciprocal_rank"] for x in per_query.values()) / query_count,
        "per_query": per_query,
    }
