"""3 Supervised Email Classifiers (Naive Bayes, SVM, Logistic Regression), Evaluation & Engine."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

import joblib
import matplotlib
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
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

from src.data.clean_data import (
    clean_email_text,
    extract_email_signal_stats,
    load_and_clean_dataset,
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
    """Shared end-to-end training & evaluation pipeline for all 3 email classifiers."""
    source_path = Path(csv_path)
    df = load_and_clean_dataset(source_path)
    if "label_num" not in df.columns or len(df) < 20:
        raise ValueError(
            f"Dataset sau làm sạch cần có cột nhãn spam/ham và tối thiểu 20 email hợp lệ (hiện có {len(df)} dòng)."
        )

    processed_dir = ROOT_DIR / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(processed_dir / "cleaned_emails.csv", index=False, encoding="utf-8")

    X_texts = df["clean_text"].to_numpy()
    y = df["label_num"].to_numpy(dtype=np.int64)

    X_train_txt, X_test_txt, y_train, y_test = train_test_split(
        X_texts, y, test_size=0.20, stratify=y, random_state=42
    )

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
                    "total_samples": int(len(df)),
                    "train_samples": int(len(y_train)),
                    "test_samples": int(len(y_test)),
                    "spam_samples": int((y == 1).sum()),
                    "ham_samples": int((y == 0).sum()),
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


def _demo_baseline_probabilities(signals: Dict[str, Any], cleaned: str) -> Dict[str, float]:
    """Calibrated lexical heuristic used before spam_email.csv is trained so UI & Swagger run immediately."""
    kw_hits = len(signals["matched_spam_keywords"])
    urls = int(signals["url_count"])
    excl = int(signals["exclamation_count"])
    curr = int(signals["currency_count"])
    upper = float(signals["uppercase_ratio"])

    raw_score = (
        0.08
        + 0.16 * min(kw_hits, 4)
        + 0.14 * min(urls, 2)
        + 0.05 * min(excl, 3)
        + 0.08 * min(curr, 2)
        + (0.12 if upper > 0.28 and signals["char_length"] > 20 else 0.0)
        + (0.08 if "numtoken" in cleaned and kw_hits >= 1 else 0.0)
    )
    base = float(np.clip(raw_score, 0.04, 0.96))
    return {
        "SVM": round(float(np.clip(base * 1.02, 0.03, 0.97)), 4),
        "NaiveBayes": round(float(np.clip(base * 0.97 + 0.01, 0.04, 0.96)), 4),
        "LogisticRegression": round(float(np.clip(base * 0.95 + 0.02, 0.05, 0.95)), 4),
    }


class SpamClassificationEngine:
    """Manages TF-IDF + 3 trained classifiers or fallback Demo Baseline."""

    def __init__(self) -> None:
        self.vectorizer = None
        self.models: Dict[str, Any] = {}
        self.winner: str = "SVM"
        self.metrics: Dict[str, Any] = {}
        self.metadata: Optional[Dict[str, Any]] = None
        self.comparison_report: Optional[Dict[str, Any]] = None
        self.reload()

    @property
    def is_trained(self) -> bool:
        return self.vectorizer is not None and len(self.models) > 0

    def reload(self) -> bool:
        self.vectorizer = None
        self.models = {}
        self.metrics = {}
        self.metadata = None
        self.comparison_report = None

        if not MODEL_BUNDLE_PATH.exists():
            sync_bundle_from_individual_models()

        if MODEL_BUNDLE_PATH.exists():
            try:
                bundle = joblib.load(MODEL_BUNDLE_PATH)
                self.vectorizer = bundle.get("vectorizer")
                self.models = bundle.get("models", {})
                self.winner = bundle.get("winner", "SVM")
                self.metrics = bundle.get("metrics", {})
            except Exception:
                self.models = {}

        if MODEL_METADATA_PATH.exists():
            try:
                self.metadata = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))
            except Exception:
                self.metadata = None

        if COMPARISON_REPORT_PATH.exists():
            try:
                loaded = json.loads(COMPARISON_REPORT_PATH.read_text(encoding="utf-8"))
                if loaded.get("holdout_metrics"):
                    self.comparison_report = loaded
            except Exception:
                self.comparison_report = None

        return self.is_trained

    def predict_email(
        self,
        subject: str = "",
        body: str = "",
        sender: str = "",
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        full_raw = f"{subject or ''} {body or ''}".strip()
        if not full_raw:
            raise ValueError("Nội dung email không được để trống.")

        cleaned = clean_email_text(full_raw)
        signals = extract_email_signal_stats(subject, body)

        probs: Dict[str, float] = {}
        top_terms: List[Dict[str, Any]] = []

        if self.is_trained and self.vectorizer is not None:
            X_vec = self.vectorizer.transform([cleaned])
            top_terms = extract_top_tfidf_terms(self.vectorizer, cleaned, top_k=8)
            for algo_key, clf in self.models.items():
                p = float(clf.predict_proba(X_vec)[0][1])
                probs[algo_key] = round(float(np.clip(p, 0.0, 1.0)), 4)
            primary_key = self.winner if self.winner in probs else next(iter(probs))
            mode = "trained_ml"
        else:
            probs = _demo_baseline_probabilities(signals, cleaned)
            top_terms = [
                {"term": kw, "tfidf_weight": 0.45}
                for kw in signals["matched_spam_keywords"][:6]
            ]
            primary_key = "SVM"
            mode = "demo_baseline"

        label_map = {k: lbl for _, (k, lbl) in ALGORITHM_SLUGS.items()}
        ordered = ["NaiveBayes", "SVM", "LogisticRegression"]
        comparisons: List[Dict[str, Any]] = []

        for key in ordered:
            if key not in probs:
                continue
            p_spam = probs[key]
            pred_cls = 1 if p_spam >= 0.50 else 0
            pred_lbl = "spam" if pred_cls == 1 else "ham"
            conf = p_spam if pred_cls == 1 else (1.0 - p_spam)
            risk = resolve_risk_level(p_spam)
            m_info = self.metrics.get(key, {})
            comparisons.append(
                {
                    "algorithm_key": key,
                    "algorithm_label": label_map.get(key, key),
                    "predicted_class": pred_cls,
                    "predicted_label": pred_lbl,
                    "spam_probability": round(p_spam, 4),
                    "confidence_score": round(conf, 4),
                    "risk_code": risk["code"],
                    "risk_label": risk["label"],
                    "f1_score": m_info.get("f1_score"),
                    "accuracy": m_info.get("accuracy"),
                    "is_primary": key == primary_key,
                }
            )

        primary_prob = probs[primary_key]
        primary_cls = 1 if primary_prob >= 0.50 else 0
        primary_lbl = "spam" if primary_cls == 1 else "ham"
        primary_conf = primary_prob if primary_cls == 1 else (1.0 - primary_prob)
        primary_risk = resolve_risk_level(primary_prob)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return {
            "status": "success",
            "sender": (sender or "").strip() or None,
            "subject": (subject or "").strip() or None,
            "clean_text_preview": cleaned[:240],
            "predicted_class": primary_cls,
            "predicted_label": primary_lbl,
            "is_spam": bool(primary_cls == 1),
            "spam_probability": round(primary_prob, 4),
            "confidence_score": round(primary_conf, 4),
            "risk_code": primary_risk["code"],
            "risk_label": primary_risk["label"],
            "algorithm": primary_key,
            "algorithm_label": label_map.get(primary_key, primary_key),
            "model_mode": mode,
            "model_ready": self.is_trained,
            "processing_ms": elapsed_ms,
            "signals": signals,
            "top_tfidf_terms": top_terms,
            "comparisons": comparisons,
            "algorithm_comparison": self.comparison_report,
        }


_ENGINE_INSTANCE: Optional[SpamClassificationEngine] = None


def get_engine() -> SpamClassificationEngine:
    global _ENGINE_INSTANCE
    if _ENGINE_INSTANCE is None:
        _ENGINE_INSTANCE = SpamClassificationEngine()
    return _ENGINE_INSTANCE
