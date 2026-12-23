"""Document Q&A for public mode: the server computes, the visitor's browser remembers.

A public website has many visitors. One shared vector database would let anybody ask questions
about somebody else's PDFs, so in public mode the server stores nothing at all:

    1. extract_chunks()  PDF -> text chunks              -> back to the browser
    2. embed_texts()     chunks -> vectors               -> back to the browser, saved in IndexedDB
    3. search_vectors()  question -> 1..4 vectors        -> the BROWSER finds the closest chunks
    4. answer()          question + those chunks -> Gemini -> answer

The prompts and the three retrieval strategies are the same ones rag/retrieval.py uses.
"""
from typing import BinaryIO

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from pypdf import PdfReader

from exceptions import IngestionError
from logger import GLOBAL_LOGGER as log
from rag.data_ingestion import split_into_chunks
from rag.embeddings import get_embeddings
from rag.llm import get_llm
from rag.retrieval import ANSWER_PROMPT, compress, format_docs, with_rewrites

MAX_CHUNKS_PER_PDF = 2000  # about 700 dense pages

# How many chunks the browser should fetch for each search vector
CHUNKS_PER_VECTOR = {"similarity": 3, "multiquery": 3, "contextual": 10}


def extract_chunks(pdf: BinaryIO) -> dict:
    """Read a PDF and cut it up. Uses no Gemini calls."""
    try:
        reader = PdfReader(pdf)
        pages = [
            Document(page_content=page.extract_text() or "", metadata={"page": number})
            for number, page in enumerate(reader.pages, start=1)
        ]
    except Exception as exc:  # pypdf raises many different error types
        raise IngestionError("Could not read this PDF. It may be damaged or password-protected.") from exc

    chunks = [c for c in split_into_chunks(pages) if c.page_content.strip()]
    if len(chunks) > MAX_CHUNKS_PER_PDF:
        raise IngestionError(f"This PDF is too long ({len(chunks)} text chunks, the limit is {MAX_CHUNKS_PER_PDF}).")
    log.info("PDF extracted", pages=len(pages), chunks=len(chunks))
    return {
        "pages": len(pages),
        "chunks": [{"text": c.page_content, "page": c.metadata["page"]} for c in chunks],
    }


def _compact(vector: list[float]) -> list[float]:
    """Six decimals are plenty for cosine similarity and halve the response size."""
    return [round(x, 6) for x in vector]


def embed_texts(texts: list[str]) -> list[list[float]]:
    return [_compact(v) for v in get_embeddings().embed_documents(texts)]


def search_vectors(question: str, retriever_type: str) -> dict:
    """The vector(s) to search with, and how many chunks to take for each."""
    queries = with_rewrites(question) if retriever_type == "multiquery" else [question]
    embeddings = get_embeddings()
    return {
        "vectors": [_compact(embeddings.embed_query(q)) for q in queries],
        "chunks_per_vector": CHUNKS_PER_VECTOR[retriever_type],
    }


def answer(question: str, passages: list[Document], retriever_type: str) -> str:
    docs = compress(question, passages) if retriever_type == "contextual" else passages
    chain = ANSWER_PROMPT | get_llm() | StrOutputParser()
    return chain.invoke({"context": format_docs(docs), "input": question})
