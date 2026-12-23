"""The LLM used by both the RAG chain and the agents.

Gemini is called through the Gemini API with an API key. Whose key depends on APP_MODE:
  * local  - yours, from .env (GOOGLE_API_KEY)
  * cloud  - yours, injected by Cloud Run from Secret Manager
  * public - the VISITOR's, sent with each request. The server's own key is never used,
             and the model object is never cached, because a cached one would carry one
             visitor's key into the next visitor's request.
Embeddings (rag/embeddings.py) follow the same rule.
"""
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from config.settings import settings
from exceptions import ConfigurationError
from rag.request_key import current_request_key


def _build(api_key: str) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.llm_model_name,
        google_api_key=api_key,
        temperature=settings.llm_temperature,
    )


@lru_cache(maxsize=1)
def _server_llm() -> ChatGoogleGenerativeAI:
    """Create the chat model on first use (not at import time) and reuse it afterwards."""
    if not settings.GOOGLE_API_KEY:
        raise ConfigurationError("GOOGLE_API_KEY is empty. Add it to .env (https://aistudio.google.com/apikey).")
    return _build(settings.GOOGLE_API_KEY)


def get_llm() -> ChatGoogleGenerativeAI:
    return _build(current_request_key()) if settings.is_public else _server_llm()


def extract_text(content) -> str:
    """Gemini may return a list of content blocks, e.g. [{'type': 'text', 'text': '...'}]; join the text."""
    if isinstance(content, list):
        return "\n".join(
            block.get("text", "") for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return content
