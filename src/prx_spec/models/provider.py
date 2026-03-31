"""Provider-level models — citations and execution metadata."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Citation(BaseModel):
    """A single citation from a provider report."""

    model_config = ConfigDict(extra="allow")

    index: int
    url: str
    title: str | None = None
    snippet: str | None = None
    domain: str | None = None
    accessed_at: datetime | None = None


class TokenUsage(BaseModel):
    """Token usage breakdown for a provider or synthesis call."""

    model_config = ConfigDict(extra="allow")

    input: int | None = None
    output: int | None = None
    total: int | None = None


class ProviderMeta(BaseModel):
    """providers/{name}/meta.json — provider execution metadata."""

    model_config = ConfigDict(extra="allow")

    provider: str
    model: str | None = None
    cost_usd: float | None = None
    duration_seconds: float | None = None
    tokens: TokenUsage | None = None
    status: Literal["completed", "partial", "failed"] = "completed"
    error: str | None = None
