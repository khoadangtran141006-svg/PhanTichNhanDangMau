"""Data cleaning utilities for Mobiles Dataset (2025)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    "brand",
    "processor_brand",
    "ram_gb",
    "storage_gb",
    "battery_mah",
    "screen_inches",
    "back_cam_mp",
    "front_cam_mp",
    "weight_g",
    "launched_year",
]

TARGET_COLUMN = "price_usd"

SUPPORTED_BRANDS = [
    "Apple",
    "Samsung",
    "Xiaomi",
    "Oppo",
    "Vivo",
    "Realme",
    "OnePlus",
    "Google",
    "Honor",
    "Huawei",
    "Motorola",
    "Sony",
    "Asus",
    "Nokia",
    "Infinix",
    "Tecno",
]

SUPPORTED_PROCESSORS = [
    "Apple Bionic",
    "Snapdragon",
    "Dimensity",
    "Helio",
    "Exynos",
    "Google Tensor",
    "Kirin",
    "Unisoc",
    "Other",
]


def _extract_first_float(value: object, default: float = np.nan) -> float:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return default
    text = str(value).replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    if not match:
        return default
    return float(match.group(1))


def _extract_max_float(value: object, default: float = np.nan) -> float:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return default
    text = str(value).replace(",", "")
    matches = re.findall(r"(\d+(?:\.\d+)?)", text)
    if not matches:
        return default
    return max(float(m) for m in matches)


def extract_storage_gb(model_name: object, fallback_ram: float = 8.0) -> float:
    """Extract storage capacity (GB/TB) from Model Name like 'iPhone 16 Pro 256GB'."""
    if model_name is not None:
        text = str(model_name)
        tb_match = re.search(r"(\d+)\s*TB", text, flags=re.IGNORECASE)
        if tb_match:
            return float(tb_match.group(1)) * 1024.0
        gb_matches = [float(x) for x in re.findall(r"(\d+)\s*GB", text, flags=re.IGNORECASE)]
        storage_candidates = [g for g in gb_matches if g >= 32]
        if storage_candidates:
            return max(storage_candidates)
    if fallback_ram >= 16:
        return 512.0
    if fallback_ram >= 12:
        return 256.0
    if fallback_ram >= 6:
        return 128.0
    return 64.0


def normalize_processor_brand(processor: object, brand: object = "") -> str:
    text = str(processor or "").lower()
    brand_text = str(brand or "").lower()
    if "bionic" in text or re.search(r"\ba1[4-9]\b", text) or brand_text == "apple":
        return "Apple Bionic"
    if "snapdragon" in text or "qualcomm" in text:
        return "Snapdragon"
    if "dimensity" in text:
        return "Dimensity"
    if "helio" in text or "mediatek" in text:
        return "Helio"
    if "exynos" in text:
        return "Exynos"
    if "tensor" in text:
        return "Google Tensor"
    if "kirin" in text:
        return "Kirin"
    if "unisoc" in text or "tiger" in text:
        return "Unisoc"
    return "Other"


def normalize_brand(brand: object) -> str:
    text = str(brand or "").strip()
    if not text:
        return "Other"
    mapping = {b.lower(): b for b in SUPPORTED_BRANDS}
    mapping["poco"] = "Xiaomi"
    mapping["redmi"] = "Xiaomi"
    mapping["iqoo"] = "Vivo"
    return mapping.get(text.lower(), text.title())


def load_and_clean_dataset(csv_path: str | Path) -> pd.DataFrame:
    """Load raw Kaggle Mobiles Dataset (2025) or pre-cleaned CSV into standard columns."""
    path = Path(csv_path)
    df = None
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            df = pd.read_csv(path, encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    if df is None:
        raise ValueError(f"Không thể đọc file CSV: {path}")

    cols_lower = {c.strip().lower(): c for c in df.columns}

    # Case 1: Already standardized columns
    if all(col in cols_lower for col in FEATURE_COLUMNS):
        out = pd.DataFrame()
        for col in FEATURE_COLUMNS:
            out[col] = df[cols_lower[col]]
        if TARGET_COLUMN in cols_lower:
            out[TARGET_COLUMN] = pd.to_numeric(df[cols_lower[TARGET_COLUMN]], errors="coerce")
        return _post_clean(out, require_target=TARGET_COLUMN in out.columns)

    # Case 2: Kaggle "Mobiles Dataset (2025)" raw columns
    def pick(*candidates: str) -> Optional[str]:
        for cand in candidates:
            if cand.lower() in cols_lower:
                return cols_lower[cand.lower()]
        return None

    col_brand = pick("Company Name", "brand", "brand_name", "Company")
    col_model = pick("Model Name", "model", "Name")
    col_weight = pick("Mobile Weight", "weight_g", "weight")
    col_ram = pick("RAM", "ram_gb", "ram_capacity")
    col_front = pick("Front Camera", "front_cam_mp", "primary_camera_front")
    col_back = pick("Back Camera", "back_cam_mp", "primary_camera_rear")
    col_proc = pick("Processor", "processor_brand")
    col_batt = pick("Battery Capacity", "battery_mah", "battery_capacity")
    col_screen = pick("Screen Size", "screen_inches", "screen_size")
    col_year = pick("Launched Year", "launched_year", "year")
    col_price = pick("Launched Price (USA)", "price_usd", "Price", "price")
    col_storage = pick("storage_gb", "internal_memory", "ROM")

    if not col_brand or not col_ram:
        raise ValueError(
            "File CSV thiếu các cột bắt buộc (ví dụ: 'Company Name'/'brand' và 'RAM'/'ram_gb')."
        )

    out = pd.DataFrame()
    out["brand"] = df[col_brand].apply(normalize_brand)
    out["model_name"] = df[col_model].astype(str) if col_model else ""
    out["ram_gb"] = df[col_ram].apply(_extract_first_float)

    if col_storage:
        out["storage_gb"] = df[col_storage].apply(_extract_first_float)
    else:
        out["storage_gb"] = [
            extract_storage_gb(m, r if not np.isnan(r) else 8.0)
            for m, r in zip(out["model_name"], out["ram_gb"])
        ]

    raw_proc = df[col_proc] if col_proc else pd.Series(["Other"] * len(df))
    out["processor_brand"] = [
        normalize_processor_brand(p, b) for p, b in zip(raw_proc, out["brand"])
    ]
    out["battery_mah"] = df[col_batt].apply(_extract_first_float) if col_batt else 5000.0
    out["screen_inches"] = df[col_screen].apply(_extract_first_float) if col_screen else 6.5
    out["back_cam_mp"] = df[col_back].apply(_extract_max_float) if col_back else 50.0
    out["front_cam_mp"] = df[col_front].apply(_extract_max_float) if col_front else 12.0
    out["weight_g"] = df[col_weight].apply(_extract_first_float) if col_weight else 190.0
    out["launched_year"] = (
        df[col_year].apply(lambda v: _extract_first_float(v, 2024.0))
        if col_year
        else 2024.0
    )

    if col_price:
        out[TARGET_COLUMN] = df[col_price].apply(_extract_first_float)

    return _post_clean(out, require_target=col_price is not None)


def _post_clean(df: pd.DataFrame, require_target: bool = True) -> pd.DataFrame:
    cleaned = df.copy()
    cleaned["brand"] = cleaned["brand"].apply(normalize_brand)
    cleaned["processor_brand"] = [
        p if p in SUPPORTED_PROCESSORS else normalize_processor_brand(p, b)
        for p, b in zip(cleaned["processor_brand"], cleaned["brand"])
    ]

    defaults = {
        "ram_gb": 8.0,
        "storage_gb": 128.0,
        "battery_mah": 5000.0,
        "screen_inches": 6.5,
        "back_cam_mp": 50.0,
        "front_cam_mp": 12.0,
        "weight_g": 190.0,
        "launched_year": 2024.0,
    }
    for col, fallback in defaults.items():
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
        median_val = cleaned[col].median()
        cleaned[col] = cleaned[col].fillna(fallback if np.isnan(median_val) else median_val)

    cleaned["ram_gb"] = cleaned["ram_gb"].clip(1.0, 32.0)
    cleaned["storage_gb"] = cleaned["storage_gb"].clip(16.0, 2048.0)
    cleaned["battery_mah"] = cleaned["battery_mah"].clip(1500.0, 12000.0).round().astype(int)
    cleaned["screen_inches"] = cleaned["screen_inches"].clip(4.0, 8.5)
    cleaned["back_cam_mp"] = cleaned["back_cam_mp"].clip(2.0, 250.0)
    cleaned["front_cam_mp"] = cleaned["front_cam_mp"].clip(2.0, 100.0)
    cleaned["weight_g"] = cleaned["weight_g"].clip(100.0, 400.0)
    cleaned["launched_year"] = cleaned["launched_year"].clip(2016, 2026).round().astype(int)

    if require_target and TARGET_COLUMN in cleaned.columns:
        cleaned[TARGET_COLUMN] = pd.to_numeric(cleaned[TARGET_COLUMN], errors="coerce")
        cleaned = cleaned.dropna(subset=[TARGET_COLUMN])
        # Filter unrealistic tablet/luxury edition outliers outside $50 - $3000
        cleaned = cleaned[(cleaned[TARGET_COLUMN] >= 50.0) & (cleaned[TARGET_COLUMN] <= 3000.0)]

    return cleaned.reset_index(drop=True)
