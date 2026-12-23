"""Entry point on Vercel (see vercel.json). Always public mode, whatever the dashboard says.

A server-side Gemini key is not needed here, and is removed if somebody adds one by mistake,
so visitors can never spend the site owner's quota.
"""
import os

os.environ["APP_MODE"] = "public"
os.environ["ENVIRONMENT"] = "production"
# The Gemini client already retries 6 times; retrying on top of that would pass Vercel's 5-minute limit
os.environ.setdefault("AGENT_MAX_RETRIES", "0")
for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY"):
    os.environ.pop(name, None)

from api.main import app  # noqa: E402  (the environment must be set before settings are read)

__all__ = ["app"]
