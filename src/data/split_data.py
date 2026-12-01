"""Step 4: Stratified 80% Train / 20% Test data splitting utility."""
from __future__ import annotations

from typing import Tuple

import numpy as np
from sklearn.model_selection import train_test_split


def split_train_test_stratified(
    X: np.ndarray,
    y: np.ndarray,
    test_size: float = 0.20,
    random_state: int = 42,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split feature matrix and binary labels into 80% Train / 20% Test preserving class ratio."""
    return train_test_split(
        X,
        y,
        test_size=test_size,
        stratify=y,
        random_state=random_state,
    )
