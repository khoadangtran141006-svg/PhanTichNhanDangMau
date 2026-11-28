from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: str
    started_at: datetime
    ended_at: Optional[datetime]


class SessionListItem(BaseModel):
    id: int
    started_at: datetime
    ended_at: Optional[datetime]


class PhoneBox(BaseModel):
    x1: int
    y1: int
    x2: int
    y2: int
    confidence: float


class AnalysisResult(BaseModel):
    session_id: int
    timestamp: datetime
    frame_width: int
    frame_height: int
    phones: List[PhoneBox]
    phone_count: int
    phone_detected: bool
    phone_events: int
    frames_processed: int
    runtime_seconds: float
    average_fps: float
    processing_ms: float


class HealthOut(BaseModel):
    status: str
    version: str
    database: str
    vision_enabled: bool
    vision_loaded: bool
    phone_classifier_ready: bool
