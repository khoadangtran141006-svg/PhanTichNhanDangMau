from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import HealthOut
from app.services.pipeline import VisionPipeline, get_pipeline

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthOut, summary="Kiểm tra server, database, model AI")
def health(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    pipeline: VisionPipeline = Depends(get_pipeline),
):
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception as error:  # noqa: BLE001
        database = f"error: {error}"
    return HealthOut(
        status="ok" if database == "ok" else "degraded",
        version=settings.app_version,
        database=database,
        vision_enabled=settings.vision_enabled,
        vision_loaded=pipeline.loaded,
        phone_classifier_ready=pipeline.classifier_ready,
    )
