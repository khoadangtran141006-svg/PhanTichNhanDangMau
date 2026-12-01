"""Step 1 & Step 2: Dataset relabeling and OpenCV image preprocessing."""
from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd

IMAGE_SIZE: Tuple[int, int] = (128, 128)
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

CLASS_NAMES = {
    0: "no_phone",
    1: "phone",
}

STATUS_LABELS_VI = {
    0: "Không sử dụng điện thoại (Hợp lệ)",
    1: "Phát hiện sử dụng điện thoại (Cảnh báo)",
}

# Keywords identifying positive class ("phone" = 1) when relabeling 6-class Online Proctoring datasets
PHONE_POSITIVE_KEYWORDS = (
    "phone",
    "mobile",
    "cellphone",
    "cell_phone",
    "mobile_phone",
    "using_phone",
    "handset",
    "smartphone",
    "gadget",
)

NEGATIVE_EXACT_NAMES = {
    "no_phone",
    "nophone",
    "not_phone",
    "notphone",
    "without_phone",
    "0",
}


@dataclass
class PreprocessedImage:
    """Outputs of Step 2 OpenCV image preprocessing."""

    original_shape: Tuple[int, int, int]
    resized_bgr: np.ndarray          # (128, 128, 3) uint8
    gray_uint8: np.ndarray           # (128, 128) uint8
    equalized_uint8: np.ndarray      # (128, 128) uint8 — histogram equalized
    normalized_gray: np.ndarray      # (128, 128) float32 in [0, 1]
    normalized_bgr: np.ndarray       # (128, 128, 3) float32 in [0, 1]


def map_raw_class_to_binary(raw_class: str) -> Tuple[int, str]:
    """Relabel 6-class Online Proctoring System folder/label into binary 'phone' (1) vs 'no_phone' (0)."""
    cleaned = str(raw_class or "").strip().lower()
    normalized = re.sub(r"[\s\-]+", "_", cleaned)

    if normalized in NEGATIVE_EXACT_NAMES or normalized.startswith(("no_phone", "not_phone", "without_phone")):
        return 0, "no_phone"

    if normalized == "1":
        return 1, "phone"

    for kw in PHONE_POSITIVE_KEYWORDS:
        if kw in normalized:
            return 1, "phone"

    return 0, "no_phone"


def decode_image_bytes(raw_bytes: bytes) -> np.ndarray:
    """Decode raw JPEG/PNG/WebP bytes into a 3-channel BGR OpenCV image."""
    if not raw_bytes:
        raise ValueError("Dữ liệu ảnh trống.")
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise ValueError("Không thể giải mã tệp ảnh. Vui lòng dùng định dạng JPG, PNG hoặc WebP hợp lệ.")
    return img


def decode_base64_image(data_url_or_b64: str) -> np.ndarray:
    """Decode base64 string or data:image/...;base64,... URL into BGR image."""
    if not data_url_or_b64 or not str(data_url_or_b64).strip():
        raise ValueError("Chuỗi ảnh base64 trống.")
    text = str(data_url_or_b64).strip()
    if "," in text and text.lower().startswith("data:image"):
        text = text.split(",", 1)[1]
    try:
        raw = base64.b64decode(text)
    except Exception as exc:
        raise ValueError("Chuỗi base64 không hợp lệ.") from exc
    return decode_image_bytes(raw)


def load_image_bgr(path: str | Path) -> np.ndarray:
    """Unicode-safe OpenCV image reader on Windows."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp ảnh: {file_path}")
    raw_bytes = file_path.read_bytes()
    return decode_image_bytes(raw_bytes)


def preprocess_image_bgr(
    image_bgr: np.ndarray,
    target_size: Tuple[int, int] = IMAGE_SIZE,
) -> PreprocessedImage:
    """Execute Step 2 OpenCV pipeline:
    1. Resize to fixed 128x128
    2. Convert to Grayscale
    3. Histogram Equalization (reduce uneven room lighting impact)
    4. Normalize pixels to [0, 1]
    """
    if image_bgr is None or getattr(image_bgr, "size", 0) == 0:
        raise ValueError("Ảnh đầu vào không hợp lệ.")

    if image_bgr.ndim == 2:
        image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
    elif image_bgr.shape[2] == 4:
        image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_BGRA2BGR)

    orig_shape = (int(image_bgr.shape[0]), int(image_bgr.shape[1]), int(image_bgr.shape[2]))
    resized_bgr = cv2.resize(image_bgr, target_size, interpolation=cv2.INTER_AREA)
    gray_uint8 = cv2.cvtColor(resized_bgr, cv2.COLOR_BGR2GRAY)
    equalized_uint8 = cv2.equalizeHist(gray_uint8)

    normalized_gray = equalized_uint8.astype(np.float32) / 255.0
    normalized_bgr = resized_bgr.astype(np.float32) / 255.0

    return PreprocessedImage(
        original_shape=orig_shape,
        resized_bgr=resized_bgr,
        gray_uint8=gray_uint8,
        equalized_uint8=equalized_uint8,
        normalized_gray=normalized_gray,
        normalized_bgr=normalized_bgr,
    )


def _encode_png_data_url(img: np.ndarray) -> str:
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        return ""
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def encode_preprocessing_stages_base64(prep: PreprocessedImage) -> Dict[str, str]:
    """Generate visual PNG previews of each Step 2 OpenCV stage for UI & Demo."""
    sobel_x = cv2.Sobel(prep.equalized_uint8, cv2.CV_32F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(prep.equalized_uint8, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = cv2.magnitude(sobel_x, sobel_y)
    max_val = float(np.max(grad_mag)) if grad_mag.size else 1.0
    grad_vis = np.clip((grad_mag / max(max_val, 1.0)) * 255.0, 0, 255).astype(np.uint8)

    return {
        "resized_128": _encode_png_data_url(prep.resized_bgr),
        "grayscale": _encode_png_data_url(prep.gray_uint8),
        "equalized_hist": _encode_png_data_url(prep.equalized_uint8),
        "hog_gradient_preview": _encode_png_data_url(grad_vis),
    }


def _scan_roboflow_csv_folder(csv_path: Path) -> List[Dict[str, Any]]:
    """Parse Roboflow / Kaggle _classes.csv or labels.csv format if present."""
    records: List[Dict[str, Any]] = []
    try:
        df = pd.read_csv(csv_path)
    except Exception:
        return records

    if df.empty or "filename" not in [c.strip().lower() for c in df.columns]:
        return records

    col_map = {c.strip().lower(): c for c in df.columns}
    fn_col = col_map["filename"]
    other_cols = [c for c in df.columns if c != fn_col]

    parent = csv_path.parent
    for _, row in df.iterrows():
        img_file = parent / str(row[fn_col]).strip()
        if not img_file.is_file():
            continue

        if len(other_cols) == 1:
            raw_cls = str(row[other_cols[0]])
        else:
            active = []
            for c in other_cols:
                try:
                    if float(row[c]) >= 0.5:
                        active.append(str(c).strip())
                except (TypeError, ValueError):
                    pass
            raw_cls = active[0] if active else "normal"
            for cand in active:
                if map_raw_class_to_binary(cand)[0] == 1:
                    raw_cls = cand
                    break

        bin_cls, bin_lbl = map_raw_class_to_binary(raw_cls)
        records.append(
            {
                "filepath": str(img_file.resolve()),
                "filename": img_file.name,
                "original_class": raw_cls,
                "binary_class": bin_cls,
                "binary_label": bin_lbl,
            }
        )
    return records


def _parse_simple_yaml_names(yaml_path: Path) -> Dict[int, str]:
    """Lightweight parser for Roboflow/Ultralytics data.yaml class names (no PyYAML required)."""
    text = yaml_path.read_text(encoding="utf-8", errors="ignore")
    names_map: Dict[int, str] = {}

    # Format 1: names: ['cls0', 'cls1', ...]
    inline_match = re.search(r"names\s*:\s*\[([^\]]+)\]", text)
    if inline_match:
        raw_items = inline_match.group(1).split(",")
        for idx, item in enumerate(raw_items):
            cleaned = item.strip().strip("'\"")
            if cleaned:
                names_map[idx] = cleaned
        return names_map

    # Format 2: block list or indexed dict under names:
    in_names = False
    list_idx = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.match(r"^names\s*:\s*$", stripped):
            in_names = True
            continue
        if in_names:
            kv = re.match(r"^(\d+)\s*:\s*(.+)$", stripped)
            if kv:
                names_map[int(kv.group(1))] = kv.group(2).strip().strip("'\"")
                continue
            bullet = re.match(r"^-\s*(.+)$", stripped)
            if bullet:
                names_map[list_idx] = bullet.group(1).strip().strip("'\"")
                list_idx += 1
                continue
            if ":" in stripped and not line.startswith((" ", "\t")):
                break
    return names_map


def _scan_yolo_dataset_folder(yaml_path: Path) -> List[Dict[str, Any]]:
    """Support Roboflow YOLOv8 / YOLOv8-OBB dataset layout (data.yaml + train/valid/test/images & labels)."""
    names_map = _parse_simple_yaml_names(yaml_path)
    if not names_map:
        return []

    dataset_root = yaml_path.parent
    records: List[Dict[str, Any]] = []

    for img_path in sorted(dataset_root.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        parts_lower = [p.lower() for p in img_path.relative_to(dataset_root).parts]
        if "images" not in parts_lower:
            continue

        # Locate matching label .txt inside sibling 'labels' directory
        rel_parts = list(img_path.relative_to(dataset_root).parts)
        img_idx = [i for i, p in enumerate(rel_parts) if p.lower() == "images"][-1]
        lbl_parts = rel_parts[:img_idx] + ["labels"] + rel_parts[img_idx + 1 :]
        lbl_path = dataset_root.joinpath(*lbl_parts).with_suffix(".txt")

        class_ids: List[int] = []
        if lbl_path.is_file():
            for line in lbl_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                tokens = line.strip().split()
                if tokens:
                    try:
                        class_ids.append(int(float(tokens[0])))
                    except ValueError:
                        pass

        if not class_ids:
            raw_cls = "no_object"
        else:
            mapped_names = [names_map.get(cid, f"class_{cid}") for cid in class_ids]
            raw_cls = mapped_names[0]
            for cand in mapped_names:
                if map_raw_class_to_binary(cand)[0] == 1:
                    raw_cls = cand
                    break

        bin_cls, bin_lbl = map_raw_class_to_binary(raw_cls)
        records.append(
            {
                "filepath": str(img_path.resolve()),
                "filename": img_path.name,
                "original_class": raw_cls,
                "binary_class": bin_cls,
                "binary_label": bin_lbl,
            }
        )
    return records


def discover_dataset(raw_dir: str | Path) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Scan data/raw/ for Online Proctoring System (6-class folders, _classes.csv, or YOLOv8/OBB) and relabel."""
    root = Path(raw_dir)
    columns = ["filepath", "filename", "original_class", "binary_class", "binary_label"]
    if not root.exists():
        empty = pd.DataFrame(columns=columns)
        return empty, {
            "ready": False,
            "total_images": 0,
            "phone_count": 0,
            "no_phone_count": 0,
            "original_classes": {},
            "raw_dir": str(root),
        }

    records: List[Dict[str, Any]] = []
    seen_paths = set()

    # 1. Check Roboflow/Ultralytics YOLOv8 / YOLOv8-OBB data.yaml first
    for yaml_file in sorted(root.rglob("data.yaml")):
        for rec in _scan_yolo_dataset_folder(yaml_file):
            if rec["filepath"] not in seen_paths:
                seen_paths.add(rec["filepath"])
                records.append(rec)

    # 2. Check Roboflow/Kaggle _classes.csv files
    for csv_file in sorted(root.rglob("*.csv")):
        if csv_file.name.lower() in {"_classes.csv", "labels.csv", "annotations.csv"}:
            for rec in _scan_roboflow_csv_folder(csv_file):
                if rec["filepath"] not in seen_paths:
                    seen_paths.add(rec["filepath"])
                    records.append(rec)

    # 2. Scan class folders recursively
    split_names = {"train", "test", "valid", "val", "validation", "images", "raw"}
    for img_path in sorted(root.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        resolved = str(img_path.resolve())
        if resolved in seen_paths:
            continue

        rel_parts = img_path.relative_to(root).parts[:-1]
        if not rel_parts:
            continue

        # Pick innermost meaningful class folder name
        raw_cls = rel_parts[-1]
        if raw_cls.lower() in split_names and len(rel_parts) >= 2:
            raw_cls = rel_parts[-2]

        bin_cls, bin_lbl = map_raw_class_to_binary(raw_cls)
        seen_paths.add(resolved)
        records.append(
            {
                "filepath": resolved,
                "filename": img_path.name,
                "original_class": raw_cls,
                "binary_class": bin_cls,
                "binary_label": bin_lbl,
            }
        )

    df = pd.DataFrame(records, columns=columns)
    orig_counts = (
        df["original_class"].value_counts().to_dict() if not df.empty else {}
    )
    phone_cnt = int((df["binary_class"] == 1).sum()) if not df.empty else 0
    no_phone_cnt = int((df["binary_class"] == 0).sum()) if not df.empty else 0

    summary = {
        "ready": bool(len(df) >= 20 and phone_cnt >= 5 and no_phone_cnt >= 5),
        "total_images": int(len(df)),
        "phone_count": phone_cnt,
        "no_phone_count": no_phone_cnt,
        "original_classes": {str(k): int(v) for k, v in orig_counts.items()},
        "raw_dir": str(root),
    }
    return df, summary
