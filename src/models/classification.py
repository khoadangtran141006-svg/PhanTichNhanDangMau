"""3 Supervised Email Classifiers (Naive Bayes, SVM, Logistic Regression), Evaluation & Engine."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

import joblib
import matplotlib
import sys
if "ipykernel" not in sys.modules:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

from src.data.clean_data import (
    PROCESSED_DIR,
    clean_email_text,
    extract_email_signal_stats,
    prepare_and_split_dataset,
)
from src.features.feature_extraction import (
    TFIDF_PATH,
    extract_top_tfidf_terms,
    fit_and_save_tfidf,
    load_tfidf_vectorizer,
)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = ROOT_DIR / "models" / "classification"
MODEL_BUNDLE_PATH = MODELS_DIR / "spam_models_bundle.pkl"
MODEL_METADATA_PATH = MODELS_DIR / "model_metadata.json"
RESULTS_DIR = ROOT_DIR / "outputs" / "results"
CM_DIR = RESULTS_DIR / "confusion_matrices"
COMPARISON_REPORT_PATH = RESULTS_DIR / "algorithm_comparison.json"

ALGORITHM_SLUGS: Dict[str, tuple[str, str]] = {
    "naive_bayes": ("NaiveBayes", "Multinomial Naive Bayes"),
    "svm": ("SVM", "Support Vector Machine (Linear SVM)"),
    "logistic_regression": ("LogisticRegression", "Logistic Regression (L2)"),
}


def resolve_risk_level(spam_prob: float) -> Dict[str, str]:
    if spam_prob < 0.35:
        return {"code": "SafeHam", "label": "Email Hợp lệ (Ham)"}
    if spam_prob < 0.65:
        return {"code": "Suspicious", "label": "Nghi ngờ Spam"}
    return {"code": "SpamAlert", "label": "Thư rác / Lừa đảo (Spam)"}


def build_classifiers(random_state: int = 42) -> Dict[str, Any]:
    """Construct the 3 core email spam classifiers."""
    return {
        "NaiveBayes": MultinomialNB(alpha=0.3),
        "SVM": CalibratedClassifierCV(
            estimator=LinearSVC(C=1.2, class_weight="balanced", random_state=random_state),
            method="sigmoid",
            cv=3,
        ),
        "LogisticRegression": LogisticRegression(
            C=2.0,
            max_iter=1000,
            class_weight="balanced",
            solver="lbfgs",
            random_state=random_state,
        ),
    }


def evaluate_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray,
) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    try:
        auc = float(roc_auc_score(y_true, y_prob))
    except ValueError:
        auc = acc

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = [int(v) for v in cm.ravel()]
    return {
        "metrics": {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "roc_auc": round(auc, 4),
        },
        "confusion_matrix": [[tn, fp], [fn, tp]],
    }


def save_confusion_matrix_plot(cm: List[List[int]], title: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(4.8, 4.0))
    sns.heatmap(
        np.array(cm),
        annot=True,
        fmt="d",
        cmap="Purples",
        xticklabels=["Ham (0)", "Spam (1)"],
        yticklabels=["Ham (0)", "Spam (1)"],
        ax=ax,
    )
    ax.set_title(f"Confusion Matrix — {title}")
    ax.set_xlabel("Nhãn dự đoán")
    ax.set_ylabel("Nhãn thực tế")
    plt.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def sync_bundle_from_individual_models() -> Dict[str, Any]:
    """Read trained models in models/classification/<slug>/ and sync bundle + comparison JSON."""
    vectorizer = load_tfidf_vectorizer(TFIDF_PATH)
    trained_models: Dict[str, Any] = {}
    holdout_metrics: Dict[str, Any] = {}
    cv_summary: Dict[str, Any] = {}
    confusion_matrices: Dict[str, Any] = {}
    sample_meta: Dict[str, Any] = {}

    for slug, (algo_key, _) in ALGORITHM_SLUGS.items():
        algo_dir = MODELS_DIR / slug
        model_file = algo_dir / f"{slug}_model.pkl"
        metrics_file = algo_dir / "metrics.json"
        if not model_file.exists() or not metrics_file.exists():
            continue
        try:
            loaded_model = joblib.load(model_file)
            info = json.loads(metrics_file.read_text(encoding="utf-8"))
        except Exception:
            continue

        trained_models[algo_key] = loaded_model
        holdout_metrics[algo_key] = info["holdout_metrics"]
        cv_summary[algo_key] = info.get("cv_metrics", {})
        confusion_matrices[algo_key] = info.get("confusion_matrix", [[0, 0], [0, 0]])
        sample_meta = info

    if not trained_models or vectorizer is None:
        return {"winner": None, "models": {}, "metrics": {}}

    winner = max(holdout_metrics.keys(), key=lambda k: holdout_metrics[k]["f1_score"])
    now_iso = datetime.now().isoformat(timespec="seconds")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    bundle = {
        "winner": winner,
        "vectorizer": vectorizer,
        "models": trained_models,
        "metrics": holdout_metrics,
        "confusion_matrices": confusion_matrices,
        "trained_at": now_iso,
        "dataset_file": sample_meta.get("dataset_file", "spam_email.csv"),
        "total_samples": sample_meta.get("total_samples", 0),
    }
    joblib.dump(bundle, MODEL_BUNDLE_PATH)

    metadata = {
        "winner": winner,
        "trained_at": now_iso,
        "dataset_file": bundle["dataset_file"],
        "total_samples": sample_meta.get("total_samples", 0),
        "train_samples": sample_meta.get("train_samples", 0),
        "test_samples": sample_meta.get("test_samples", 0),
        "spam_samples": sample_meta.get("spam_samples", 0),
        "ham_samples": sample_meta.get("ham_samples", 0),
        "vocab_size": int(len(vectorizer.vocabulary_)),
        "best_metrics": holdout_metrics[winner],
    }
    MODEL_METADATA_PATH.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    report = {
        "status": "trained",
        "winner": winner,
        "trained_at": now_iso,
        "dataset_file": bundle["dataset_file"],
        "total_samples": metadata["total_samples"],
        "train_samples": metadata["train_samples"],
        "test_samples": metadata["test_samples"],
        "spam_samples": metadata["spam_samples"],
        "ham_samples": metadata["ham_samples"],
        "vocab_size": metadata["vocab_size"],
        "holdout_metrics": holdout_metrics,
        "confusion_matrices": confusion_matrices,
        "cross_validation": {
            "folds": 5,
            "summary": cv_summary,
        },
    }
    COMPARISON_REPORT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return bundle


def train_all_models_from_csv(csv_path: str | Path) -> Dict[str, Any]:
    """Pipeline huấn luyện & đánh giá chung cho 3 thuật toán từ tập train.csv / test.csv đã chia sẵn."""
    source_path = Path(csv_path)
    # Bước 1: Tiền xử lý văn bản và chia cố định 80% Train / 20% Test -> data/processed/train.csv & test.csv
    train_df, test_df = prepare_and_split_dataset(
        source_path,
        processed_dir=PROCESSED_DIR,
        test_size=0.20,
        random_state=42,
    )
    total_samples = int(len(train_df) + len(test_df))
    X_train_txt = train_df["clean_text"].to_numpy()
    y_train = train_df["label_num"].to_numpy(dtype=np.int64)
    X_test_txt = test_df["clean_text"].to_numpy()
    y_test = test_df["label_num"].to_numpy(dtype=np.int64)
    total_spam = int((y_train == 1).sum() + (y_test == 1).sum())
    total_ham = int((y_train == 0).sum() + (y_test == 0).sum())

    # Bước 2: Fit TF-IDF chỉ trên tập train.csv để tránh rò rỉ dữ liệu (data leakage)
    vectorizer, X_train = fit_and_save_tfidf(X_train_txt)
    X_test = vectorizer.transform(X_test_txt)

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    for slug, (algo_key, algo_label) in ALGORITHM_SLUGS.items():
        fold_f1, fold_acc = [], []
        for tr_idx, val_idx in skf.split(X_train, y_train):
            clf_cv = build_classifiers(random_state=42)[algo_key]
            clf_cv.fit(X_train[tr_idx], y_train[tr_idx])
            val_pred = clf_cv.predict(X_train[val_idx])
            val_prob = clf_cv.predict_proba(X_train[val_idx])[:, 1]
            ev = evaluate_predictions(y_train[val_idx], val_pred, val_prob)["metrics"]
            fold_f1.append(ev["f1_score"])
            fold_acc.append(ev["accuracy"])

        clf = build_classifiers(random_state=42)[algo_key]
        t0 = time.perf_counter()
        clf.fit(X_train, y_train)
        train_sec = time.perf_counter() - t0

        t_inf = time.perf_counter()
        test_pred = clf.predict(X_test)
        test_prob = clf.predict_proba(X_test)[:, 1]
        infer_ms = ((time.perf_counter() - t_inf) * 1000.0) / max(1, X_test.shape[0])

        eval_out = evaluate_predictions(y_test, test_pred, test_prob)
        m_test = eval_out["metrics"]
        m_test["train_seconds"] = round(train_sec, 3)
        m_test["ms_per_sample"] = round(infer_ms, 4)

        cm = eval_out["confusion_matrix"]
        save_confusion_matrix_plot(cm, algo_label, CM_DIR / f"{slug}_confusion_matrix.png")

        algo_dir = MODELS_DIR / slug
        algo_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(clf, algo_dir / f"{slug}_model.pkl")
        (algo_dir / "metrics.json").write_text(
            json.dumps(
                {
                    "slug": slug,
                    "algorithm_key": algo_key,
                    "algorithm_label": algo_label,
                    "dataset_file": source_path.name,
                    "total_samples": total_samples,
                    "train_samples": int(len(y_train)),
                    "test_samples": int(len(y_test)),
                    "spam_samples": total_spam,
                    "ham_samples": total_ham,
                    "holdout_metrics": m_test,
                    "confusion_matrix": cm,
                    "cv_metrics": {
                        "f1_mean": round(float(np.mean(fold_f1)), 4),
                        "f1_std": round(float(np.std(fold_f1)), 4),
                        "accuracy_mean": round(float(np.mean(fold_acc)), 4),
                        "accuracy_std": round(float(np.std(fold_acc)), 4),
                    },
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    sync_bundle_from_individual_models()
    return json.loads(COMPARISON_REPORT_PATH.read_text(encoding="utf-8"))

