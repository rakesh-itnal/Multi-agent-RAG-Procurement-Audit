"""Validated request and response models for the HTTP API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# Agent schemas
# ============================================================


class AuditRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    request_text: str = Field(min_length=1)


class AuditResponse(BaseModel):
    risk_result: str
    tax_result: str
    control_result: str
    cfo_memo: str


# ============================================================
# RAG schemas
# ============================================================


class QueryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    query: str = Field(min_length=1)
    retriever_type: Literal["similarity", "multiquery", "contextual"] = "similarity"


class QueryResponse(BaseModel):
    answer: str
