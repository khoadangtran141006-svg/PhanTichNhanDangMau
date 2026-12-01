"""Step 5, 6 & 7: 4 Supervised Classifiers, 2-Criteria Model Selection, and Inference Engine."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

import cv2
import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from src.data.preprocess_data import (
    CLASS_NAMES,
    IMAGE_SIZE,
    STATUS_LABELS_VI,
    encode_preprocessing_stages_base64,
    preprocess_image_bgr,
)
from src.features.feature_extraction import (
    COLOR_DIM,
    HOG_DIM,
    LBP_DIM,
    TOTAL_FEATURE_DIM,
    extract_combined_features_from_prep,
)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT_DIR / "models" / "classification"
MODEL_BUNDLE_PATH = MODELS_DIR / "phone_models_bundle.pkl"
MODEL_METADATA_PATH = MODELS_DIR / "model_metadata.json"
COMPARISON_REPORT_PATH = ROOT_DIR / "outputs" / "results" / "algorithm_comparison.json"
SAMPLES_DIR = ROOT_DIR / "data" / "samples"

# 4 core supervised classifiers requested (each with its own folder & notebook)
ALGORITHM_SLUGS: Dict[str, tuple[str, str]] = {
    "knn_classifier": ("KNNClassifier", "K-Nearest Neighbors (KNN)"),
    "svm_classifier": ("SVMClassifier", "Support Vector Machine (SVM - RBF)"),
    "logistic_regression": ("LogisticRegression", "Logistic Regression (L2)"),
    "random_forest": ("RandomForestClassifier", "Random Forest (Bagging)"),
}


def build_candidate_pipelines(random_state: int = 42) -> Dict[str, Pipeline]:
    """Construct standardized sklearn Pipelines for the 4 supervised algorithms."""
    return {
        "KNNClassifier": Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "clf",
                    KNeighborsClassifier(
                        n_neighbors=7,
                        weights="distance",
                        metric="euclidean",
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
        "SVMClassifier": Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "clf",
                    CalibratedClassifierCV(
                        estimator=SVC(
                            C=3.0,
                            kernel="rbf",
                            gamma="scale",
                            class_weight="balanced",
                            random_state=random_state,
                        ),
                        method="sigmoid",
                        cv=3,
                    ),
                ),
            ]
        ),
        "LogisticRegression": Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        C=1.0,
                        max_iter=1000,
                        class_weight="balanced",
                        solver="lbfgs",
                        random_state=random_state,
                    ),
                ),
            ]
        ),
        "RandomForestClassifier": Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=250,
                        max_depth=18,
                        min_samples_leaf=2,
                        class_weight="balanced",
                        random_state=random_state,
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
    }


def compute_two_criteria_ranking(holdout_metrics: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluate and rank models based on 2 explicit criteria:
    - Criterion 1 (85% weight): Detection Quality (F1-score & Recall on 'phone' class)
    - Criterion 2 (15% weight): Real-time Inference Speed (ms_per_sample)
    """
    if not holdout_metrics:
        return {"winner": None, "scores": {}}

    latencies = [float(m.get("ms_per_sample", 1.0)) for m in holdout_metrics.values()]
    max_lat = max(max(latencies), 0.001)
    min_lat = min(latencies)
    span = max(max_lat - min_lat, 1e-6)

    scores: Dict[str, Dict[str, float]] = {}
    for algo_key, m in holdout_metrics.items():
        f1 = float(m.get("f1_score", 0.0))
        recall = float(m.get("recall", 0.0))
        lat = float(m.get("ms_per_sample", 1.0))

        criterion_1_quality = 0.70 * f1 + 0.30 * recall
        criterion_2_speed = 1.0 - ((lat - min_lat) / span) if len(latencies) > 1 else 1.0
        composite = 0.85 * criterion_1_quality + 0.15 * criterion_2_speed

        scores[algo_key] = {
            "criterion_1_detection_quality": round(criterion_1_quality, 4),
            "criterion_2_speed_efficiency": round(criterion_2_speed, 4),
            "composite_score": round(composite, 4),
        }

    winner = max(scores.keys(), key=lambda k: scores[k]["composite_score"])
    return {
        "winner": winner,
        "criteria_description": {
            "criterion_1": "Chất lượng phát hiện vi phạm (F1-score kết hợp Recall lớp 'phone' = 1, trọng số 85%)",
            "criterion_2": "Hiệu năng suy luận thời gian thực (Tốc độ ms/ảnh thấp cho API & Webcam, trọng số 15%)",
        },
        "scores": scores,
    }


def sync_bundle_from_individual_models() -> Dict[str, Any]:
    """Scan models/classification/<slug>/<slug>_model.pkl and sync bundle + comparison JSON."""
    trained_models: Dict[str, Any] = {}
    holdout_metrics: Dict[str, Any] = {}
    cv_summary: Dict[str, Any] = {}
    confusion_matrices: Dict[str, Any] = {}
    sample_meta: Dict[str, Any] = {}

    for slug, (algo_key, _) in ALGORITHM_SLUGS.items():
        algo_dir = MODELS_DIR / slug
        model_file = algo_dir / f"{slug}_model.pkl"
        metrics_file = algo_dir / "metrics.json"
        if not model_file.exists() or not metrics_file.exists():
            continue
        try:
            loaded_obj = joblib.load(model_file)
            info = json.loads(metrics_file.read_text(encoding="utf-8"))
        except Exception:
            continue

        pipe = (
            loaded_obj["pipeline"]
            if isinstance(loaded_obj, dict) and "pipeline" in loaded_obj
            else loaded_obj
        )
        trained_models[algo_key] = pipe
        holdout_metrics[algo_key] = info["holdout_metrics"]
        cv_summary[algo_key] = info.get("cv_metrics", {})
        confusion_matrices[algo_key] = info.get("confusion_matrix", [[0, 0], [0, 0]])
        sample_meta = info

    if not trained_models:
        return {"winner": None, "models": {}, "metrics": {}}

    ranking = compute_two_criteria_ranking(holdout_metrics)
    winner = ranking["winner"] or next(iter(trained_models.keys()))
    now_iso = datetime.now().isoformat(timespec="seconds")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    COMPARISON_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "winner": winner,
        "models": trained_models,
        "metrics": holdout_metrics,
        "confusion_matrices": confusion_matrices,
        "two_criteria_ranking": ranking,
        "trained_at": now_iso,
        "dataset_name": sample_meta.get("dataset_name", "Online Proctoring System"),
        "total_samples": sample_meta.get("total_samples", 0),
    }
    joblib.dump(bundle, MODEL_BUNDLE_PATH)

    metadata = {
        "winner": winner,
        "trained_at": now_iso,
        "dataset_name": bundle["dataset_name"],
        "total_samples": sample_meta.get("total_samples", 0),
        "train_samples": sample_meta.get("train_samples", 0),
        "test_samples": sample_meta.get("test_samples", 0),
        "phone_samples": sample_meta.get("phone_samples", 0),
        "no_phone_samples": sample_meta.get("no_phone_samples", 0),
        "image_size": list(IMAGE_SIZE),
        "feature_dimensions": {
            "total": TOTAL_FEATURE_DIM,
            "hog": HOG_DIM,
            "lbp": LBP_DIM,
            "color_histogram": COLOR_DIM,
        },
        "target_classes": {"0": "no_phone", "1": "phone"},
        "best_metrics": holdout_metrics[winner],
        "two_criteria_ranking": ranking,
    }
    MODEL_METADATA_PATH.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    report = {
        "winner": winner,
        "trained_at": now_iso,
        "dataset_name": bundle["dataset_name"],
        "total_samples": metadata["total_samples"],
        "train_samples": metadata["train_samples"],
        "test_samples": metadata["test_samples"],
        "phone_samples": metadata["phone_samples"],
        "no_phone_samples": metadata["no_phone_samples"],
        "holdout_metrics": holdout_metrics,
        "confusion_matrices": confusion_matrices,
        "two_criteria_ranking": ranking,
        "cross_validation": {
            "folds": 5,
            "summary": cv_summary,
        },
    }
    COMPARISON_REPORT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return bundle


def ensure_demo_sample_images() -> List[Dict[str, str]]:
    """Create 4 clean illustrative sample images in data/samples/ so UI & Postman work out-of-the-box."""
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("sample_using_phone.jpg", "Sinh viên cầm điện thoại trước ngực (Mẫu Phone)", True, False),
        ("sample_holding_phone_dark.jpg", "Sử dụng điện thoại trong phòng thiếu sáng (Mẫu Phone)", True, True),
        ("sample_focused_study.jpg", "Sinh viên tập trung nhìn màn hình học online (Mẫu No Phone)", False, False),
        ("sample_reading_notes.jpg", "Sinh viên ghi chép bài vở bình thường (Mẫu No Phone)", False, True),
    ]
    output_list: List[Dict[str, str]] = []

    for filename, title, has_phone, variant in specs:
        fpath = SAMPLES_DIR / filename
        if not fpath.exists():
            canvas = np.full((360, 480, 3), (48, 52, 62) if variant else (218, 222, 228), dtype=np.uint8)
            # Desk & torso silhouette
            cv2.rectangle(canvas, (0, 285), (480, 360), (85, 70, 58), -1)
            cv2.ellipse(canvas, (240, 290), (125, 95), 0, 180, 360, (92, 118, 155) if not variant else (70, 95, 130), -1)
            # Head & face
            cv2.circle(canvas, (240, 135), 52, (168, 192, 222), -1)
            cv2.circle(canvas, (222, 128), 5, (40, 40, 45), -1)
            cv2.circle(canvas, (258, 128), 5, (40, 40, 45), -1)
            cv2.ellipse(canvas, (240, 150), (14, 6), 0, 0, 180, (60, 60, 80), 2)

            if has_phone:
                # Distinct dark rectangular smartphone with bright screen rim & fingers
                px1, py1, px2, py2 = (285, 162, 346, 268) if not variant else (165, 170, 224, 274)
                cv2.rectangle(canvas, (px1 - 4, py1 - 4), (px2 + 4, py2 + 4), (210, 215, 225), 2)
                cv2.rectangle(canvas, (px1, py1), (px2, py2), (16, 18, 24), -1)
                cv2.rectangle(canvas, (px1 + 5, py1 + 10), (px2 - 5, py2 - 12), (55, 125, 215), -1)
                cv2.circle(canvas, ((px1 + px2) // 2, py1 + 5), 2, (180, 180, 190), -1)
                # Hand holding phone
                cv2.circle(canvas, (px1 - 3, (py1 + py2) // 2), 14, (162, 186, 216), -1)
            else:
                if variant:
                    # Open white notebook flat on desk
                    cv2.rectangle(canvas, (150, 292), (330, 345), (242, 242, 245), -1)
                    cv2.line(canvas, (240, 292), (240, 345), (180, 180, 190), 2)

            cv2.imwrite(str(fpath), canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

        output_list.append(
            {
                "id": filename.replace(".jpg", ""),
                "filename": filename,
                "label": title,
                "expected_class": "phone" if has_phone else "no_phone",
            }
        )
    return output_list


def _demo_baseline_probabilities(prep, hog_vec: np.ndarray, breakdown: Dict[str, Any]) -> Dict[str, float]:
    """Calibrated handcrafted-feature heuristic used BEFORE dataset training so UI/API work immediately."""
    # Detect rectangular dark/high-contrast phone-like regions + strong vertical/horizontal HOG edges
    edges = cv2.Canny(prep.equalized_uint8, 70, 160)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    rect_score = 0.0
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if 120.0 <= area <= 5200.0:
            x, y, w, h = cv2.boundingRect(cnt)
            aspect = max(w, h) / max(1.0, float(min(w, h)))
            if 1.35 <= aspect <= 2.65:
                roi_gray = prep.normalized_gray[y : y + h, x : x + w]
                contrast = float(np.std(roi_gray))
                dark_share = float(np.mean(roi_gray < 0.28))
                cand = min(1.0, 0.42 + 0.95 * contrast + 0.55 * dark_share)
                rect_score = max(rect_score, cand)

    hog_strength = float(np.clip(np.mean(hog_vec) * 3.1, 0.0, 1.0))
    dark_ratio = float(breakdown.get("dark_pixel_ratio", 0.1))
    base_prob = float(np.clip(0.55 * rect_score + 0.30 * hog_strength + 0.15 * min(1.0, dark_ratio * 2.2), 0.06, 0.95))

    return {
        "SVMClassifier": round(float(np.clip(base_prob * 1.03, 0.04, 0.97)), 4),
        "RandomForestClassifier": round(float(np.clip(base_prob * 0.99 + 0.01, 0.05, 0.96)), 4),
        "LogisticRegression": round(float(np.clip(base_prob * 0.94 + 0.02, 0.06, 0.94)), 4),
        "KNNClassifier": round(float(np.clip(base_prob * 0.96, 0.05, 0.95)), 4),
    }


class PhoneDetectionEngine:
    """Manages loading trained .pkl classifiers or running Demo Baseline before dataset upload."""

    def __init__(self) -> None:
        self.models: Dict[str, Any] = {}
        self.winner: str = "SVMClassifier"
        self.metrics: Dict[str, Any] = {}
        self.confusion_matrices: Dict[str, Any] = {}
        self.two_criteria_ranking: Dict[str, Any] = {}
        self.metadata: Optional[Dict[str, Any]] = None
        self.comparison_report: Optional[Dict[str, Any]] = None
        ensure_demo_sample_images()
        self.reload()

    @property
    def is_trained(self) -> bool:
        return len(self.models) > 0

    def reload(self) -> bool:
        self.models = {}
        self.metrics = {}
        self.confusion_matrices = {}
        self.two_criteria_ranking = {}
        self.metadata = None
        self.comparison_report = None

        if not MODEL_BUNDLE_PATH.exists():
            sync_bundle_from_individual_models()

        if MODEL_BUNDLE_PATH.exists():
            try:
                bundle = joblib.load(MODEL_BUNDLE_PATH)
                self.models = bundle.get("models", {})
                self.winner = bundle.get("winner", "SVMClassifier")
                self.metrics = bundle.get("metrics", {})
                self.confusion_matrices = bundle.get("confusion_matrices", {})
                self.two_criteria_ranking = bundle.get("two_criteria_ranking", {})
            except Exception:
                self.models = {}

        if MODEL_METADATA_PATH.exists():
            try:
                self.metadata = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))
            except Exception:
                self.metadata = None

        if COMPARISON_REPORT_PATH.exists():
            try:
                self.comparison_report = json.loads(
                    COMPARISON_REPORT_PATH.read_text(encoding="utf-8")
                )
            except Exception:
                self.comparison_report = None

        return self.is_trained

    def predict_image(
        self,
        image_bgr: np.ndarray,
        include_visuals: bool = True,
    ) -> Dict[str, Any]:
        """Run full Step 2 -> Step 3 -> Step 5/6 inference across all 4 classifiers."""
        t0 = time.perf_counter()
        prep = preprocess_image_bgr(image_bgr)
        feature_vec, breakdown = extract_combined_features_from_prep(prep)
        X_row = feature_vec.reshape(1, -1)

        probs_by_algo: Dict[str, float] = {}
        if self.is_trained:
            for algo_key, pipe in self.models.items():
                if hasattr(pipe, "predict_proba"):
                    proba = pipe.predict_proba(X_row)[0]
                    p_phone = float(proba[1]) if len(proba) > 1 else float(proba[0])
                else:
                    pred_cls = int(pipe.predict(X_row)[0])
                    p_phone = 0.85 if pred_cls == 1 else 0.15
                probs_by_algo[algo_key] = round(float(np.clip(p_phone, 0.0, 1.0)), 4)
            primary_key = self.winner if self.winner in probs_by_algo else next(iter(probs_by_algo))
            mode = "trained_ml"
        else:
            hog_slice = feature_vec[:HOG_DIM]
            probs_by_algo = _demo_baseline_probabilities(prep, hog_slice, breakdown)
            primary_key = "SVMClassifier"
            mode = "demo_baseline"

        label_lookup = {k: lbl for _, (k, lbl) in ALGORITHM_SLUGS.items()}
        ordered_keys = [
            "KNNClassifier",
            "SVMClassifier",
            "LogisticRegression",
            "RandomForestClassifier",
        ]

        comparisons: List[Dict[str, Any]] = []
        for key in ordered_keys:
            if key not in probs_by_algo:
                continue
            p_phone = probs_by_algo[key]
            pred_cls = 1 if p_phone >= 0.50 else 0
            conf = p_phone if pred_cls == 1 else (1.0 - p_phone)
            m_info = self.metrics.get(key, {})
            comparisons.append(
                {
                    "algorithm_key": key,
                    "algorithm_label": label_lookup.get(key, key),
                    "predicted_class": pred_cls,
                    "predicted_label": CLASS_NAMES[pred_cls],
                    "status_label": STATUS_LABELS_VI[pred_cls],
                    "phone_probability": round(p_phone, 4),
                    "confidence_score": round(conf, 4),
                    "f1_score": m_info.get("f1_score"),
                    "accuracy": m_info.get("accuracy"),
                    "is_primary": key == primary_key,
                }
            )

        primary_prob = probs_by_algo[primary_key]
        primary_cls = 1 if primary_prob >= 0.50 else 0
        primary_conf = primary_prob if primary_cls == 1 else (1.0 - primary_prob)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        result: Dict[str, Any] = {
            "status": "success",
            "predicted_class": primary_cls,
            "predicted_label": CLASS_NAMES[primary_cls],
            "status_label": STATUS_LABELS_VI[primary_cls],
            "phone_detected": bool(primary_cls == 1),
            "phone_probability": round(primary_prob, 4),
            "confidence_score": round(primary_conf, 4),
            "algorithm": primary_key,
            "algorithm_label": label_lookup.get(primary_key, primary_key),
            "model_mode": mode,
            "model_ready": self.is_trained,
            "processing_ms": elapsed_ms,
            "original_resolution": {
                "height": prep.original_shape[0],
                "width": prep.original_shape[1],
            },
            "preprocessed_size": {"width": IMAGE_SIZE[0], "height": IMAGE_SIZE[1]},
            "feature_breakdown": breakdown,
            "comparisons": comparisons,
            "algorithm_comparison": self.comparison_report,
        }

        if include_visuals:
            result["preprocessing_stages"] = encode_preprocessing_stages_base64(prep)

        return result


_ENGINE_SINGLETON: Optional[PhoneDetectionEngine] = None


def get_engine() -> PhoneDetectionEngine:
    global _ENGINE_SINGLETON
    if _ENGINE_SINGLETON is None:
        _ENGINE_SINGLETON = PhoneDetectionEngine()
    return _ENGINE_SINGLETON
