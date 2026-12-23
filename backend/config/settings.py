"""All configuration in one place, read from environment variables / .env.

THE MODE TOGGLE
---------------
    APP_MODE=local   (default)  Runs on your laptop with ONLY a Gemini API key.
                                Vectors  -> Chroma, saved in ./.marpa/chroma
                                Files    -> ./.marpa/uploads
                                Embeddings -> Gemini API (API key)
                                No Google Cloud project, bucket or service account needed.

    APP_MODE=cloud              Runs against Google Cloud (what Cloud Run uses).
                                Vectors  -> Vertex AI Vector Search
                                Files    -> Cloud Storage bucket
                                Embeddings -> Vertex AI (Google Cloud credentials)

    APP_MODE=public             A free public website (Vercel). Visitors bring their own Gemini key.
                                Vectors, files, keys -> kept in the VISITOR'S browser, nothing on the server
                                Embeddings -> Gemini API (the visitor's key)

Every module that touches storage asks `settings.is_cloud` instead of guessing,
so switching mode is one line in .env.
"""
import os
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root = two levels above backend/config/
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _default_data_dir() -> str:
    """.marpa/, or the folder used before the app was renamed if that is the one with data in it."""
    old, new = PROJECT_ROOT / ".meridian", PROJECT_ROOT / ".marpa"
    return str(old if old.exists() and not new.exists() else new)


class Settings(BaseSettings):
    # --- App ---
    app_name: str = "MARPA AI - Procurement Intelligence"
    app_env: str = Field("local", validation_alias="ENVIRONMENT")
    app_version: str = "1.1.0"

    # --- The toggle ---
    app_mode: Literal["local", "cloud", "public"] = Field("local", validation_alias="APP_MODE")

    # --- Gemini (used in BOTH modes for the chat model) ---
    GOOGLE_API_KEY: str = Field("", validation_alias="GOOGLE_API_KEY")
    llm_model_name: str = Field("gemini-3.8-flash", validation_alias="VERTEX_LLM_MODEL_NAME")
    # 0 = most repeatable answers. If the model loops or repeats itself, try 1.0 (Gemini 3 default)
    llm_temperature: float = Field(0.0, validation_alias="LLM_TEMPERATURE")

    # --- Embeddings ---
    # Cloud: Vertex AI model. Must output 768 dims to match the Vector Search index.
    embedding_model_name: str = Field("text-embedding-005", validation_alias="VERTEX_EMBEDDING_MODEL_NAME")
    # Local: Gemini API model (API key). Chroma has no fixed size, 768 keeps both modes alike.
    local_embedding_model_name: str = Field("gemini-embedding-001", validation_alias="LOCAL_EMBEDDING_MODEL_NAME")
    embedding_dimensions: int = 768

    # --- Local mode storage ---
    local_data_dir: str = Field(default_factory=_default_data_dir, validation_alias="LOCAL_DATA_DIR")
    # The app's old name, on purpose: databases created before the rename use it
    chroma_collection: str = Field("meridian_docs", validation_alias="CHROMA_COLLECTION")

    # --- Cloud mode (GCP) ---
    GCP_PROJECT: str = Field("", validation_alias="GCP_PROJECT_ID")
    GCP_REGION: str = Field("us-central1", validation_alias="GCP_REGION")
    GCS_BUCKET_NAME: str = Field("", validation_alias="GCS_BUCKET_NAME")
    GCS_PREFIX: str = Field("uploads/", validation_alias="GCS_PREFIX")
    gcp_service_account_path: str = Field("", validation_alias="GCP_SERVICE_ACCOUNT_PATH")
    vector_search_index_id: str = Field("", validation_alias="VECTOR_SEARCH_INDEX_ID")
    vector_search_index_endpoint_id: str = Field("", validation_alias="VECTOR_SEARCH_INDEX_ENDPOINT_ID")

    # --- Agent middleware limits ---
    agent_max_model_calls: int = Field(8, validation_alias="AGENT_MAX_MODEL_CALLS")
    agent_max_tool_calls: int = Field(6, validation_alias="AGENT_MAX_TOOL_CALLS")
    agent_max_retries: int = Field(2, validation_alias="AGENT_MAX_RETRIES")

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),  # found no matter which folder you start from
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def _normalise(self) -> "Settings":
        # Vertex AI Vector Search expects the prefix to end with "/"
        if self.GCS_PREFIX and not self.GCS_PREFIX.endswith("/"):
            self.GCS_PREFIX += "/"
        return self

    # --- Browser access ---
    # Other websites that may call this API. The built app is served from the same address as the
    # API, so only the Vite dev server (port 3000) needs to be listed.
    allowed_origins: str = Field(
        "http://localhost:3000,http://127.0.0.1:3000", validation_alias="ALLOWED_ORIGINS"
    )

    # --- Convenience ---
    @property
    def is_public(self) -> bool:
        return self.app_mode == "public"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_cloud(self) -> bool:
        return self.app_mode == "cloud"

    @property
    def chroma_dir(self) -> str:
        return os.path.join(self.local_data_dir, "chroma")

    @property
    def local_upload_dir(self) -> str:
        return os.path.join(self.local_data_dir, "uploads")

    def missing_cloud_settings(self) -> list[str]:
        """Names of cloud settings that are still empty (used for clear error messages)."""
        required = {
            "GCP_PROJECT_ID": self.GCP_PROJECT,
            "GCS_BUCKET_NAME": self.GCS_BUCKET_NAME,
            "VECTOR_SEARCH_INDEX_ID": self.vector_search_index_id,
            "VECTOR_SEARCH_INDEX_ENDPOINT_ID": self.vector_search_index_endpoint_id,
        }
        return [name for name, value in required.items() if not value]


settings = Settings()


# Cloud mode on a laptop: point Google's client libraries at the service-account key.
# (On Cloud Run nothing is set here; the service's own identity is used.)
if settings.is_cloud and settings.gcp_service_account_path:
    key_path = Path(settings.gcp_service_account_path)
    if not key_path.is_absolute():
        key_path = PROJECT_ROOT / key_path
    if key_path.exists():
        os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", str(key_path))
