"""Bring-your-own-key: the visitor's Gemini key, for exactly one request.

In public mode every visitor sends their own key in the `X-Gemini-Api-Key` header.
This middleware puts it in a ContextVar while the request runs and removes it afterwards.
A ContextVar is private to one request, so two visitors at the same time never see each
other's key. The key is never written to disk, logged or cached (see rag/llm.py).
"""
from config.settings import settings
from rag.request_key import reset_request_key, set_request_key

HEADER = b"x-gemini-api-key"
MAX_KEY_LENGTH = 512


def _clean(raw: bytes) -> str:
    """Return the key, or "" if it cannot be a key (a pasted sentence, control characters, ...)."""
    key = raw.decode("latin-1").strip()
    valid = 0 < len(key) <= MAX_KEY_LENGTH and key.isascii() and key.isprintable() and " " not in key
    return key if valid else ""


class GeminiKeyMiddleware:
    """Plain ASGI middleware (not BaseHTTPMiddleware), so set and reset run in the same context."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not settings.is_public:
            await self.app(scope, receive, send)
            return
        raw = next((value for name, value in scope["headers"] if name == HEADER), b"")
        token = set_request_key(_clean(raw))
        try:
            await self.app(scope, receive, send)
        finally:
            reset_request_key(token)
