"""Document endpoints for public mode. Nothing here saves anything (see rag/stateless.py).

    /api/public/check-key       - does this Gemini key work?
    /api/public/extract         - PDF -> text chunks
    /api/public/embed           - text chunks -> vectors
    /api/public/search-vectors  - question -> vector(s) for the browser to search with
    /api/public/answer          - question + the chunks the browser found -> answer
"""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from langchain_core.documents import Document

from api.errors import to_http_error
from api.public_schemas import (
    AnswerRequest,
    AnswerResponse,
    EmbedRequest,
    EmbedResponse,
    ExtractResponse,
    SearchVectorsRequest,
    SearchVectorsResponse,
)
from config.settings import settings
from exceptions import MeridianError
from rag import stateless
from rag.embeddings import get_embeddings
from rag.request_key import current_request_key

MAX_PDF_BYTES = 4 * 1024 * 1024  # Vercel refuses request bodies above 4.5 MB


def _public_mode_with_key() -> None:
    """These routes exist only in public mode, and only for visitors who brought a key."""
    if not settings.is_public:
        raise HTTPException(status_code=404, detail="Only available when APP_MODE=public.")
    current_request_key()


public_router = APIRouter(
    prefix="/api/public", tags=["Public mode"], dependencies=[Depends(_public_mode_with_key)]
)


def _run(action: str, function, *args):
    try:
        return function(*args)
    except MeridianError:
        raise  # handled in api/main.py
    except Exception as exc:
        raise to_http_error(exc, action) from None


@public_router.post("/check-key")
def check_key():
    """Embed one word: the cheapest call that proves the key works."""
    _run("Key check", lambda: get_embeddings().embed_query("hello"))
    return {"status": "ok"}


@public_router.post("/extract", response_model=ExtractResponse)
def extract(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Only PDF files are supported.")
    if (file.size or 0) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="This PDF is larger than 4 MB.")
    return _run("Reading the PDF", stateless.extract_chunks, file.file)


@public_router.post("/embed", response_model=EmbedResponse)
def embed(payload: EmbedRequest):
    return {"vectors": _run("Embedding", stateless.embed_texts, payload.texts)}


@public_router.post("/search-vectors", response_model=SearchVectorsResponse)
def search_vectors(payload: SearchVectorsRequest):
    return _run("Search", stateless.search_vectors, payload.query, payload.retriever_type)


@public_router.post("/answer", response_model=AnswerResponse)
def answer(payload: AnswerRequest):
    docs = [Document(page_content=p.text, metadata={"source": p.source}) for p in payload.passages]
    return {"answer": _run("Answering", stateless.answer, payload.query, docs, payload.retriever_type)}
