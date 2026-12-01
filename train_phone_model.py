"""CLI script to train all 4 phone-detection classifiers into separate folders."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from typing import Any, Dict

import cv2
import joblib
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split

from src.data.preprocess_data import discover_dataset
from src.features.feature_extraction import build_or_load_feature_cache, extract_combined_features
from src.models.classification import (
    ALGORITHM_SLUGS,
    COMPARISON_REPORT_PATH,
    MODELS_DIR,
    build_candidate_pipelines,
    sync_bundle_from_individual_models,
)

ROOT_DIR = Path(__file__).resolve().parent


def evaluate_binary_predictions(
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
    specificity = float(tn / max(1, tn + fp))

    return {
        "metrics": {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "roc_auc": round(auc, 4),
            "specificity": round(specificity, 4),
        },
        "confusion_matrix": [[tn, fp], [fn, tp]],
    }


def _generate_synthetic_feature_set(n_samples: int = 240, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Generate synthetic images (phone vs no_phone) for pipeline smoke-testing."""
    rng = np.random.default_rng(seed)
    X_list, y_list = [], []
    for idx in range(n_samples):
        has_phone = idx % 2 == 1
        bg = int(rng.integers(55, 225))
        img = np.full((180, 240, 3), bg, dtype=np.uint8)
        noise = rng.integers(-18, 18, size=img.shape, dtype=np.int16)
        img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        # Head + shoulders
        cv2.circle(img, (int(rng.integers(105, 135)), int(rng.integers(60, 80))), 26, (165, 188, 215), -1)
        cv2.ellipse(img, (120, 155), (65, 42), 0, 180, 360, (85, 110, 145), -1)
        if has_phone:
            px = int(rng.integers(60, 150))
            py = int(rng.integers(80, 115))
            pw = int(rng.integers(26, 38))
            ph = int(rng.integers(48, 66))
            cv2.rectangle(img, (px, py), (px + pw, py + ph), (15, 18, 24), -1)
            cv2.rectangle(img, (px + 3, py + 5), (px + pw - 3, py + ph - 6), (55, 125, 210), -1)
        X_list.append(extract_combined_features(img))
        y_list.append(1 if has_phone else 0)
    return np.vstack(X_list).astype(np.float32), np.asarray(y_list, dtype=np.int64)


def train_and_evaluate(
    raw_dir: str | Path | None = None,
    force_rebuild_cache: bool = False,
    demo_synthetic: bool = False,
) -> Dict[str, Any]:
    target_raw = Path(raw_dir) if raw_dir else (ROOT_DIR / "data" / "raw")
    processed_dir = ROOT_DIR / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    if demo_synthetic:
        X, y = _generate_synthetic_feature_set()
        dataset_name = "Synthetic Verification Dataset"
    else:
        manifest_df, summary = discover_dataset(target_raw)
        if not summary["ready"]:
            raise FileNotFoundError(
                f"Chưa tìm thấy đủ ảnh huấn luyện trong '{target_raw}' "
                f"(hiện có {summary['total_images']} ảnh: phone={summary['phone_count']}, no_phone={summary['no_phone_count']}). "
                "Hãy giải nén bộ dữ liệu 'Online Proctoring System (9,865 ảnh, 6 class)' vào data/raw/ trước khi chạy train!"
            )
        manifest_df.to_csv(processed_dir / "dataset_manifest.csv", index=False, encoding="utf-8")
        cache_file = processed_dir / "extracted_features.npz"
        X, y, _ = build_or_load_feature_cache(
            manifest_df, cache_file, force_rebuild=force_rebuild_cache
        )
        dataset_name = "Online Proctoring System (Binary Relabeled)"

    # Step 4: 80% Train / 20% Test stratified split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    # Step 5 & 6: Train and evaluate each of the 4 models independently
    for slug, (algo_key, algo_label) in ALGORITHM_SLUGS.items():
        fold_acc, fold_f1, fold_rec = [], [], []
        for tr_idx, val_idx in skf.split(X_train, y_train):
            cv_pipe = build_candidate_pipelines(random_state=42)[algo_key]
            cv_pipe.fit(X_train[tr_idx], y_train[tr_idx])
            val_pred = cv_pipe.predict(X_train[val_idx])
            val_prob = cv_pipe.predict_proba(X_train[val_idx])[:, 1]
            ev = evaluate_binary_predictions(y_train[val_idx], val_pred, val_prob)["metrics"]
            fold_acc.append(ev["accuracy"])
            fold_f1.append(ev["f1_score"])
            fold_rec.append(ev["recall"])

        model = build_candidate_pipelines(random_state=42)[algo_key]
        t0 = time.perf_counter()
        model.fit(X_train, y_train)
        train_sec = time.perf_counter() - t0

        t_inf = time.perf_counter()
        test_pred = model.predict(X_test)
        test_prob = model.predict_proba(X_test)[:, 1]
        infer_ms = ((time.perf_counter() - t_inf) * 1000.0) / max(1, len(X_test))

        eval_out = evaluate_binary_predictions(y_test, test_pred, test_prob)
        m_test = eval_out["metrics"]
        m_test["train_seconds"] = round(train_sec, 3)
        m_test["ms_per_sample"] = round(infer_ms, 4)

        cv_stats = {
            "accuracy_mean": round(float(np.mean(fold_acc)), 4),
            "accuracy_std": round(float(np.std(fold_acc)), 4),
            "f1_mean": round(float(np.mean(fold_f1)), 4),
            "f1_std": round(float(np.std(fold_f1)), 4),
            "recall_mean": round(float(np.mean(fold_rec)), 4),
            "ms_per_sample": round(infer_ms, 4),
        }

        algo_dir = MODELS_DIR / slug
        algo_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, algo_dir / f"{slug}_model.pkl")
        (algo_dir / "metrics.json").write_text(
            json.dumps(
                {
                    "slug": slug,
                    "algorithm_key": algo_key,
                    "algorithm_label": algo_label,
                    "dataset_name": dataset_name,
                    "total_samples": int(len(y)),
                    "train_samples": int(len(y_train)),
                    "test_samples": int(len(y_test)),
                    "phone_samples": int(np.sum(y == 1)),
                    "no_phone_samples": int(np.sum(y == 0)),
                    "holdout_metrics": m_test,
                    "confusion_matrix": eval_out["confusion_matrix"],
                    "cv_metrics": cv_stats,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    sync_bundle_from_individual_models()
    return json.loads(COMPARISON_REPORT_PATH.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Huấn luyện 4 mô hình phân loại ảnh phát hiện điện thoại (KNN, SVM, Logistic Regression, Random Forest)."
    )
    parser.add_argument("--raw-dir", type=str, default=None, help="Đường dẫn thư mục dataset (mặc định: data/raw).")
    parser.add_argument("--rebuild-cache", action="store_true", help="Trích xuất lại đặc trưng từ ảnh gốc thay vì đọc cache .npz.")
    parser.add_argument("--demo-synthetic", action="store_true", help="Chạy kiểm thử pipeline với tập ảnh giả lập.")
    args = parser.parse_args()

    print("[1/3] Đang quét dataset, tiền xử lý OpenCV (128x128, Grayscale, EqualizeHist) & trích xuất HOG+LBP+ColorHist (2,164 chiều)...")
    report = train_and_evaluate(
        raw_dir=args.raw_dir,
        force_rebuild_cache=args.rebuild_cache,
        demo_synthetic=args.demo_synthetic,
    )
    print(f"[2/3] Đã chia 80% Train ({report['train_samples']} ảnh) / 20% Test ({report['test_samples']} ảnh)!")
    print(f"[3/3] Hoàn tất huấn luyện 4 mô hình! Mô hình tốt nhất (theo 2 tiêu chí): {report['winner']}")
    for algo, m in report["holdout_metrics"].items():
        cm = report["confusion_matrices"][algo]
        print(
            f"  - {algo:24s} | Acc={m['accuracy']*100:6.2f}% | Prec={m['precision']*100:6.2f}% "
            f"| Rec={m['recall']*100:6.2f}% | F1={m['f1_score']*100:6.2f}% | {m['ms_per_sample']:.3f} ms/ảnh | CM={cm}"
        )


if __name__ == "__main__":
    main()
