"""Pydantic schemas for health, readiness, and system metadata."""

from typing import Optional
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str


class DependencyStatus(BaseModel):
    status: str
    detail: Optional[str] = None


class ReadinessResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database: DependencyStatus
    redis: DependencyStatus
    razorpay_testbed: DependencyStatus


class SystemInfoResponse(BaseModel):
    product: str
    tagline: str
    version: str
    environment: str
    database_dialect: str
    outbound_comms_enabled: bool
    data_mode: str
    attribution: str

