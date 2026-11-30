"""Model loading, training pipelines, per-algorithm sync, and baseline fallback."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data.clean_data import (
    FEATURE_COLUMNS,
    SUPPORTED_BRANDS,
    SUPPORTED_PROCESSORS,
    normalize_brand,
    normalize_processor_brand,
)
from src.features.feature_engineering import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    PhoneFeatureEngineer,
)

USD_TO_VND_RATE = 25500.0

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT_DIR / "models" / "regression"
MODEL_BUNDLE_PATH = MODELS_DIR / "price_models_bundle.pkl"
MODEL_METADATA_PATH = MODELS_DIR / "model_metadata.json"
COMPARISON_REPORT_PATH = ROOT_DIR / "outputs" / "results" / "algorithm_comparison.json"

ALGORITHM_SLUGS = {
    "linear_regression": ("LinearRegression", "Linear Regression"),
    "ridge_regression": ("RidgeRegression", "Ridge Regression"),
    "knn_regressor": ("KNNRegressor", "KNN Regressor"),
    "random_forest": ("RandomForestRegressor", "Random Forest"),
    "gradient_boosting": ("GradientBoostingRegressor", "Gradient Boosting"),
}


def resolve_segment(price_usd: float) -> Dict[str, str]:
    if price_usd < 250.0:
        return {"code": "Budget", "label": "Giá rẻ"}
    if price_usd < 500.0:
        return {"code": "MidRange", "label": "Tầm trung"}
    if price_usd < 800.0:
        return {"code": "UpperMid", "label": "Cận cao cấp"}
    return {"code": "Flagship", "label": "Flagship"}


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
            ("num", StandardScaler(), NUMERIC_FEATURES),
        ]
    )


def build_candidate_pipelines(random_state: int = 42) -> Dict[str, Any]:
    candidates = {
        "LinearRegression": LinearRegression(),
        "RidgeRegression": Ridge(alpha=5.0),
        "KNNRegressor": KNeighborsRegressor(n_neighbors=7, weights="distance"),
        "RandomForestRegressor": RandomForestRegressor(
            n_estimators=250,
            max_depth=14,
            min_samples_leaf=2,
            random_state=random_state,
            n_jobs=-1,
        ),
        "GradientBoostingRegressor": GradientBoostingRegressor(
            n_estimators=200,
            learning_rate=0.06,
            max_depth=4,
            random_state=random_state,
        ),
    }

    pipelines: Dict[str, Any] = {}
    for name, estimator in candidates.items():
        pipe = Pipeline(
            steps=[
                ("features", PhoneFeatureEngineer()),
                ("preprocess", build_preprocessor()),
                ("regressor", estimator),
            ]
        )
        pipelines[name] = TransformedTargetRegressor(
            regressor=pipe,
            func=np.log1p,
            inverse_func=np.expm1,
        )
    return pipelines


def sync_bundle_from_individual_models() -> Dict[str, Any]:
    """Read individual models/regression/<slug>/<slug>_model.pkl and sync bundle + JSON."""
    trained_models: Dict[str, Any] = {}
    holdout_metrics: Dict[str, Any] = {}
    cv_summary: Dict[str, Any] = {}
    sample_meta: Dict[str, Any] = {}

    for slug, (algo_key, _) in ALGORITHM_SLUGS.items():
        algo_dir = MODELS_DIR / slug
        model_file = algo_dir / f"{slug}_model.pkl"
        metrics_file = algo_dir / "metrics.json"
        if not model_file.exists() or not metrics_file.exists():
            continue
        try:
            loaded_model = joblib.load(model_file)
            info = json.loads(metrics_file.read_text(encoding="utf-8"))
        except Exception:
            continue

        # Support both raw pipeline and dict-wrapped pipeline
        pipeline_obj = (
            loaded_model["pipeline"]
            if isinstance(loaded_model, dict) and "pipeline" in loaded_model
            else loaded_model
        )
        trained_models[algo_key] = pipeline_obj
        holdout_metrics[algo_key] = info["holdout_metrics"]
        cv_summary[algo_key] = info["cv_metrics"]
        sample_meta = info

    if not trained_models:
        return {"winner": None, "models": {}, "metrics": {}}

    winner = max(holdout_metrics.keys(), key=lambda k: holdout_metrics[k]["r2"])
    now_iso = datetime.now().isoformat(timespec="seconds")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    COMPARISON_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "winner": winner,
        "models": trained_models,
        "metrics": holdout_metrics,
        "trained_at": now_iso,
        "dataset_file": sample_meta.get("dataset_file", "cleaned_mobiles.csv"),
        "total_samples": sample_meta.get("total_samples", 0),
    }
    joblib.dump(bundle, MODEL_BUNDLE_PATH)

    metadata = {
        "winner": winner,
        "trained_at": now_iso,
        "dataset_file": bundle["dataset_file"],
        "total_samples": sample_meta.get("total_samples", 0),
        "train_samples": sample_meta.get("train_samples", 0),
        "test_samples": sample_meta.get("test_samples", 0),
        "features": FEATURE_COLUMNS,
        "target": "price_usd",
        "best_metrics": holdout_metrics[winner],
    }
    MODEL_METADATA_PATH.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    report = {
        "winner": winner,
        "trained_at": now_iso,
        "dataset_file": bundle["dataset_file"],
        "total_samples": metadata["total_samples"],
        "train_samples": metadata["train_samples"],
        "test_samples": metadata["test_samples"],
        "holdout_metrics": holdout_metrics,
        "cross_validation": {
            "folds": 5,
            "summary": cv_summary,
        },
    }
    COMPARISON_REPORT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return bundle


def sanitize_spec_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    brand = normalize_brand(payload.get("brand") or "Samsung")
    proc = payload.get("processor_brand")
    processor_brand = (
        proc if proc in SUPPORTED_PROCESSORS else normalize_processor_brand(proc, brand)
    )

    def _num(key: str, default: float, low: float, high: float) -> float:
        try:
            val = float(payload.get(key, default))
        except (TypeError, ValueError):
            val = default
        return float(min(max(val, low), high))

    ram_gb = _num("ram_gb", 8.0, 1.0, 32.0)
    storage_gb = _num("storage_gb", 128.0, 16.0, 2048.0)
    battery_mah = int(round(_num("battery_mah", 5000.0, 1500.0, 12000.0)))
    screen_inches = round(_num("screen_inches", 6.6, 4.0, 8.5), 2)
    back_cam_mp = round(_num("back_cam_mp", 50.0, 2.0, 250.0), 1)
    front_cam_mp = round(_num("front_cam_mp", 12.0, 2.0, 100.0), 1)
    weight_g = round(_num("weight_g", 190.0, 100.0, 400.0), 1)
    launched_year = int(round(_num("launched_year", 2025.0, 2016.0, 2026.0)))

    return {
        "brand": brand,
        "model_name": str(payload.get("model_name") or "").strip() or None,
        "processor_brand": processor_brand,
        "ram_gb": ram_gb,
        "storage_gb": storage_gb,
        "battery_mah": battery_mah,
        "screen_inches": screen_inches,
        "back_cam_mp": back_cam_mp,
        "front_cam_mp": front_cam_mp,
        "weight_g": weight_g,
        "launched_year": launched_year,
        "note": str(payload.get("note") or "").strip() or None,
    }


def _demo_baseline_estimate(spec: Dict[str, Any]) -> Dict[str, float]:
    """Calibrated parametric baseline for all 5 algorithms before training."""
    brand_factor = {
        "Apple": 1.52,
        "Samsung": 1.22,
        "Sony": 1.28,
        "Google": 1.18,
        "Asus": 1.16,
        "Huawei": 1.20,
        "OnePlus": 1.08,
        "Honor": 1.02,
        "Oppo": 0.98,
        "Vivo": 0.96,
        "Xiaomi": 0.92,
        "Motorola": 0.90,
        "Realme": 0.84,
        "Nokia": 0.82,
        "Tecno": 0.76,
        "Infinix": 0.74,
    }.get(spec["brand"], 0.95)

    proc_bonus = {
        "Apple Bionic": 195.0,
        "Snapdragon": 115.0,
        "Dimensity": 75.0,
        "Google Tensor": 105.0,
        "Exynos": 70.0,
        "Kirin": 85.0,
        "Helio": 15.0,
        "Unisoc": -10.0,
    }.get(spec["processor_brand"], 35.0)

    hardware_base = (
        95.0
        + spec["ram_gb"] * 22.5
        + (spec["storage_gb"] / 64.0) * 26.0
        + max(0.0, spec["screen_inches"] - 6.0) * 85.0
        + min(spec["back_cam_mp"], 200.0) * 0.85
        + min(spec["front_cam_mp"], 50.0) * 1.15
        + max(0.0, (spec["battery_mah"] - 4000.0) / 1000.0) * 24.0
        + proc_bonus
    )
    recency = max(0.72, 1.0 - max(0, 2025 - spec["launched_year"]) * 0.065)

    rf_pred = max(79.0, hardware_base * brand_factor * recency)
    gb_pred = max(79.0, rf_pred * 0.985 + 12.0)
    knn_pred = max(79.0, rf_pred * 0.965 + 8.0)
    ridge_pred = max(79.0, (hardware_base * 0.94 + (brand_factor - 1.0) * 310.0) * recency)
    lr_pred = max(79.0, (hardware_base * 0.96 + (brand_factor - 1.0) * 295.0) * recency)

    return {
        "RandomForestRegressor": round(rf_pred, 2),
        "GradientBoostingRegressor": round(gb_pred, 2),
        "KNNRegressor": round(knn_pred, 2),
        "RidgeRegression": round(ridge_pred, 2),
        "LinearRegression": round(lr_pred, 2),
    }


class PricePredictionEngine:
    """Loads trained scikit-learn regression models or runs demo baseline."""

    def __init__(self) -> None:
        self.bundle: Optional[Dict[str, Any]] = None
        self.metadata: Optional[Dict[str, Any]] = None
        self.comparison_report: Optional[Dict[str, Any]] = None
        self.reload()

    def reload(self) -> bool:
        self.bundle = None
        self.metadata = None
        self.comparison_report = None

        # Sync individual notebook outputs first if any exist
        sync_bundle_from_individual_models()

        if MODEL_METADATA_PATH.exists():
            try:
                self.metadata = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))
            except OSError:
                self.metadata = None

        if COMPARISON_REPORT_PATH.exists():
            try:
                self.comparison_report = json.loads(
                    COMPARISON_REPORT_PATH.read_text(encoding="utf-8")
                )
            except OSError:
                self.comparison_report = None

        if MODEL_BUNDLE_PATH.exists():
            try:
                self.bundle = joblib.load(MODEL_BUNDLE_PATH)
                return bool(self.bundle and self.bundle.get("models"))
            except Exception:
                self.bundle = None
        return False

    @property
    def is_trained(self) -> bool:
        return bool(self.bundle is not None and self.bundle.get("models"))

    def predict_one(self, raw_payload: Dict[str, Any]) -> Dict[str, Any]:
        spec = sanitize_spec_payload(raw_payload)
        row_df = pd.DataFrame([{col: spec[col] for col in FEATURE_COLUMNS}])

        model_labels = {
            "RandomForestRegressor": "Random Forest",
            "GradientBoostingRegressor": "Gradient Boosting",
            "KNNRegressor": "KNN Regressor",
            "RidgeRegression": "Ridge Regression",
            "LinearRegression": "Linear Regression",
        }

        if self.is_trained and self.bundle is not None:
            models_dict: Dict[str, Any] = self.bundle["models"]
            winner_key = self.bundle.get("winner", "RandomForestRegressor")
            if winner_key not in models_dict:
                winner_key = next(iter(models_dict.keys()))

            per_model_preds: Dict[str, float] = {}
            for key, model in models_dict.items():
                pred_val = float(model.predict(row_df)[0])
                per_model_preds[key] = round(max(49.0, pred_val), 2)

            primary_usd = per_model_preds[winner_key]
            r2_score_val = float(
                self.bundle.get("metrics", {})
                .get(winner_key, {})
                .get("r2", 0.91)
            )
            mae_val = float(
                self.bundle.get("metrics", {})
                .get(winner_key, {})
                .get("mae", primary_usd * 0.09)
            )
            mode = "trained_ml"
            primary_algo = winner_key
            confidence = round(min(max(r2_score_val, 0.50), 0.99), 4)
        else:
            per_model_preds = _demo_baseline_estimate(spec)
            primary_algo = "RandomForestRegressor"
            primary_usd = per_model_preds[primary_algo]
            mae_val = round(primary_usd * 0.085, 2)
            mode = "demo_baseline"
            confidence = 0.885

        min_usd = round(max(45.0, primary_usd - mae_val), 2)
        max_usd = round(primary_usd + mae_val, 2)
        price_vnd = round((primary_usd * USD_TO_VND_RATE) / 1000.0) * 1000.0
        segment = resolve_segment(primary_usd)

        comparisons: List[Dict[str, Any]] = []
        for key, pred_usd in per_model_preds.items():
            seg = resolve_segment(pred_usd)
            r2_m = (
                self.bundle.get("metrics", {}).get(key, {}).get("r2")
                if self.is_trained and self.bundle
                else None
            )
            comparisons.append(
                {
                    "algorithm_key": key,
                    "algorithm_label": model_labels.get(key, key),
                    "predicted_price_usd": pred_usd,
                    "predicted_price_vnd": round((pred_usd * USD_TO_VND_RATE) / 1000.0) * 1000.0,
                    "segment_code": seg["code"],
                    "segment_label": seg["label"],
                    "r2_score": round(float(r2_m), 4) if isinstance(r2_m, (int, float)) else None,
                    "is_primary": key == primary_algo,
                }
            )

        return {
            "spec": spec,
            "predicted_price_usd": primary_usd,
            "predicted_price_vnd": price_vnd,
            "price_range_usd": {"min": min_usd, "max": max_usd},
            "segment_code": segment["code"],
            "segment_label": segment["label"],
            "algorithm": primary_algo,
            "algorithm_label": model_labels.get(primary_algo, primary_algo),
            "confidence_score": confidence,
            "model_mode": mode,
            "model_ready": self.is_trained,
            "comparisons": comparisons,
            "algorithm_comparison": self.comparison_report,
        }


_engine: Optional[PricePredictionEngine] = None


def get_engine() -> PricePredictionEngine:
    global _engine
    if _engine is None:
        _engine = PricePredictionEngine()
    return _engine
