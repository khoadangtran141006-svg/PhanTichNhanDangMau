"""Unit tests for the 4 classifiers and evaluation metrics."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.evaluation.metrics import compute_classification_metrics
from src.models.classification import build_candidate_pipelines


class TestClassificationModels(unittest.TestCase):
    def test_fit_predict_all_four_models(self) -> None:
        rng = np.random.default_rng(7)
        X = rng.normal(size=(48, 32)).astype(np.float32)
        y = np.array([0, 1] * 24, dtype=np.int64)
        X[y == 1] += 1.5

        pipes = build_candidate_pipelines(random_state=42)
        for name, pipe in pipes.items():
            pipe.fit(X, y)
            preds = pipe.predict(X[:10])
            probs = pipe.predict_proba(X[:10])[:, 1]
            eval_res = compute_classification_metrics(y[:10], preds, probs)
            self.assertIn("f1_score", eval_res["metrics"], msg=name)
            self.assertEqual(len(eval_res["confusion_matrix"]), 2)


if __name__ == "__main__":
    unittest.main()
