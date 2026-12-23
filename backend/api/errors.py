"""Turn an unexpected failure into a safe HTTP answer.

Google's errors are useful to the visitor ("invalid key", "quota used up") but the raw text can
contain request details. So: recognise the common cases, never echo the key, and in public mode
log only the TYPE of the error, never its text (it may quote the visitor's documents).
"""
from fastapi import HTTPException

from config.settings import settings
from logger import GLOBAL_LOGGER as log
from rag.request_key import redact_key


def _status_code(exc: BaseException | None) -> int | None:
    """Find Google's HTTP status, looking through the exceptions LangChain wraps around it."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        code = getattr(exc, "code", None)
        if isinstance(code, int):
            return code
        exc = exc.__cause__ or exc.__context__
    return None


def to_http_error(exc: Exception, action: str) -> HTTPException:
    text = str(exc)
    code = _status_code(exc)

    if settings.is_public:
        log.error(f"{action} failed", error_type=type(exc).__name__, upstream_status=code)
    else:
        log.exception(f"{action} failed")

    if code == 401 or "API_KEY_INVALID" in text or "API key not valid" in text:
        return HTTPException(401, "Google rejected this Gemini API key. Check it, or create a new one in AI Studio.")
    if code == 403:
        return HTTPException(403, "This Gemini API key may not use the Gemini API. Check its restrictions in AI Studio.")
    if code == 429 or "RESOURCE_EXHAUSTED" in text:
        return HTTPException(429, "Your Gemini API key has reached its quota. Wait a minute and try again, "
                                  "or check your limits in AI Studio.")
    if code == 503:
        return HTTPException(503, "Gemini is overloaded right now. Try again in a moment.")
    if settings.is_public:
        return HTTPException(500, f"{action} failed. Please try again.")
    return HTTPException(500, redact_key(text))
