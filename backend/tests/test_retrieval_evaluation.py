import pytest
from langchain_core.documents import Document

from rag.evaluation import evaluate_retrieval


def document(source: str) -> Document:
    return Document(page_content="retrieved text", metadata={"source": source})


def test_evaluate_retrieval_reports_precision_recall_and_mrr():
    retrieved = {
        "revenue": [document("finance.pdf"), document("unrelated.pdf"), document("tax.pdf")],
        "payment terms": [document("unrelated.pdf"), document("payments.pdf"), document("other.pdf")],
    }
    relevant = {
        "revenue": {"finance.pdf", "tax.pdf"},
        "payment terms": {"payments.pdf"},
    }

    result = evaluate_retrieval(retrieved, relevant, k=3)

    assert result["query_count"] == 2
    assert result["precision_at_k"] == pytest.approx(0.5)
    assert result["recall_at_k"] == pytest.approx(1.0)
    assert result["mean_reciprocal_rank"] == pytest.approx(0.75)
    assert result["per_query"]["payment terms"]["reciprocal_rank"] == pytest.approx(0.5)


def test_evaluate_retrieval_counts_distinct_sources_for_recall():
    retrieved = {"query": [document("policy.pdf"), document("policy.pdf"), document("other.pdf")]}
    relevant = {"query": {"policy.pdf", "tax.pdf"}}

    result = evaluate_retrieval(retrieved, relevant, k=3)

    assert result["precision_at_k"] == pytest.approx(2 / 3)
    assert result["recall_at_k"] == pytest.approx(1 / 2)
    assert result["mean_reciprocal_rank"] == pytest.approx(1.0)


def test_evaluate_retrieval_rejects_nonpositive_k():
    with pytest.raises(ValueError, match="positive integer"):
        evaluate_retrieval({"query": []}, {"query": {"source.pdf"}}, k=0)


def test_evaluate_retrieval_requires_matching_query_labels():
    with pytest.raises(ValueError, match="Query keys must match"):
        evaluate_retrieval({"one": []}, {"two": {"source.pdf"}}, k=3)


def test_evaluate_retrieval_requires_at_least_one_relevant_source():
    with pytest.raises(ValueError, match="at least one relevant source"):
        evaluate_retrieval({"query": []}, {"query": set()}, k=3)
