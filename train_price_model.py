"""Train all 5 smartphone price regression models into separate per-algorithm folders."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import joblib
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, train_test_split

from src.data.clean_data import FEATURE_COLUMNS, TARGET_COLUMN, load_and_clean_dataset
from src.models.regression import (
    ALGORITHM_SLUGS,
    COMPARISON_REPORT_PATH,
    MODELS_DIR,
    build_candidate_pipelines,
    sync_bundle_from_individual_models,
)

ROOT_DIR = Path(__file__).resolve().parent


def find_default_dataset() -> Path:
    raw_dir = ROOT_DIR / "data" / "raw"
    candidates = sorted(raw_dir.glob("*.csv")) if raw_dir.exists() else []
    if not candidates:
        raise FileNotFoundError(
            "Chưa có file CSV trong thư mục data/raw/. "
            "Hãy tải 'Mobiles Dataset (2025).csv' từ Kaggle và đặt vào data/raw/ trước khi huấn luyện."
        )
    return candidates[0]


def evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    mape = float(np.mean(np.abs((y_true - y_pred) / np.maximum(y_true, 1.0))) * 100.0)
    r2 = float(r2_score(y_true, y_pred))
    return {
        "rmse": round(rmse, 2),
        "mae": round(mae, 2),
        "mape_pct": round(mape, 2),
        "r2": round(r2, 4),
    }


def train_and_evaluate(csv_path: str | Path) -> dict:
    source_path = Path(csv_path)
    df = load_and_clean_dataset(source_path)
    if TARGET_COLUMN not in df.columns or len(df) < 30:
        raise ValueError(
            f"Bộ dữ liệu sau khi làm sạch cần cột '{TARGET_COLUMN}' và ít nhất 30 dòng hợp lệ (hiện có {len(df)} dòng)."
        )

    processed_dir = ROOT_DIR / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(processed_dir / "cleaned_mobiles.csv", index=False, encoding="utf-8")

    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN].to_numpy(dtype=float)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42
    )

    pipelines = build_candidate_pipelines(random_state=42)
    kf = KFold(n_splits=5, shuffle=True, random_state=42)

    for slug, (algo_key, algo_label) in ALGORITHM_SLUGS.items():
        model = pipelines[algo_key]
        fold_r2, fold_rmse, fold_mae = [], [], []
        for tr_idx, val_idx in kf.split(X_train):
            clone_pipe = build_candidate_pipelines(random_state=42)[algo_key]
            clone_pipe.fit(X_train.iloc[tr_idx], y_train[tr_idx])
            val_pred = np.maximum(49.0, clone_pipe.predict(X_train.iloc[val_idx]))
            m = evaluate_predictions(y_train[val_idx], val_pred)
            fold_r2.append(m["r2"])
            fold_rmse.append(m["rmse"])
            fold_mae.append(m["mae"])

        t0 = time.perf_counter()
        model.fit(X_train, y_train)
        train_sec = time.perf_counter() - t0

        t_infer = time.perf_counter()
        test_pred = np.maximum(49.0, model.predict(X_test))
        infer_ms = ((time.perf_counter() - t_infer) * 1000.0) / max(1, len(X_test))

        m_test = evaluate_predictions(y_test, test_pred)
        m_test["train_seconds"] = round(train_sec, 3)
        m_test["ms_per_sample"] = round(infer_ms, 4)

        cv_stats = {
            "r2_mean": round(float(np.mean(fold_r2)), 4),
            "r2_std": round(float(np.std(fold_r2)), 4),
            "rmse_mean": round(float(np.mean(fold_rmse)), 2),
            "mae_mean": round(float(np.mean(fold_mae)), 2),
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
                    "dataset_file": source_path.name,
                    "total_samples": int(len(df)),
                    "train_samples": int(len(X_train)),
                    "test_samples": int(len(X_test)),
                    "holdout_metrics": m_test,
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
    parser = argparse.ArgumentParser(description="Huấn luyện cả 5 mô hình dự đoán giá điện thoại.")
    parser.add_argument("--csv", type=str, default=None, help="Đường dẫn file CSV huấn luyện.")
    args = parser.parse_args()

    csv_file = Path(args.csv) if args.csv else find_default_dataset()
    print(f"[1/2] Đang đọc và làm sạch dữ liệu từ: {csv_file}")
    report = train_and_evaluate(csv_file)
    print(f"[2/2] Hoàn tất cả 5 thuật toán! Mô hình tốt nhất: {report['winner']}")
    for algo, metrics in report["holdout_metrics"].items():
        print(
            f"  - {algo:26s} | R2={metrics['r2']:.4f} | RMSE=${metrics['rmse']:.2f} | MAE=${metrics['mae']:.2f} | MAPE={metrics['mape_pct']:.2f}%"
        )


if __name__ == "__main__":
    main()
