import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, get_db, make_engine
from app.main import app
from app.services.pipeline import VisionResult, VisionUnavailable, get_pipeline
from app.services.runtime import RuntimeManager, get_runtime_manager


class FakeClock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class FakePipeline:
    loaded = True
    classifier_ready = True

    def __init__(self):
        self.result = VisionResult(phones=[])
        self.unavailable = False

    def ensure_loaded(self):
        pass

    def analyze(self, frame):
        if self.unavailable:
            raise VisionUnavailable("model unavailable")
        return self.result


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def pipeline():
    return FakePipeline()


@pytest.fixture
def client(clock, pipeline):
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    manager = RuntimeManager(get_settings(), clock=clock)
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_runtime_manager] = lambda: manager
    app.dependency_overrides[get_pipeline] = lambda: pipeline
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def session_id(client):
    response = client.post("/api/v1/sessions")
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def jpeg_bytes():
    image = np.full((240, 320, 3), 128, dtype=np.uint8)
    ok, buffer = cv2.imencode(".jpg", image)
    assert ok
    return buffer.tobytes()
