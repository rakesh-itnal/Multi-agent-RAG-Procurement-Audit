"""Text -> vector conversion, used both when indexing documents and when searching.

The SAME model must be used for indexing and for querying, so the model follows APP_MODE:

    local  -> gemini-embedding-001 through the Gemini API (only GOOGLE_API_KEY needed)
    cloud  -> text-embedding-005 through Vertex AI (Google Cloud credentials)

    public -> gemini-embedding-001 through the Gemini API, with the VISITOR's key (never cached)

All produce 768-dimensional vectors. In cloud mode that number is fixed by the
Vector Search index (see .github/workflows/deploy.yml).

LangChain v1 note: `VertexAIEmbeddings` is deprecated. `GoogleGenerativeAIEmbeddings`
covers both the Gemini API and Vertex AI (vertexai=True), so one class serves both modes.
"""
from functools import lru_cache

from langchain_google_genai import GoogleGenerativeAIEmbeddings

from config.settings import settings
from exceptions import ConfigurationError
from rag.request_key import current_request_key


def _gemini_embeddings(api_key: str) -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model=settings.local_embedding_model_name,
        google_api_key=api_key,
        output_dimensionality=settings.embedding_dimensions,
    )


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return _gemini_embeddings(current_request_key()) if settings.is_public else _server_embeddings()


@lru_cache(maxsize=1)
def _server_embeddings() -> GoogleGenerativeAIEmbeddings:
    if settings.is_cloud:
        if not settings.GCP_PROJECT:
            raise ConfigurationError("APP_MODE=cloud needs GCP_PROJECT_ID for Vertex AI embeddings.")
        return GoogleGenerativeAIEmbeddings(
            model=settings.embedding_model_name,
            vertexai=True,
            project=settings.GCP_PROJECT,
            location=settings.GCP_REGION,
            output_dimensionality=settings.embedding_dimensions,
        )

    if not settings.GOOGLE_API_KEY:
        raise ConfigurationError("APP_MODE=local needs GOOGLE_API_KEY in .env for embeddings.")
    return _gemini_embeddings(settings.GOOGLE_API_KEY)
