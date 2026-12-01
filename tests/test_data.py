"""Unit tests for dataset discovery (including YOLOv8/OBB & 6-class folders) and OpenCV preprocessing."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

import cv2
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data.preprocess_data import discover_dataset, preprocess_image_bgr
from src.data.split_data import split_train_test_stratified


class TestDataPipeline(unittest.TestCase):
    def test_discover_yolov8_obb_dataset_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "train" / "images").mkdir(parents=True)
            (root / "train" / "labels").mkdir(parents=True)
            (root / "data.yaml").write_text(
                "names: ['focused', 'looking_away', 'mobile_phone', 'no_person', 'talking', 'book']\n",
                encoding="utf-8",
            )
            dummy = np.full((100, 100, 3), 180, dtype=np.uint8)
            cv2.imwrite(str(root / "train" / "images" / "img1.jpg"), dummy)
            (root / "train" / "labels" / "img1.txt").write_text("2 0.1 0.1 0.5 0.1 0.5 0.8 0.1 0.8\n", encoding="utf-8")

            cv2.imwrite(str(root / "train" / "images" / "img2.jpg"), dummy)
            (root / "train" / "labels" / "img2.txt").write_text("0 0.2 0.2 0.7 0.2 0.7 0.9 0.2 0.9\n", encoding="utf-8")

            df, summary = discover_dataset(root)
            self.assertEqual(summary["total_images"], 2)
            self.assertEqual(summary["phone_count"], 1)
            self.assertEqual(summary["no_phone_count"], 1)
            self.assertEqual(int(df.loc[df["filename"] == "img1.jpg", "binary_class"].iloc[0]), 1)
            self.assertEqual(int(df.loc[df["filename"] == "img2.jpg", "binary_class"].iloc[0]), 0)

    def test_stratified_split_80_20(self) -> None:
        X = np.random.randn(50, 16).astype(np.float32)
        y = np.array([0] * 40 + [1] * 10, dtype=np.int64)
        X_tr, X_te, y_tr, y_te = split_train_test_stratified(X, y)
        self.assertEqual(len(X_tr), 40)
        self.assertEqual(len(X_te), 10)
        self.assertEqual(int((y_te == 1).sum()), 2)

    def test_preprocess_grayscale_and_rgba_inputs(self) -> None:
        gray = np.full((90, 90), 120, dtype=np.uint8)
        p_gray = preprocess_image_bgr(gray)
        self.assertEqual(p_gray.resized_bgr.shape, (128, 128, 3))

        rgba = np.full((90, 90, 4), 200, dtype=np.uint8)
        p_rgba = preprocess_image_bgr(rgba)
        self.assertEqual(p_rgba.equalized_uint8.shape, (128, 128))


if __name__ == "__main__":
    unittest.main()
