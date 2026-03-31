"""History models — continuation chain tracking."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ContinuationEntry(BaseModel):
    """A single entry in a research continuation chain."""

    model_config = ConfigDict(extra="allow")

    bundle_id: str
    query: str
    created_at: datetime
    relationship: str = "original"


class Continuations(BaseModel):
    """history/continuations.json — continuation chain metadata."""

    model_config = ConfigDict(extra="allow")

    chain: list[ContinuationEntry] = Field(default_factory=list)
