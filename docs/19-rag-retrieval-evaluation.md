# Offline RAG retrieval evaluation

The backend includes a small evaluator for source-level retrieval quality. It reports:

- **Precision@k** — relevant retrieved chunks divided by k.
- **Recall@k** — distinct relevant source files found in the top k divided by the number of labelled relevant source files.
- **Mean Reciprocal Rank (MRR)** — average reciprocal rank of the first retrieved chunk from a relevant source.

The evaluator uses each LangChain Document metadata source value and requires a labelled set of queries. It has no model, API-key, or vector-database dependency, so it can be tested deterministically.

Example:

```python
from langchain_core.documents import Document

from rag.evaluation import evaluate_retrieval

retrieved = {
    "What are the payment terms?": [
        Document(page_content="Net 45", metadata={"source": "supplier-policy.pdf"}),
        Document(page_content="Unrelated content", metadata={"source": "travel-policy.pdf"}),
    ]
}
relevant_sources = {
    "What are the payment terms?": {"supplier-policy.pdf"}
}

metrics = evaluate_retrieval(retrieved, relevant_sources, k=2)
print(metrics)
```

This is a **retrieval-only** metric. It does not establish that a generated answer is correct, grounded, complete, or safe. Evaluate answer quality separately with reviewed reference answers and human judgement before making production claims.
