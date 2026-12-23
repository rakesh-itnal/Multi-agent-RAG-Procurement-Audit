"""Request and response shapes for the public-mode document endpoints (api/public_rag.py).

Every list and text has a maximum size, because anybody on the internet can call these.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

RetrieverType = Literal["similarity", "multiquery", "contextual"]
ChunkText = Annotated[str, Field(min_length=1, max_length=4000)]


class _Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class ExtractedChunk(BaseModel):
    text: str
    page: int


class ExtractResponse(BaseModel):
    pages: int
    chunks: list[ExtractedChunk]


class EmbedRequest(_Request):
    texts: list[ChunkText] = Field(min_length=1, max_length=100)


class EmbedResponse(BaseModel):
    vectors: list[list[float]]


class SearchVectorsRequest(_Request):
    query: str = Field(min_length=1, max_length=4000)
    retriever_type: RetrieverType = "similarity"


class SearchVectorsResponse(BaseModel):
    vectors: list[list[float]]
    chunks_per_vector: int


class Passage(_Request):
    text: ChunkText
    source: str = Field(max_length=300)


class AnswerRequest(SearchVectorsRequest):
    passages: list[Passage] = Field(min_length=1, max_length=20)


class AnswerResponse(BaseModel):
    answer: str
