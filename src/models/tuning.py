"""Hyperparameter search grids for the 4 supervised phone-detection classifiers."""
from __future__ import annotations

from typing import Any, Dict, List

HYPERPARAMETER_GRIDS: Dict[str, Dict[str, List[Any]]] = {
    "KNNClassifier": {
        "clf__n_neighbors": [3, 5, 7, 9, 11],
        "clf__weights": ["distance"],
    },
    "SVMClassifier": {
        "C": [0.5, 1.0, 3.0, 5.0],
        "kernel": ["rbf"],
    },
    "LogisticRegression": {
        "clf__C": [0.05, 0.2, 1.0, 3.0],
    },
    "RandomForestClassifier": {
        "clf__max_depth": [10, 14, 18, None],
        "clf__n_estimators": [250],
    },
}
