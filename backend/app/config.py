from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")
    app_name: str = "Hệ thống nhận diện điện thoại trong tiết học"
    app_version: str = "3.0.0"
    database_url: str = f"sqlite:///{(BASE_DIR / 'focus_monitor.db').as_posix()}"
    cors_origins: str = "http://localhost:5500,http://127.0.0.1:5500"
    vision_enabled: bool = True
    preload_models: bool = False
    yolo_model_path: str = str(BASE_DIR / "yolov8n.pt")
    yolo_device: str = "cpu"
    yolo_image_size: int = 640
    yolo_predict_confidence: float = 0.05
    phone_confidence: float = 0.05
    phone_classifier_threshold: float = 0.50
    phone_hold_seconds: float = 1.5
    max_image_mb: float = 5.0

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
