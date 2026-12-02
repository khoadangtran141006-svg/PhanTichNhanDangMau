"""Module suy luận (Inference) tập trung cho SpamGuardML.

Tách riêng luồng dự đoán email mới khỏi tầng Flask API (app/app.py) và tầng huấn luyện
(src/models/classification.py) để đảm bảo không trùng lặp code và dùng lại CHÍNH XÁC
bước tiền xử lý văn bản + bộ TF-IDF đã khớp lúc huấn luyện.
"""
from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np

from src.data.clean_data import clean_email_text, extract_email_signal_stats
from src.features.feature_extraction import (
    TFIDF_PATH,
    extract_top_tfidf_terms,
    load_tfidf_vectorizer,
)
from src.models.classification import (
    ALGORITHM_SLUGS,
    COMPARISON_REPORT_PATH,
    MODEL_METADATA_PATH,
    MODELS_DIR,
    resolve_risk_level,
    sync_bundle_from_individual_models,
)

# Ánh xạ giữa tên thư mục model (slug) và mã thuật toán chuẩn
VALID_MODEL_SLUGS = tuple(ALGORITHM_SLUGS.keys())  # ("naive_bayes", "svm", "logistic_regression")
ALGO_KEY_TO_SLUG = {algo_key: slug for slug, (algo_key, _) in ALGORITHM_SLUGS.items()}

# Bộ nhớ đệm (cache) trong RAM để không phải đọc lại file .pkl trên ổ cứng ở mỗi request API
_PLACEHOLDER_TOKENS = {"numtoken", "urltoken", "emailtoken", "moneytoken"}

_CACHE: Dict[str, Any] = {
    "loaded": False,
    "vectorizer": None,
    "models": {},            # dict: slug -> sklearn estimator đã train
    "metrics": {},           # dict: slug -> holdout_metrics
    "winner_slug": "naive_bayes",
    "metadata": None,
    "comparison_report": None,
}


def _demo_baseline_probabilities(signals: Dict[str, Any], cleaned: str) -> Dict[str, float]:
    """Bộ dự phòng (Demo Baseline) dùng trước khi nạp spam_email.csv và train file .pkl."""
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
        "naive_bayes": round(float(np.clip(base * 0.97 + 0.01, 0.04, 0.96)), 4),
        "svm": round(float(np.clip(base * 1.02, 0.03, 0.97)), 4),
        "logistic_regression": round(float(np.clip(base * 0.95 + 0.02, 0.05, 0.95)), 4),
    }


def reload_inference_models() -> Dict[str, Any]:
    """Nạp (hoặc nạp nóng lại) bộ TF-IDF Vectorizer và các mô hình .pkl vào bộ nhớ đệm."""
    # Bước a: Nạp bộ TF-IDF Vectorizer từ models/classification/tfidf_vectorizer/tfidf_vectorizer.pkl
    vectorizer = load_tfidf_vectorizer(TFIDF_PATH)

    # Bước b: Nạp từng mô hình đã huấn luyện từ models/classification/<model_name>/<model_name>_model.pkl
    loaded_models: Dict[str, Any] = {}
    loaded_metrics: Dict[str, Dict[str, Any]] = {}

    for slug in VALID_MODEL_SLUGS:
        algo_dir = MODELS_DIR / slug
        model_path = algo_dir / f"{slug}_model.pkl"
        metrics_path = algo_dir / "metrics.json"
        if model_path.is_file():
            try:
                loaded_models[slug] = joblib.load(model_path)
            except Exception:
                continue
        if metrics_path.is_file():
            try:
                info = json.loads(metrics_path.read_text(encoding="utf-8"))
                loaded_metrics[slug] = info.get("holdout_metrics", {})
            except Exception:
                pass

    # Nếu có đủ TF-IDF + model nhưng chưa đồng bộ report thì tự đồng bộ
    if vectorizer is not None and loaded_models and not MODEL_METADATA_PATH.is_file():
        sync_bundle_from_individual_models()

    metadata = None
    if MODEL_METADATA_PATH.is_file():
        try:
            metadata = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))
        except Exception:
            metadata = None

    comparison_report = None
    if COMPARISON_REPORT_PATH.is_file():
        try:
            raw_rep = json.loads(COMPARISON_REPORT_PATH.read_text(encoding="utf-8"))
            if raw_rep.get("holdout_metrics"):
                comparison_report = raw_rep
        except Exception:
            comparison_report = None

    # Xác định mô hình tốt nhất (winner) nếu đã huấn luyện
    winner_key = (comparison_report or {}).get("winner") or (metadata or {}).get("winner")
    winner_slug = ALGO_KEY_TO_SLUG.get(str(winner_key), "naive_bayes")
    if loaded_models and winner_slug not in loaded_models:
        winner_slug = next(iter(loaded_models.keys()))

    _CACHE["loaded"] = True
    _CACHE["vectorizer"] = vectorizer
    _CACHE["models"] = loaded_models
    _CACHE["metrics"] = loaded_metrics
    _CACHE["winner_slug"] = winner_slug
    _CACHE["metadata"] = metadata
    _CACHE["comparison_report"] = comparison_report
    return get_inference_state()


def _ensure_loaded() -> None:
    if not _CACHE["loaded"]:
        reload_inference_models()


def get_inference_state() -> Dict[str, Any]:
    """Trả về trạng thái nạp TF-IDF, danh sách model sẵn sàng và metadata hiện tại."""
    _ensure_loaded()
    is_ready = _CACHE["vectorizer"] is not None and len(_CACHE["models"]) > 0
    winner_slug = _CACHE["winner_slug"]
    winner_key = ALGORITHM_SLUGS[winner_slug][0]
    return {
        "model_ready": is_ready,
        "model_mode": "trained_ml" if is_ready else "demo_baseline",
        "winner_slug": winner_slug,
        "winner": winner_key,
        "available_models": list(_CACHE["models"].keys()),
        "metadata": _CACHE["metadata"],
        "algorithm_comparison": _CACHE["comparison_report"],
    }


def _resolve_requested_slug(model_name: Optional[str]) -> str:
    """Chuẩn hóa tên mô hình đầu vào ('naive_bayes', 'svm', 'logistic_regression' hoặc 'auto')."""
    if not model_name or str(model_name).strip().lower() == "auto":
        return _CACHE["winner_slug"]
    key = str(model_name).strip().lower()
    alias_map = {
        "naive_bayes": "naive_bayes",
        "naivebayes": "naive_bayes",
        "nb": "naive_bayes",
        "svm": "svm",
        "linearsvm": "svm",
        "logistic_regression": "logistic_regression",
        "logisticregression": "logistic_regression",
        "lr": "logistic_regression",
    }
    if key not in alias_map:
        raise ValueError(
            f"Tên mô hình không hợp lệ: '{model_name}'. "
            f"Chỉ hỗ trợ: {', '.join(VALID_MODEL_SLUGS)} hoặc 'auto'."
        )
    return alias_map[key]


def predict_email(
    text: str,
    model_name: str = "naive_bayes",
    subject: str = "",
    sender: str = "",
) -> Dict[str, Any]:
    """Dự đoán một email là 'spam' hay 'ham' bằng mô hình đã huấn luyện.

    Quy trình 5 bước nhất quán tuyệt đối với lúc huấn luyện:
      a. Load lại bộ TF-IDF Vectorizer từ models/classification/tfidf_vectorizer/
      b. Load model tương ứng từ models/classification/<model_name>/
      c. Áp dụng đúng hàm tiền xử lý clean_email_text() từ src/data/clean_data.py
      d. Biến đổi văn bản đầu vào qua TF-IDF (vectorizer.transform)
      e. Trả về kết quả gồm {"label", "confidence", "model_used"} cùng thông tin đối chiếu 3 mô hình.
    """
    t0 = time.perf_counter()
    _ensure_loaded()

    full_raw = f"{subject or ''} {text or ''}".strip()
    if not full_raw:
        raise ValueError("Nội dung email đầu vào không được để trống.")

    selected_slug = _resolve_requested_slug(model_name)

    # Bước c: Tiền xử lý văn bản dùng lại ĐÚNG hàm trong src/data/clean_data.py (không lặp code)
    cleaned_text = clean_email_text(full_raw)
    signals = extract_email_signal_stats(subject, text)

    vectorizer = _CACHE["vectorizer"]
    trained_models: Dict[str, Any] = _CACHE["models"]
    is_trained = vectorizer is not None and len(trained_models) > 0

    probs_by_slug: Dict[str, float] = {}
    top_terms: List[Dict[str, Any]] = []
    oov_warning: Optional[str] = None

    if is_trained:
        # Bước d: Biến đổi văn bản đã tiền xử lý sang vector TF-IDF
        X_tfidf = vectorizer.transform([cleaned_text])
        top_terms = extract_top_tfidf_terms(vectorizer, cleaned_text, top_k=8)

        # Kiểm tra độ phủ từ vựng thực nghĩa (không tính các placeholder như numtoken/urltoken...)
        lexical_matched_terms = [
            item["term"]
            for item in top_terms
            if not all(part in _PLACEHOLDER_TOKENS for part in str(item["term"]).split())
        ]

        if lexical_matched_terms:
            # Chạy dự đoán trực tiếp trên 3 mô hình ML đã huấn luyện
            for slug, clf in trained_models.items():
                proba = clf.predict_proba(X_tfidf)[0]
                p_spam = float(proba[1]) if len(proba) > 1 else float(proba[0])
                probs_by_slug[slug] = round(float(np.clip(p_spam, 0.0, 1.0)), 4)

            if selected_slug not in probs_by_slug:
                selected_slug = next(iter(probs_by_slug.keys()))
            mode = "trained_ml"
        else:
            # Email không có từ vựng thực nghĩa nào khớp từ điển TF-IDF (ví dụ: email tiếng Việt
            # đưa vào mô hình train trên tập tiếng Anh spam_email.csv). Tránh để riêng token 'numtoken'
            # (giờ giấc, số phòng...) kéo lệch dự đoán thành Spam bằng cách dùng bộ dự phòng song ngữ.
            probs_by_slug = _demo_baseline_probabilities(signals, cleaned_text)
            if not top_terms:
                top_terms = [
                    {"term": kw, "tfidf_weight": 0.45}
                    for kw in signals["matched_spam_keywords"][:6]
                ]
            mode = "trained_ml_oov_fallback"
            oov_warning = (
                "Email đầu vào không khớp từ vựng thực nghĩa trong từ điển TF-IDF tiếng Anh đã huấn luyện "
                "(Out-Of-Vocabulary). Hệ thống đã tự động chuyển sang bộ đánh giá dự phòng song ngữ để tránh "
                "nhận nhầm các con số (giờ giấc, mã phòng...) thành Spam."
            )
    else:
        # Chế độ Demo Baseline trước khi người dùng nạp spam_email.csv và train
        probs_by_slug = _demo_baseline_probabilities(signals, cleaned_text)
        top_terms = [
            {"term": kw, "tfidf_weight": 0.45}
            for kw in signals["matched_spam_keywords"][:6]
        ]
        mode = "demo_baseline"

    # Tạo bảng đối chiếu song song cả 3 thuật toán (Naive Bayes, SVM, Logistic Regression)
    comparisons: List[Dict[str, Any]] = []
    for slug in VALID_MODEL_SLUGS:
        if slug not in probs_by_slug:
            continue
        algo_key, algo_label = ALGORITHM_SLUGS[slug]
        p_spam = probs_by_slug[slug]
        pred_cls = 1 if p_spam >= 0.50 else 0
        pred_lbl = "spam" if pred_cls == 1 else "ham"
        conf = round(p_spam if pred_cls == 1 else (1.0 - p_spam), 4)
        risk = resolve_risk_level(p_spam)
        m_info = _CACHE["metrics"].get(slug, {})
        comparisons.append(
            {
                "model_slug": slug,
                "algorithm_key": algo_key,
                "algorithm_label": algo_label,
                "predicted_class": pred_cls,
                "predicted_label": pred_lbl,
                "spam_probability": round(p_spam, 4),
                "confidence_score": conf,
                "risk_code": risk["code"],
                "risk_label": risk["label"],
                "f1_score": m_info.get("f1_score"),
                "accuracy": m_info.get("accuracy"),
                "is_primary": slug == selected_slug,
            }
        )

    # Bước e: Tổng hợp kết quả đầu ra cho mô hình chính được chọn
    primary_prob = probs_by_slug[selected_slug]
    primary_cls = 1 if primary_prob >= 0.50 else 0
    primary_lbl = "spam" if primary_cls == 1 else "ham"
    primary_conf = round(primary_prob if primary_cls == 1 else (1.0 - primary_prob), 4)
    primary_risk = resolve_risk_level(primary_prob)
    primary_key, primary_label = ALGORITHM_SLUGS[selected_slug]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        # 3 trường lõi ngắn gọn theo chuẩn module inference
        "label": primary_lbl,
        "confidence": primary_conf,
        "model_used": selected_slug,
        # Các trường chi tiết phục vụ Swagger UI, React Frontend & .NET Backend
        "status": "success",
        "sender": (sender or "").strip() or None,
        "subject": (subject or "").strip() or None,
        "clean_text_preview": cleaned_text[:240],
        "predicted_class": primary_cls,
        "predicted_label": primary_lbl,
        "is_spam": bool(primary_cls == 1),
        "spam_probability": round(primary_prob, 4),
        "confidence_score": primary_conf,
        "risk_code": primary_risk["code"],
        "risk_label": primary_risk["label"],
        "algorithm": primary_key,
        "algorithm_label": primary_label,
        "model_mode": mode,
        "model_ready": is_trained,
        "oov_warning": oov_warning,
        "processing_ms": elapsed_ms,
        "signals": signals,
        "top_tfidf_terms": top_terms,
        "comparisons": comparisons,
        "algorithm_comparison": _CACHE["comparison_report"],
    }


def predict_batch_dataframe(
    df: Any,
    model_name: str = "auto",
    max_rows: int = 10000,
) -> Tuple[List[Dict[str, Any]], int]:
    """Dự đoán hàng loạt bằng ma trận TF-IDF vector hóa để xử lý hàng nghìn email trong vài chục ms."""
    _ensure_loaded()
    selected_slug = _resolve_requested_slug(model_name)

    subset = df.head(max_rows) if max_rows and len(df) > max_rows else df
    raw_texts = subset["raw_text"].fillna("").astype(str).tolist()
    clean_texts = (
        subset["clean_text"].fillna("").astype(str).tolist()
        if "clean_text" in subset.columns
        else [clean_email_text(t) for t in raw_texts]
    )
    has_label = "label" in subset.columns
    actual_labels = subset["label"].tolist() if has_label else [None] * len(raw_texts)

    vectorizer = _CACHE["vectorizer"]
    trained_models: Dict[str, Any] = _CACHE["models"]
    is_trained = vectorizer is not None and len(trained_models) > 0

    if is_trained:
        if selected_slug not in trained_models:
            selected_slug = next(iter(trained_models.keys()))
        clf = trained_models[selected_slug]
        X_tfidf = vectorizer.transform(clean_texts)
        proba_mat = clf.predict_proba(X_tfidf)
        ml_probs = proba_mat[:, 1] if proba_mat.shape[1] > 1 else proba_mat[:, 0]
        lexical_vocab = {
            term
            for term in vectorizer.vocabulary_.keys()
            if not all(part in _PLACEHOLDER_TOKENS for part in str(term).split())
        }
    else:
        ml_probs = None
        lexical_vocab = set()

    algo_key, _ = ALGORITHM_SLUGS[selected_slug]
    items: List[Dict[str, Any]] = []
    spam_cnt = 0

    for pos, (raw_t, clean_t, act_lbl) in enumerate(zip(raw_texts, clean_texts, actual_labels)):
        if is_trained and ml_probs is not None:
            tokens = clean_t.split()
            has_lexical = any(tok in lexical_vocab for tok in tokens)
            if not has_lexical and len(tokens) >= 2:
                has_lexical = any(
                    f"{tokens[i]} {tokens[i + 1]}" in lexical_vocab for i in range(len(tokens) - 1)
                )
            if has_lexical:
                p_spam = round(float(np.clip(ml_probs[pos], 0.0, 1.0)), 4)
            else:
                signals = extract_email_signal_stats("", raw_t)
                p_spam = _demo_baseline_probabilities(signals, clean_t)[selected_slug]
        else:
            signals = extract_email_signal_stats("", raw_t)
            p_spam = _demo_baseline_probabilities(signals, clean_t)[selected_slug]

        pred_cls = 1 if p_spam >= 0.50 else 0
        if pred_cls == 1:
            spam_cnt += 1
        pred_lbl = "spam" if pred_cls == 1 else "ham"
        conf = round(p_spam if pred_cls == 1 else (1.0 - p_spam), 4)
        risk = resolve_risk_level(p_spam)
        norm_actual = str(act_lbl) if act_lbl in {"spam", "ham"} else None

        items.append(
            {
                "row_index": pos + 1,
                "text_preview": raw_t[:140],
                "actual_label": norm_actual,
                "predicted_label": pred_lbl,
                "predicted_class": pred_cls,
                "spam_probability": p_spam,
                "confidence_score": conf,
                "risk_label": risk["label"],
                "algorithm": algo_key,
                "model_used": selected_slug,
            }
        )

    return items, spam_cnt
