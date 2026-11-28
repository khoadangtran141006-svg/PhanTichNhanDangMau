"""Shared YOLO + phone CNN pipeline. Frames are processed in memory only."""
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from app.config import Settings, get_settings


class VisionUnavailable(RuntimeError):
    pass


@dataclass
class VisionResult:
    phones: List[Tuple[int, int, int, int, float]] = field(default_factory=list)


class VisionPipeline:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._loaded = False
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()
        self.yolo = None
        self.phone_detector = None

    @property
    def loaded(self) -> bool:
        return self._loaded

    @property
    def classifier_ready(self) -> bool:
        return bool(self.phone_detector and self.phone_detector.classifier_ready)

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not self.settings.vision_enabled:
            raise VisionUnavailable("AI is disabled (VISION_ENABLED=false).")
        with self._load_lock:
            if self._loaded:
                return
            try:
                self._load()
            except ImportError as error:
                raise VisionUnavailable(f"AI dependency missing: {error}") from error
            except FileNotFoundError as error:
                raise VisionUnavailable(str(error)) from error
            self._loaded = True

    def _load(self) -> None:
        from ultralytics import YOLO
        from modules.phone_detector import PhoneDetector
        path = Path(self.settings.yolo_model_path)
        if not path.exists():
            raise FileNotFoundError(f"YOLO weights not found: {path}")
        self.yolo = YOLO(str(path))
        self.phone_detector = PhoneDetector(
            model=self.yolo,
            confidence=self.settings.phone_confidence,
            classifier_threshold=self.settings.phone_classifier_threshold,
        )
        self.phone_detector.load_classifier()

    def analyze(self, frame) -> VisionResult:
        self.ensure_loaded()
        with self._infer_lock:
            results = self.yolo.predict(
                source=frame, classes=[0, 67], conf=self.settings.yolo_predict_confidence,
                imgsz=self.settings.yolo_image_size, device=self.settings.yolo_device, verbose=False,
            )
            phones = self.phone_detector.detect_phone(frame, results=results)
        return VisionResult(phones=phones or [])


_pipeline: Optional[VisionPipeline] = None
_pipeline_lock = threading.Lock()


def get_pipeline() -> VisionPipeline:
    global _pipeline
    with _pipeline_lock:
        if _pipeline is None:
            _pipeline = VisionPipeline(get_settings())
        return _pipeline
