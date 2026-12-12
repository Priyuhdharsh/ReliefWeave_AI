
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


class ProviderModelConfig(BaseModel):
    model: str


class EmbeddingConfig(BaseModel):
    provider: Literal["openai", "gemini"]
    openai: ProviderModelConfig
    gemini: ProviderModelConfig


class HybridWeights(BaseModel):
    semantic: float
    bm25: float


class HybridConfig(BaseModel):
    k_semantic: int
    k_sparse: int
    weights: HybridWeights
    normalize: bool


class CRAGConfig(BaseModel):
    max_retries: int = Field(ge=0, le=5)
    stop_if_no_new_evidence: bool
    fallback_on_insufficient_evidence: bool


class LLMConfig(BaseModel):
    provider: Literal["openai"]
    openai: ProviderModelConfig


class MCPConfig(BaseModel):
    server_name: str = "ReliefWeave-MCP"
    transport: Literal["stdio", "streamable-http"] = "stdio"
    default_top_k: int = Field(default=5, ge=1, le=10)
    max_top_k: int = Field(default=10, ge=1, le=10)


class AppConfig(BaseModel):
    embedding: EmbeddingConfig
    llm: LLMConfig
    hybrid: HybridConfig
    crag: CRAGConfig
    mcp: MCPConfig


def load_config() -> AppConfig:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {CONFIG_PATH}"
        )

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    return AppConfig.model_validate(config)
