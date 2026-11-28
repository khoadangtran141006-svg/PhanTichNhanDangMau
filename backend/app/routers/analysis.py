import time
from datetime import timezone

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session as DBSession

from app.config import Settings, get_settings
from app.database import get_db
from app.routers.sessions import get_session_or_404
from app.schemas import AnalysisResult, PhoneBox
from app.services.pipeline import VisionPipeline, VisionUnavailable, get_pipeline
from app.services.runtime import RuntimeManager, get_runtime_manager

router = APIRouter(prefix="/sessions", tags=["Analysis"])


@router.post("/{session_id}/analyze", response_model=AnalysisResult,
             summary="Phân tích một khung hình để phát hiện điện thoại")
def analyze_frame(
    session_id: int,
    file: UploadFile = File(..., description="Ảnh webcam JPEG hoặc PNG; chỉ xử lý trong bộ nhớ"),
    db: DBSession = Depends(get_db),
    pipeline: VisionPipeline = Depends(get_pipeline),
    manager: RuntimeManager = Depends(get_runtime_manager),
    settings: Settings = Depends(get_settings),
):
    session = get_session_or_404(db, session_id)
    if session.status != "ACTIVE":
        raise HTTPException(status_code=409, detail="Session has ended; analysis is not allowed")
    max_bytes = int(settings.max_image_mb * 1024 * 1024)
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Image exceeds {settings.max_image_mb} MB")
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="Invalid image; expected JPEG or PNG")

    started = time.perf_counter()
    try:
        vision = pipeline.analyze(frame)
    except VisionUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    processing_seconds = time.perf_counter() - started
    height, width = frame.shape[:2]
    runtime = manager.get_or_create(session_id)
    with runtime.lock:
        phones = runtime.phone_tracker.update(vision.phones, manager.now())
        detected = bool(phones)
        if detected and not runtime.phone_detected:
            runtime.phone_events += 1
        runtime.phone_detected = detected
        runtime.frames_processed += 1
        runtime.processing_seconds += processing_seconds
        started_at = session.started_at.replace(tzinfo=timezone.utc).timestamp()
        elapsed = max(0.0, manager.now() - started_at)
        average_fps = runtime.frames_processed / runtime.processing_seconds if runtime.processing_seconds else 0.0
        return AnalysisResult(
            session_id=session_id,
            timestamp=manager.now_dt(),
            frame_width=width,
            frame_height=height,
            phones=[PhoneBox(x1=x1, y1=y1, x2=x2, y2=y2, confidence=confidence)
                    for x1, y1, x2, y2, confidence in phones],
            phone_count=len(phones),
            phone_detected=detected,
            phone_events=runtime.phone_events,
            frames_processed=runtime.frames_processed,
            runtime_seconds=round(elapsed, 2),
            average_fps=round(average_fps, 2),
            processing_ms=round(processing_seconds * 1000, 1),
        )
