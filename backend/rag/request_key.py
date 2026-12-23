"""Holds the Gemini key of the request that is running right now (public mode only)."""
from contextvars import ContextVar, Token

from exceptions import MissingApiKeyError

_request_key: ContextVar[str] = ContextVar("gemini_request_key", default="")


def set_request_key(key: str) -> Token:
    return _request_key.set(key)


def reset_request_key(token: Token) -> None:
    _request_key.reset(token)


def current_request_key() -> str:
    """The visitor's key. Raises instead of falling back to a server key: the visitor always pays."""
    key = _request_key.get()
    if not key:
        raise MissingApiKeyError("Add your own Gemini API key first (the key button in the sidebar).")
    return key


def redact_key(text: str) -> str:
    """Remove the visitor's key from a message before it is shown or logged."""
    key = _request_key.get()
    return text.replace(key, "[redacted]") if key else text
