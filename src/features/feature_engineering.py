"""Domain feature engineering transformer for smartphone price regression."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

CATEGORICAL_FEATURES = ["brand", "processor_brand"]
NUMERIC_FEATURES = [
    "ram_gb",
    "storage_gb",
    "battery_mah",
    "screen_inches",
    "back_cam_mp",
    "front_cam_mp",
    "weight_g",
    "launched_year",
    "memory_score",
    "camera_total_mp",
    "battery_density",
    "device_age",
]


class PhoneFeatureEngineer(BaseEstimator, TransformerMixin):
    """Creates interaction features capturing hardware tier and recency."""

    def __init__(self, reference_year: int = 2025):
        self.reference_year = reference_year

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy()
        ram = pd.to_numeric(df["ram_gb"], errors="coerce").fillna(8.0)
        storage = pd.to_numeric(df["storage_gb"], errors="coerce").fillna(128.0)
        battery = pd.to_numeric(df["battery_mah"], errors="coerce").fillna(5000.0)
        weight = pd.to_numeric(df["weight_g"], errors="coerce").fillna(190.0)
        back_cam = pd.to_numeric(df["back_cam_mp"], errors="coerce").fillna(50.0)
        front_cam = pd.to_numeric(df["front_cam_mp"], errors="coerce").fillna(12.0)
        year = pd.to_numeric(df["launched_year"], errors="coerce").fillna(2024.0)

        df["memory_score"] = ram * np.log2(np.maximum(storage, 16.0))
        df["camera_total_mp"] = back_cam + front_cam
        df["battery_density"] = battery / np.maximum(weight, 100.0)
        df["device_age"] = np.maximum(0.0, float(self.reference_year) - year)
        return df[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
