import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import init_db
from app.routers import analysis, health, sessions
from app.services.pipeline import VisionUnavailable, get_pipeline

logger = logging.getLogger("classroom_phone")
settings = get_settings()
API_PREFIX = "/api/v1"
TAGS = [
    {"name": "Health", "description": "Trạng thái API, database và AI"},
    {"name": "Sessions", "description": "Quản lý phiên nhận diện điện thoại"},
    {"name": "Analysis", "description": "Phát hiện điện thoại trong khung hình"},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.preload_models and settings.vision_enabled:
        try:
            get_pipeline().ensure_loaded()
        except VisionUnavailable as error:
            logger.warning("AI model unavailable: %s", error)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Phát hiện điện thoại trong tiết học bằng YOLO và CNN. Không định danh người dùng và không lưu ảnh.",
    openapi_tags=TAGS,
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list,
                   allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(VisionUnavailable)
async def vision_unavailable_handler(request: Request, exc: VisionUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


app.include_router(health.router)
for module in (sessions, analysis):
    app.include_router(module.router, prefix=API_PREFIX)
