"""Pydantic-схемы запросов и ответов API."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel


class AnalysisResponse(BaseModel):
    package_name: str
    verdict: str
    confidence: float
    probability_malicious: float
    probability_legal: float
    analysis_time_sec: float
    features_extracted: int
    error: Optional[str] = None
    details: dict = {}


class BatchAnalysisRequest(BaseModel):
    package_names: list[str]


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    version: str = "1.0.0"
