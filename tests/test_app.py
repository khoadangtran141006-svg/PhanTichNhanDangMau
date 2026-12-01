"""Automated unit & API integration tests for OnlineProctor Phone Detection ML."""
from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path
import sys
import unittest

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.app import app
from src.data.preprocess_data import IMAGE_SIZE, map_raw_class_to_binary, preprocess_image_bgr
from src.features.feature_extraction import (
    COLOR_DIM,
    HOG_DIM,
    LBP_DIM,
    TOTAL_FEATURE_DIM,
    extract_combined_features_from_prep,
)
from src.models.classification import build_candidate_pipelines, compute_two_criteria_ranking


def _make_jpeg_bytes(with_phone: bool = True) -> bytes:
    img = np.full((200, 260, 3), 210, dtype=np.uint8)
    cv2.circle(img, (130, 80), 30, (165, 190, 220), -1)
    if with_phone:
        cv2.rectangle(img, (150, 95), (192, 175), (18, 20, 26), -1)
        cv2.rectangle(img, (154, 102), (188, 168), (55, 125, 210), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


class TestPhoneDetectionPipelineAndApi(unittest.TestCase):
    def setUp(self) -> None:
        self.client = app.test_client()

    def test_relabeling_six_classes_to_binary(self) -> None:
        self.assertEqual(map_raw_class_to_binary("mobile_phone"), (1, "phone"))
        self.assertEqual(map_raw_class_to_binary("using phone"), (1, "phone"))
        self.assertEqual(map_raw_class_to_binary("phone"), (1, "phone"))
        self.assertEqual(map_raw_class_to_binary("no_phone"), (0, "no_phone"))
        self.assertEqual(map_raw_class_to_binary("not_phone"), (0, "no_phone"))
        self.assertEqual(map_raw_class_to_binary("looking_left"), (0, "no_phone"))
        self.assertEqual(map_raw_class_to_binary("normal"), (0, "no_phone"))
        self.assertEqual(map_raw_class_to_binary("no_person"), (0, "no_phone"))

    def test_opencv_preprocessing_and_2164_feature_vector(self) -> None:
        raw_img = np.random.randint(0, 255, size=(320, 480, 3), dtype=np.uint8)
        prep = preprocess_image_bgr(raw_img)
        self.assertEqual(prep.resized_bgr.shape, (IMAGE_SIZE[1], IMAGE_SIZE[0], 3))
        self.assertEqual(prep.gray_uint8.shape, IMAGE_SIZE)
        self.assertEqual(prep.equalized_uint8.shape, IMAGE_SIZE)
        self.assertGreaterEqual(float(prep.normalized_gray.min()), 0.0)
        self.assertLessEqual(float(prep.normalized_gray.max()), 1.0)

        vec, breakdown = extract_combined_features_from_prep(prep)
        self.assertEqual(vec.shape, (TOTAL_FEATURE_DIM,))
        self.assertEqual(HOG_DIM + LBP_DIM + COLOR_DIM, 2164)
        self.assertEqual(breakdown["total_dimension"], 2164)

    def test_four_candidate_pipelines_and_two_criteria_ranking(self) -> None:
        pipes = build_candidate_pipelines()
        self.assertEqual(
            set(pipes.keys()),
            {"KNNClassifier", "SVMClassifier", "LogisticRegression", "RandomForestClassifier"},
        )
        ranking = compute_two_criteria_ranking(
            {
                "KNNClassifier": {"f1_score": 0.84, "recall": 0.82, "ms_per_sample": 3.5},
                "SVMClassifier": {"f1_score": 0.91, "recall": 0.90, "ms_per_sample": 0.8},
                "LogisticRegression": {"f1_score": 0.86, "recall": 0.85, "ms_per_sample": 0.1},
                "RandomForestClassifier": {"f1_score": 0.89, "recall": 0.88, "ms_per_sample": 0.6},
            }
        )
        self.assertEqual(ranking["winner"], "SVMClassifier")

    def test_swagger_and_health_endpoints(self) -> None:
        res_health = self.client.get("/api/health")
        self.assertEqual(res_health.status_code, 200)
        body = res_health.get_json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["feature_dimensions"]["total"], 2164)

        res_spec = self.client.get("/openapi.json")
        self.assertEqual(res_spec.status_code, 200)
        spec = res_spec.get_json()
        self.assertIn("/api/predict-image", spec["paths"])
        self.assertIn("/api/predict-batch", spec["paths"])

        res_ds = self.client.get("/api/dataset-status")
        self.assertEqual(res_ds.status_code, 200)
        self.assertEqual(len(res_ds.get_json()["samples"]), 4)

    def test_predict_preview_multipart_and_base64_and_batch(self) -> None:
        jpg = _make_jpeg_bytes(with_phone=True)
        res_mp = self.client.post(
            "/api/predict-preview",
            data={"file": (BytesIO(jpg), "test_phone.jpg"), "student_code": "SV01"},
            content_type="multipart/form-data",
        )
        self.assertEqual(res_mp.status_code, 200)
        out = res_mp.get_json()
        self.assertIn(out["predicted_label"], ("phone", "no_phone"))
        self.assertEqual(len(out["comparisons"]), 4)
        self.assertIn("preprocessing_stages", out)

        b64 = "data:image/jpeg;base64," + base64.b64encode(jpg).decode("ascii")
        res_b64 = self.client.post(
            "/api/predict-preview",
            json={"image_base64": b64, "source_type": "webcam"},
        )
        self.assertEqual(res_b64.status_code, 200)

        res_batch = self.client.post(
            "/api/predict-batch",
            data={
                "files": [
                    (BytesIO(jpg), "frame1.jpg"),
                    (BytesIO(_make_jpeg_bytes(False)), "frame2.jpg"),
                ]
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res_batch.status_code, 200)
        batch_json = res_batch.get_json()
        self.assertEqual(batch_json["valid_processed"], 2)


if __name__ == "__main__":
    unittest.main()
