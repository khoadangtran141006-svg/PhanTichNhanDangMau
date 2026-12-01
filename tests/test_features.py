"""Unit tests for HOG + Spatial LBP + Color Histogram feature extraction."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data.preprocess_data import preprocess_image_bgr
from src.features.feature_extraction import (
    COLOR_DIM,
    HOG_DIM,
    LBP_DIM,
    TOTAL_FEATURE_DIM,
    extract_color_histogram,
    extract_combined_features,
    extract_hog_features,
    extract_lbp_features,
)


class TestFeatureExtractors(unittest.TestCase):
    def test_individual_and_combined_dimensions(self) -> None:
        img = np.random.randint(0, 255, size=(160, 200, 3), dtype=np.uint8)
        prep = preprocess_image_bgr(img)
        hog = extract_hog_features(prep)
        lbp = extract_lbp_features(prep)
        col = extract_color_histogram(prep)
        full = extract_combined_features(img)

        self.assertEqual(hog.shape, (HOG_DIM,))
        self.assertEqual(lbp.shape, (LBP_DIM,))
        self.assertEqual(col.shape, (COLOR_DIM,))
        self.assertEqual(full.shape, (TOTAL_FEATURE_DIM,))
        self.assertFalse(np.isnan(full).any())


if __name__ == "__main__":
    unittest.main()
