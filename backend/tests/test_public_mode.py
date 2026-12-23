"""Public mode (APP_MODE=public): visitors use their own Gemini key and the server keeps nothing."""
import logging
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from api.main import app
from config.settings import settings
from rag import llm, stateless

BACKEND = Path(__file__).resolve().parents[1]
SAMPLE_PDF = BACKEND.parent / "sample_docs" / "aldermoor_annual_report_fy2024.pdf"
KEY = {"X-Gemini-Api-Key": "visitor-key-one"}

client = TestClient(app)


class EchoKeyModel(BaseChatModel):
    """Answers with the API key it was built with. As an agent, it calls its first tool once."""

    api_key: str
    tool_name: str = ""

    @property
    def _llm_type(self) -> str:
        return "echo-key"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"tool_name": tools[0].name})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        args = {
            "check_sanctions_list": {"vendor_name": "Takumi"},
            "calculate_cross_border_tax": {"amount": 10.0, "origin": "JP", "destination": "DE"},
            "categorize_expense": {"amount": 10.0, "item_description": "PLC"},
        }
        if isinstance(messages[-1], ToolMessage):
            message = AIMessage(content=f"agent={self.api_key} tool=({messages[-1].text})")
        elif self.tool_name:
            message = AIMessage(content="", tool_calls=[
                {"name": self.tool_name, "args": args[self.tool_name], "id": "1"}])
        else:
            message = AIMessage(content=f"key={self.api_key}")
        return ChatResult(generations=[ChatGeneration(message=message)])


class FailingModel(EchoKeyModel):
    code: int

    def _generate(self, *args, **kwargs):
        error = RuntimeError(f"upstream said no to {self.api_key} about SECRET-VENDOR")
        error.code = self.code
        raise error


@pytest.fixture(autouse=True)
def public_mode(monkeypatch):
    monkeypatch.setattr(settings, "app_mode", "public")
    monkeypatch.setattr(settings, "agent_max_retries", 0)


@pytest.fixture
def echo_model(monkeypatch):
    monkeypatch.setattr(llm, "_build", lambda api_key: EchoKeyModel(api_key=api_key))


@pytest.mark.parametrize("headers", [{}, {"X-Gemini-Api-Key": "  "}, {"X-Gemini-Api-Key": "not a key"}])
def test_no_visitor_key_means_401_even_though_the_server_has_a_key(headers, echo_model):
    assert settings.GOOGLE_API_KEY  # set by conftest.py; it must never be used here
    assert client.post("/api/agent/audit", json={"request_text": "x"}, headers=headers).status_code == 401
    assert client.post("/api/public/embed", json={"texts": ["x"]}, headers=headers).status_code == 401


def test_simultaneous_visitors_never_share_a_key(echo_model):
    """Runs whole audits side by side, including the tools, which run in their own threads."""
    def audit(number):
        key = f"visitor-{number}-key"
        res = client.post("/api/agent/audit", json={"request_text": "buy"}, headers={"X-Gemini-Api-Key": key})
        assert res.status_code == 200, res.text
        return key, res.text

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(audit, range(16)))
    keys = [key for key, _ in results]
    for key, body in results:
        assert body.count(key) >= 6  # three agents, their tools, and the CFO step
        assert not any(other in body for other in keys if other != key)


def test_shared_document_store_is_switched_off():
    pdf = {"files": ("a.pdf", b"%PDF", "application/pdf")}
    assert client.post("/api/rag/upload", files=pdf, headers=KEY).status_code == 404
    assert client.post("/api/rag/ask", json={"query": "x"}, headers=KEY).status_code == 404
    assert client.post("/api/rag/ingest", headers=KEY).status_code == 404
    assert client.get("/api/rag/uploads", headers=KEY).status_code == 404


def test_public_routes_do_not_exist_in_local_mode(monkeypatch):
    monkeypatch.setattr(settings, "app_mode", "local")
    assert client.post("/api/public/embed", json={"texts": ["x"]}, headers=KEY).status_code == 404


def test_status_tells_strangers_nothing_about_the_server():
    assert set(client.get("/api/status").json()) == {"mode", "backend", "models"}


@pytest.mark.parametrize("retriever_type", ["similarity", "contextual"])
def test_document_round_trip_without_storing_anything(monkeypatch, echo_model, retriever_type):
    monkeypatch.setattr(stateless, "get_embeddings", lambda: DeterministicFakeEmbedding(size=768))
    with SAMPLE_PDF.open("rb") as f:
        extracted = client.post("/api/public/extract", files={"file": ("a.pdf", f)}, headers=KEY).json()
    assert extracted["pages"] >= 1 and extracted["chunks"]

    texts = [c["text"] for c in extracted["chunks"]]
    vectors = client.post("/api/public/embed", json={"texts": texts}, headers=KEY).json()["vectors"]
    assert len(vectors) == len(texts) and len(vectors[0]) == 768

    question = {"query": "What is the revenue?", "retriever_type": retriever_type}
    search = client.post("/api/public/search-vectors", json=question, headers=KEY).json()
    assert len(search["vectors"]) == 1

    passages = [{"text": t, "source": "a.pdf"} for t in texts[:search["chunks_per_vector"]]]
    res = client.post("/api/public/answer", json={**question, "passages": passages}, headers=KEY)
    assert res.json() == {"answer": "key=visitor-key-one"}


def test_unreadable_or_oversized_pdf_is_refused():
    bad = client.post("/api/public/extract", files={"file": ("a.pdf", b"not a pdf")}, headers=KEY)
    assert bad.status_code == 422
    big = client.post("/api/public/extract", files={"file": ("a.pdf", b"0" * (4 * 1024 * 1024 + 1))}, headers=KEY)
    assert big.status_code == 413


@pytest.mark.parametrize("upstream, expected", [(401, 401), (403, 403), (429, 429), (503, 503), (418, 500)])
def test_gemini_errors_are_clear_and_leak_nothing(monkeypatch, caplog, upstream, expected):
    monkeypatch.setattr(llm, "_build", lambda api_key: FailingModel(api_key=api_key, code=upstream))
    with caplog.at_level(logging.INFO):
        res = client.post("/api/agent/audit", json={"request_text": "SECRET-VENDOR"}, headers=KEY)
    assert res.status_code == expected
    for text in (res.text, caplog.text):
        assert "visitor-key-one" not in text and "SECRET-VENDOR" not in text


def test_other_websites_cannot_read_the_api():
    res = client.get("/api/status", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_vercel_entry_point_forces_public_mode_and_drops_the_owners_key(tmp_path):
    code = ("import vercel_app; from config.settings import settings as s; "
            "print(s.app_mode, repr(s.GOOGLE_API_KEY))")
    env = {**os.environ, "APP_MODE": "local", "GOOGLE_API_KEY": "owner-key", "PYTHONPATH": str(BACKEND)}
    out = subprocess.run([sys.executable, "-c", code], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert out.stdout.strip().endswith("public ''"), out.stderr
    assert not (tmp_path / "logs").exists()  # Vercel's disk is read-only
