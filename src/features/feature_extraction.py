"""Step 3: Feature Extraction combining HOG + LBP + Color Histogram (2,164 dims)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
import pandas as pd

from src.data.preprocess_data import (
    IMAGE_SIZE,
    PreprocessedImage,
    load_image_bgr,
    preprocess_image_bgr,
)

# HOG configuration on 128x128 image -> 8x8 cells (16x16 px), 2x2 cell blocks -> 7*7*4*9 = 1764 dims
HOG_WIN_SIZE = IMAGE_SIZE
HOG_BLOCK_SIZE = (32, 32)
HOG_BLOCK_STRIDE = (16, 16)
HOG_CELL_SIZE = (16, 16)
HOG_NBINS = 9
HOG_DIM = 1764

# Spatial LBP configuration: 4x4 spatial grid x 16 histogram bins = 256 dims
LBP_GRID = (4, 4)
LBP_BINS_PER_CELL = 16
LBP_DIM = LBP_GRID[0] * LBP_GRID[1] * LBP_BINS_PER_CELL  # 256

# Color Histogram configuration: HSV (32*3 = 96) + RGB (16*3 = 48) = 144 dims
HSV_BINS = 32
RGB_BINS = 16
COLOR_DIM = HSV_BINS * 3 + RGB_BINS * 3  # 144

TOTAL_FEATURE_DIM = HOG_DIM + LBP_DIM + COLOR_DIM  # 2,164 dims


def extract_hog_features(prep: PreprocessedImage) -> np.ndarray:
    """Extract 1,764-D Dalal-Triggs HOG descriptor (compatible with OpenCV 4.x & 5.x).
    - Gradients via Sobel (Gx, Gy) on normalized [0, 1] grayscale 128x128 image
    - Unsigned orientations in [0, 180) quantized into 9 bins across 8x8 cells (16x16 px each)
    - 2x2 cell blocks with stride 1 cell (7x7 blocks) + L2-Hys normalization -> 7*7*36 = 1,764 dims
    """
    img = prep.normalized_gray
    gx = cv2.Sobel(img, cv2.CV_32F, 1, 0, ksize=1)
    gy = cv2.Sobel(img, cv2.CV_32F, 0, 1, ksize=1)
    mag = cv2.magnitude(gx, gy)
    angle = (cv2.phase(gx, gy, angleInDegrees=True)) % 180.0

    cell_h, cell_w = HOG_CELL_SIZE
    n_cells_y = img.shape[0] // cell_h  # 8
    n_cells_x = img.shape[1] // cell_w  # 8

    # Linear interpolation between adjacent orientation bins (vectorized per cell grid)
    bin_width = 180.0 / HOG_NBINS  # 20 degrees
    scaled_ang = angle / bin_width
    bin0 = (np.floor(scaled_ang).astype(np.int32)) % HOG_NBINS
    bin1 = (bin0 + 1) % HOG_NBINS
    frac = scaled_ang - np.floor(scaled_ang)

    w0 = mag * (1.0 - frac)
    w1 = mag * frac

    cell_hists = np.zeros((n_cells_y, n_cells_x, HOG_NBINS), dtype=np.float32)
    b0_cells = bin0.reshape(n_cells_y, cell_h, n_cells_x, cell_w)
    b1_cells = bin1.reshape(n_cells_y, cell_h, n_cells_x, cell_w)
    w0_cells = w0.reshape(n_cells_y, cell_h, n_cells_x, cell_w)
    w1_cells = w1.reshape(n_cells_y, cell_h, n_cells_x, cell_w)

    for b in range(HOG_NBINS):
        cell_hists[:, :, b] = (
            np.sum(w0_cells * (b0_cells == b), axis=(1, 3))
            + np.sum(w1_cells * (b1_cells == b), axis=(1, 3))
        )

    # 2x2 block L2-Hys normalization -> (7, 7, 2, 2, 9) -> 1,764 dims
    blocks = np.lib.stride_tricks.sliding_window_view(cell_hists, (2, 2), axis=(0, 1))
    blocks = blocks.reshape(n_cells_y - 1, n_cells_x - 1, -1).astype(np.float32)
    norms = np.linalg.norm(blocks, axis=2, keepdims=True) + 1e-5
    normalized_blocks = np.clip(blocks / norms, 0.0, 0.2)
    norms2 = np.linalg.norm(normalized_blocks, axis=2, keepdims=True) + 1e-5
    normalized_blocks = normalized_blocks / norms2

    return normalized_blocks.reshape(-1).astype(np.float32)


def compute_lbp_map(gray_norm: np.ndarray) -> np.ndarray:
    """Vectorized 3x3 8-neighbor Local Binary Pattern (P=8, R=1) on normalized [0,1] image."""
    padded = np.pad(gray_norm, pad_width=1, mode="edge")
    center = padded[1:-1, 1:-1]

    codes = np.zeros(center.shape, dtype=np.uint8)
    neighbors = [
        (0, 0, 128),  # top-left
        (0, 1, 64),   # top
        (0, 2, 32),   # top-right
        (1, 2, 16),   # right
        (2, 2, 8),    # bottom-right
        (2, 1, 4),    # bottom
        (2, 0, 2),    # bottom-left
        (1, 0, 1),    # left
    ]
    h, w = center.shape
    for dy, dx, weight in neighbors:
        neigh = padded[dy : dy + h, dx : dx + w]
        codes |= ((neigh >= center).astype(np.uint8) * weight)
    return codes


def extract_lbp_features(prep: PreprocessedImage) -> np.ndarray:
    """Extract 256-D Spatial LBP texture descriptor (4x4 grid x 16 normalized bins)."""
    lbp_map = compute_lbp_map(prep.normalized_gray)
    h, w = lbp_map.shape
    gh, gw = LBP_GRID
    cell_h, cell_w = h // gh, w // gw

    hists: List[np.ndarray] = []
    for r in range(gh):
        for c in range(gw):
            patch = lbp_map[r * cell_h : (r + 1) * cell_h, c * cell_w : (c + 1) * cell_w]
            hist, _ = np.histogram(patch, bins=LBP_BINS_PER_CELL, range=(0, 256))
            hist_f = hist.astype(np.float32)
            hist_f /= float(np.sum(hist_f)) + 1e-7
            hists.append(hist_f)

    return np.concatenate(hists).astype(np.float32)


def extract_color_histogram(prep: PreprocessedImage) -> np.ndarray:
    """Extract 144-D normalized Color Histogram across HSV (3x32) and BGR/RGB (3x16)."""
    hsv = cv2.cvtColor(prep.resized_bgr, cv2.COLOR_BGR2HSV)
    parts: List[np.ndarray] = []

    hsv_ranges = [(0, 180), (0, 256), (0, 256)]
    for ch, (low, high) in enumerate(hsv_ranges):
        hist = cv2.calcHist([hsv], [ch], None, [HSV_BINS], [low, high]).reshape(-1)
        hist = hist.astype(np.float32) / (float(np.sum(hist)) + 1e-7)
        parts.append(hist)

    # Normalized [0, 1] RGB channels
    for ch in (2, 1, 0):  # R, G, B order
        channel_vals = prep.normalized_bgr[:, :, ch]
        hist, _ = np.histogram(channel_vals, bins=RGB_BINS, range=(0.0, 1.0))
        hist_f = hist.astype(np.float32) / (float(np.sum(hist)) + 1e-7)
        parts.append(hist_f)

    return np.concatenate(parts).astype(np.float32)


def extract_combined_features_from_prep(prep: PreprocessedImage) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Fuse HOG + LBP + Color Histogram into a single 2,164-D vector plus breakdown metadata."""
    hog_vec = extract_hog_features(prep)
    lbp_vec = extract_lbp_features(prep)
    color_vec = extract_color_histogram(prep)

    combined = np.concatenate([hog_vec, lbp_vec, color_vec]).astype(np.float32)

    hog_norm = float(np.linalg.norm(hog_vec))
    lbp_norm = float(np.linalg.norm(lbp_vec))
    color_norm = float(np.linalg.norm(color_vec))
    total_norm = hog_norm + lbp_norm + color_norm + 1e-8

    breakdown = {
        "total_dimension": int(combined.shape[0]),
        "hog_dim": int(hog_vec.shape[0]),
        "lbp_dim": int(lbp_vec.shape[0]),
        "color_dim": int(color_vec.shape[0]),
        "hog_energy_pct": round((hog_norm / total_norm) * 100.0, 2),
        "lbp_energy_pct": round((lbp_norm / total_norm) * 100.0, 2),
        "color_energy_pct": round((color_norm / total_norm) * 100.0, 2),
        "hog_mean": round(float(np.mean(hog_vec)), 4),
        "lbp_entropy": round(
            float(-np.sum(lbp_vec * np.log2(np.maximum(lbp_vec, 1e-8))) / LBP_GRID[0] / LBP_GRID[1]),
            4,
        ),
        "dark_pixel_ratio": round(float(np.mean(prep.normalized_gray < 0.22)), 4),
    }
    return combined, breakdown


def extract_combined_features(image_bgr: np.ndarray) -> np.ndarray:
    """Convenience function: BGR image -> Step 2 Preprocess -> Step 3 2,164-D feature vector."""
    prep = preprocess_image_bgr(image_bgr)
    vec, _ = extract_combined_features_from_prep(prep)
    return vec


def build_or_load_feature_cache(
    manifest_df: pd.DataFrame,
    cache_npz_path: str | Path,
    force_rebuild: bool = False,
) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """Extract 2,164-D features for all dataset images and cache to .npz for fast Notebook reuse."""
    cache_path = Path(cache_npz_path)
    if cache_path.is_file() and not force_rebuild:
        data = np.load(cache_path, allow_pickle=False)
        if "X" in data and "y" in data and len(data["y"]) == len(manifest_df):
            filenames = [str(f) for f in data["filenames"].tolist()] if "filenames" in data else []
            return data["X"].astype(np.float32), data["y"].astype(np.int64), filenames

    features_list: List[np.ndarray] = []
    labels_list: List[int] = []
    valid_filenames: List[str] = []

    for _, row in manifest_df.iterrows():
        try:
            img = load_image_bgr(row["filepath"])
            vec = extract_combined_features(img)
            features_list.append(vec)
            labels_list.append(int(row["binary_class"]))
            valid_filenames.append(str(row["filename"]))
        except Exception:
            continue

    if not features_list:
        raise ValueError("Không trích xuất được đặc trưng từ bất kỳ ảnh hợp lệ nào trong data/raw/.")

    X = np.vstack(features_list).astype(np.float32)
    y = np.asarray(labels_list, dtype=np.int64)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        cache_path,
        X=X,
        y=y,
        filenames=np.asarray(valid_filenames, dtype="U256"),
    )
    return X, y, valid_filenames
