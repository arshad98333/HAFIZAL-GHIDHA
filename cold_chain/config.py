"""Runtime configuration. Every external dependency is an env var; nothing is
hardcoded so the same code runs in CI, a dev box, and the training job container.

Fails fast: a missing required var raises at process start, not three hours into
a wave.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

_REQUIRED_FIELD_TO_ALIAS = {
    "mongodb_uri": "MONGODB_URI",
    "azure_endpoint": "AZURE_OPENAI_ENDPOINT",
    "foundry_project_endpoint": "FOUNDRY_PROJECT_ENDPOINT",
    "foundry_compute_cluster": "FOUNDRY_COMPUTE_CLUSTER",
    "foundry_base_model": "FOUNDRY_BASE_MODEL",
    "training_region": "TRAINING_REGION",
}

ROOT = Path(__file__).resolve().parent.parent


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Lets callers construct Settings(training_region=...) by the Python
        # field name, not just the env-var alias -- mainly so tests can build
        # a Settings instance directly without an environment round trip.
        # Env vars still resolve through the alias exactly as before.
        populate_by_name=True,
    )
    mongodb_uri: str = Field(..., alias="MONGODB_URI")
    mongodb_db_name: str = Field("cold_chain", alias="MONGODB_DB_NAME")
    azure_endpoint: str = Field(..., alias="AZURE_OPENAI_ENDPOINT")
    azure_api_key: SecretStr | None = Field(None, alias="AZURE_OPENAI_API_KEY")
    azure_deployment: str = Field("gpt-5.4-mini", alias="AZURE_OPENAI_DEPLOYMENT")
    azure_strong_deployment: str | None = Field(None, alias="AZURE_OPENAI_STRONG_DEPLOYMENT")
    azure_embedding_deployment: str = Field("text-embedding-3-small", alias="AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
    azure_api_version: str = Field("2024-10-01-preview", alias="AZURE_OPENAI_API_VERSION")
    azure_max_concurrency: int = Field(8, alias="AZURE_MAX_CONCURRENCY")
    azure_token_refresh_s: float = Field(2400.0, alias="AZURE_TOKEN_REFRESH_S")
    azure_timeout_s: float = Field(60.0, alias="AZURE_TIMEOUT_S")
    knowledge_base_dir: Path = Field(ROOT / "gcc_food_law_json", alias="KNOWLEDGE_BASE_DIR")
    guardrails_dir: Path = Field(ROOT / "guardrails", alias="GUARDRAILS_DIR")
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    environment: str = Field("production", alias="ENVIRONMENT")

    def model_dump_safe(self) -> dict[str, Any]:
        """Settings for logging — secrets masked."""
        data: dict[str, Any] = self.model_dump()
        if data.get("mongodb_uri"):
            data["mongodb_uri"] = _mask_mongodb_uri(data["mongodb_uri"])
        if data.get("student_inference_key"):
            data["student_inference_key"] = "***"
        if data.get("content_safety_key"):
            data["content_safety_key"] = "***"
        return data

    def __repr__(self) -> str:
        return f"Settings({self.model_dump_safe()!r})"


class Settings(RuntimeSettings):
    """Research and training configuration; the HTTP service uses RuntimeSettings."""

    judge_votes: int = Field(5, alias="JUDGE_VOTES")
    judge_agreement_floor: float = Field(0.6, alias="JUDGE_AGREEMENT_FLOOR")
    min_round_trip_confidence: float = Field(0.6, alias="MIN_ROUND_TRIP_CONFIDENCE")
    student_inference_endpoint: str | None = Field(None, alias="STUDENT_INFERENCE_ENDPOINT")
    student_inference_key: str | None = Field(None, alias="STUDENT_INFERENCE_KEY")
    content_safety_endpoint: str | None = Field(None, alias="CONTENT_SAFETY_ENDPOINT")
    content_safety_key: str | None = Field(None, alias="CONTENT_SAFETY_KEY")
    foundry_project_endpoint: str = Field(..., alias="FOUNDRY_PROJECT_ENDPOINT")
    foundry_compute_cluster: str = Field(..., alias="FOUNDRY_COMPUTE_CLUSTER")
    foundry_base_model: str = Field(..., alias="FOUNDRY_BASE_MODEL")
    training_region: str = Field(..., alias="TRAINING_REGION")
    wave_size: int = Field(663, alias="WAVE_SIZE")
    cell_target: int = Field(265, alias="CELL_TARGET")


def _mask_mongodb_uri(uri: str) -> str:
    return re.sub(r"://([^:]+):([^@]+)@", r"://\1:***@", uri)


def missing_required_env_message(exc: ValidationError) -> str:
    """Human-readable list of missing required environment variables."""
    names: list[str] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        if loc:
            field = str(loc[0])
            names.append(_REQUIRED_FIELD_TO_ALIAS.get(field, field.upper()))
    unique = sorted(set(names))
    return "Missing required environment variables: " + ", ".join(unique)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


def get_runtime_settings() -> RuntimeSettings:
    return RuntimeSettings()  # type: ignore[call-arg]
