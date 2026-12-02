"""TF-IDF Vectorizer construction, persistence, and top-token explainability."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import joblib
import numpy as np
from scipy.sparse import spmatrix
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
TFIDF_DIR = ROOT_DIR / "models" / "classification" / "tfidf_vectorizer"
TFIDF_PATH = TFIDF_DIR / "tfidf_vectorizer.pkl"
TFIDF_META_PATH = TFIDF_DIR / "vectorizer_metadata.json"


def build_tfidf_vectorizer(
    max_features: int = 6000,
    ngram_range: Tuple[int, int] = (1, 2),
    min_df: int = 2,
) -> TfidfVectorizer:
    """Create standardized TF-IDF Vectorizer (unigrams + bigrams, sublinear TF)."""
    return TfidfVectorizer(
        max_features=max_features,
        ngram_range=ngram_range,
        min_df=min_df,
        sublinear_tf=True,
        strip_accents=None,
    )


def fit_and_save_tfidf(
    train_texts: Iterable[str],
    max_features: int = 6000,
    ngram_range: Tuple[int, int] = (1, 2),
    min_df: int = 2,
    save_path: str | Path = TFIDF_PATH,
) -> Tuple[TfidfVectorizer, spmatrix]:
    """Fit TF-IDF on training corpus only (prevent data leakage) and persist to disk."""
    corpus = list(train_texts)
    effective_min_df = 1 if len(corpus) < 25 else min_df
    vectorizer = build_tfidf_vectorizer(
        max_features=max_features,
        ngram_range=ngram_range,
        min_df=effective_min_df,
    )
    X_train_tfidf = vectorizer.fit_transform(corpus)

    out_path = Path(save_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(vectorizer, out_path)

    meta = {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "vocab_size": int(len(vectorizer.vocabulary_)),
        "max_features": max_features,
        "ngram_range": list(ngram_range),
        "min_df": effective_min_df,
        "train_documents": len(corpus),
    }
    TFIDF_META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return vectorizer, X_train_tfidf


def load_tfidf_vectorizer(path: str | Path = TFIDF_PATH) -> TfidfVectorizer | None:
    """Load persisted TF-IDF Vectorizer if trained."""
    vec_file = Path(path)
    if not vec_file.is_file():
        return None
    return joblib.load(vec_file)


def extract_top_tfidf_terms(
    vectorizer: TfidfVectorizer,
    cleaned_text: str,
    top_k: int = 8,
) -> List[Dict[str, Any]]:
    """Return top highest-weighted TF-IDF terms/ngrams present in a single email."""
    if vectorizer is None or not cleaned_text:
        return []
    row = vectorizer.transform([cleaned_text])
    if row.nnz == 0:
        return []
    feature_names = vectorizer.get_feature_names_out()
    indices = row.indices
    weights = row.data
    order = np.argsort(weights)[::-1][:top_k]
    return [
        {"term": str(feature_names[indices[i]]), "tfidf_weight": round(float(weights[i]), 4)}
        for i in order
    ]
